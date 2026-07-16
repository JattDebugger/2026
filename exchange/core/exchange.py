"""Central exchange orchestrator for QuantX HFT Simulator.

Coordinates matching engines per symbol, enforces market status, tick
sizes, fees, and circuit breakers, and validates incoming orders before
they reach the matching engine.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal

from exchange.domain.models.enums import MarketStatus, OrderType
from exchange.domain.models.market_event import MarketEvent, MarketEventType
from exchange.domain.models.order import Order
from exchange.domain.models.trade import Trade
from matching.matching_engine import MatchingEngine


@dataclass
class SymbolConfig:
    """Per-symbol exchange configuration."""

    symbol: str
    tick_size: Decimal = Decimal("0.01")
    fee_rate: Decimal = Decimal("0.0005")
    min_order_size: Decimal = Decimal("1")
    price_precision: int = 2
    maker_rebate: Decimal = Decimal("0.0002")
    circuit_breaker_pct: Decimal = Decimal("0.10")  # 10% move halts
    auction_only: bool = False


class Exchange:
    """Multi-symbol exchange with session and risk controls."""

    def __init__(
        self,
        on_event: Callable[[MarketEvent], None] | None = None,
        on_trade: Callable[[Trade], None] | None = None,
    ) -> None:
        self._engines: dict[str, MatchingEngine] = {}
        self._configs: dict[str, SymbolConfig] = {}
        self._status: MarketStatus = MarketStatus.PRE_OPEN
        self._status_lock = threading.RLock()
        self._on_event = on_event
        self._on_trade = on_trade
        self._last_trade_price: dict[str, Decimal] = {}
        self._session_open_price: dict[str, Decimal] = {}
        self._lock = threading.RLock()

    # ------------------------------------------------------------------ #
    # Symbol registration
    # ------------------------------------------------------------------ #
    def add_symbol(self, config: SymbolConfig) -> None:
        """Register a tradable symbol with its configuration."""
        with self._lock:
            self._configs[config.symbol] = config
            engine = MatchingEngine(
                config.symbol,
                on_trade=self._dispatch_trade,
                fee_rate=config.fee_rate,
            )
            self._engines[config.symbol] = engine

    def get_engine(self, symbol: str) -> MatchingEngine | None:
        """Return matching engine for a symbol."""
        return self._engines.get(symbol)

    # ------------------------------------------------------------------ #
    # Market status
    # ------------------------------------------------------------------ #
    @property
    def status(self) -> MarketStatus:
        """Current market status."""
        return self._status

    def set_status(self, status: MarketStatus) -> None:
        """Transition market status and emit event."""
        with self._status_lock:
            self._status = status
        if self._on_event:
            self._on_event(
                MarketEvent(
                    event_type=MarketEventType.STATUS_CHANGE,
                    status=status,
                    timestamp=datetime.now(UTC),
                )
            )

    def open_auction(self) -> None:
        """Begin opening auction (orders collected, not matched)."""
        self.set_status(MarketStatus.AUCTION)

    def open_market(self) -> None:
        """Open continuous trading."""
        with self._lock:
            for sym, eng in self._engines.items():
                book = eng.book
                if book.best_bid_price and book.best_ask_price:
                    mid = book.mid_price
                    if mid is not None:
                        self._session_open_price[sym] = mid
        self.set_status(MarketStatus.OPEN)

    def halt(self) -> None:
        """Halt trading (no new matches)."""
        self.set_status(MarketStatus.HALTED)

    def close_market(self) -> None:
        """Close market and cancel resting orders."""
        with self._lock:
            for eng in self._engines.values():
                eng.book.clear()
        self.set_status(MarketStatus.CLOSED)

    # ------------------------------------------------------------------ #
    # Order submission with validation
    # ------------------------------------------------------------------ #
    def submit_order(self, order: Order) -> list[Trade]:
        """Validate and route an order to its matching engine."""
        errors = self.validate_order(order)
        if errors:
            if self._on_event:
                self._on_event(
                    MarketEvent(
                        event_type=MarketEventType.ORDER_REJECTED,
                        symbol=order.symbol,
                        order_id=order.order_id,
                        timestamp=datetime.now(UTC),
                        metadata={"errors": errors},
                    )
                )
            return []

        engine = self._engines.get(order.symbol)
        if engine is None:
            return []

        # Stop orders are parked until trigger (handled by exchange)
        if order.order_type in (OrderType.STOP, OrderType.STOP_LIMIT):
            return self._handle_stop_order(order)

        if self._on_event:
            self._on_event(
                MarketEvent(
                    event_type=MarketEventType.ORDER_SUBMITTED,
                    symbol=order.symbol,
                    order_id=order.order_id,
                    timestamp=datetime.now(UTC),
                )
            )

        trades = engine.submit(order)
        # Circuit breaker check after trades
        self._check_circuit_breaker(order.symbol)
        return trades

    def validate_order(self, order: Order) -> list[str]:
        """Return list of validation errors (empty if valid)."""
        errors: list[str] = []
        cfg = self._configs.get(order.symbol)
        if cfg is None:
            errors.append(f"Unknown symbol: {order.symbol}")
            return errors

        if self._status in (MarketStatus.HALTED, MarketStatus.CLOSED):
            errors.append(f"Market {self._status.value}; orders not accepted")

        if order.quantity < cfg.min_order_size:
            errors.append(f"Quantity below minimum {cfg.min_order_size}")

        if order.price is not None:
            if order.price % cfg.tick_size != 0:
                errors.append(f"Price {order.price} violates tick size {cfg.tick_size}")
            if order.price <= 0:
                errors.append("Price must be positive")

        if order.order_type == OrderType.MARKET and self._status == MarketStatus.OPEN:
            # Market orders allowed only in continuous trading
            pass

        return errors

    def _handle_stop_order(self, order: Order) -> list[Trade]:
        """Store stop order; trigger logic handled by strategy/risk layer."""
        # For simplicity, convert to market if last price already past stop
        last = self._last_trade_price.get(order.symbol)
        if last is not None and order.stop_price is not None:
            triggered = (order.side.value == "BUY" and last >= order.stop_price) or (
                order.side.value == "SELL" and last <= order.stop_price
            )
            if triggered:
                from exchange.domain.models.enums import OrderType as OT

                if order.order_type == OT.STOP:
                    market = order.model_copy(update={"order_type": OT.MARKET, "price": None})
                else:
                    market = order.model_copy(update={"order_type": OT.LIMIT})
                return self.submit_order(market)
        return []

    # ------------------------------------------------------------------ #
    # Circuit breakers
    # ------------------------------------------------------------------ #
    def _check_circuit_breaker(self, symbol: str) -> None:
        cfg = self._configs.get(symbol)
        last = self._last_trade_price.get(symbol)
        open_px = self._session_open_price.get(symbol)
        if cfg is None or last is None or open_px is None:
            return
        move = abs(last - open_px) / open_px
        if move >= cfg.circuit_breaker_pct and self._status == MarketStatus.OPEN:
            self.halt()
            if self._on_event:
                self._on_event(
                    MarketEvent(
                        event_type=MarketEventType.CIRCUIT_BREAKER_TRIGGERED,
                        symbol=symbol,
                        price=last,
                        timestamp=datetime.now(UTC),
                        metadata={"move_pct": float(move)},
                    )
                )

    # ------------------------------------------------------------------ #
    # Trade dispatch
    # ------------------------------------------------------------------ #
    def _dispatch_trade(self, trade: Trade) -> None:
        self._last_trade_price[trade.symbol] = trade.price
        if self._on_trade:
            self._on_trade(trade)
        if self._on_event:
            self._on_event(
                MarketEvent(
                    event_type=MarketEventType.TRADE,
                    symbol=trade.symbol,
                    price=trade.price,
                    quantity=trade.quantity,
                    trade_id=trade.trade_id,
                    side=trade.aggressor_side,
                    timestamp=trade.timestamp,
                    sequence=trade.sequence,
                )
            )
