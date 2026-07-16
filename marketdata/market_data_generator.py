"""Market data generation and aggregation for QuantX HFT Simulator.

Produces L1/L2 quotes, trade tape, OHLCV bars, VWAP/TWAP, and order book
snapshots from exchange events. Designed for both live streaming and
historical replay consumption.
"""

from __future__ import annotations

import threading
from collections import deque
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from exchange.domain.models.trade import Trade


@dataclass
class QuoteL1:
    """Top-of-book quote."""

    symbol: str
    bid: Decimal
    ask: Decimal
    bid_size: Decimal
    ask_size: Decimal
    timestamp: datetime
    sequence: int = 0

    @property
    def spread(self) -> Decimal:
        return self.ask - self.bid

    @property
    def mid(self) -> Decimal:
        return (self.bid + self.ask) / 2


@dataclass
class QuoteL2:
    """Full depth quote (multiple levels)."""

    symbol: str
    bids: list[tuple[Decimal, Decimal, int]]  # (price, size, count)
    asks: list[tuple[Decimal, Decimal, int]]
    timestamp: datetime
    sequence: int = 0


@dataclass
class OHLCVBar:
    """OHLCV candlestick bar."""

    symbol: str
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: Decimal
    vwap: Decimal
    start: datetime
    end: datetime
    trade_count: int = 0


class MarketDataGenerator:
    """Aggregates exchange events into market data products."""

    def __init__(self, symbol: str, max_tape: int = 100_000) -> None:
        self.symbol = symbol
        self._tape: deque[Trade] = deque(maxlen=max_tape)
        self._last_bid: Decimal | None = None
        self._last_ask: Decimal | None = None
        self._last_bid_size: Decimal = Decimal("0")
        self._last_ask_size: Decimal = Decimal("0")
        self._seq = 0
        self._lock = threading.RLock()
        # Rolling window for VWAP/TWAP
        self._vwap_window: deque[tuple[Decimal, Decimal, datetime]] = deque()  # (price, qty, ts)
        self._bar_window: deque[Trade] = deque()
        self._l2_levels: dict[str, list[tuple[Decimal, Decimal, int]]] | None = None

    # ------------------------------------------------------------------ #
    # Ingestion
    # ------------------------------------------------------------------ #
    def on_trade(self, trade: Trade) -> None:
        """Record a trade into the tape and rolling windows."""
        with self._lock:
            self._tape.append(trade)
            self._vwap_window.append((trade.price, trade.quantity, trade.timestamp))
            self._seq += 1

    def on_quote(self, bid: Decimal, ask: Decimal, bid_size: Decimal, ask_size: Decimal) -> None:
        """Update top-of-book state."""
        with self._lock:
            self._last_bid = bid
            self._last_ask = ask
            self._last_bid_size = bid_size
            self._last_ask_size = ask_size

    # ------------------------------------------------------------------ #
    # Queries
    # ------------------------------------------------------------------ #
    def get_l1(self) -> QuoteL1 | None:
        """Return current L1 quote."""
        if self._last_bid is None or self._last_ask is None:
            return None
        return QuoteL1(
            symbol=self.symbol,
            bid=self._last_bid,
            ask=self._last_ask,
            bid_size=self._last_bid_size,
            ask_size=self._last_ask_size,
            timestamp=datetime.now(UTC),
            sequence=self._seq,
        )

    def get_l2(self, levels: int = 10) -> QuoteL2 | None:
        """Return L2 depth (requires book reference)."""
        # L2 depth is provided externally via set_book_snapshot
        if self._l2_levels is None:
            return None
        return QuoteL2(
            symbol=self.symbol,
            bids=self._l2_levels["bids"][:levels],
            asks=self._l2_levels["asks"][:levels],
            timestamp=datetime.now(UTC),
            sequence=self._seq,
        )

    def set_book_snapshot(self, snapshot: dict[str, list[tuple[Decimal, Decimal, int]]]) -> None:
        """Inject order book snapshot for L2 generation."""
        with self._lock:
            self._l2_levels = snapshot

    def vwap(self, window_minutes: int = 1) -> Decimal | None:
        """Volume-weighted average price over a rolling window."""
        with self._lock:
            now = datetime.now(UTC)
            cutoff = now - timedelta(minutes=window_minutes)
            num = Decimal("0")
            den = Decimal("0")
            while self._vwap_window and self._vwap_window[0][2] < cutoff:
                self._vwap_window.popleft()
            for price, qty, _ in self._vwap_window:
                num += price * qty
                den += qty
            if den == 0:
                return None
            return num / den

    def twap(self, window_minutes: int = 1) -> Decimal | None:
        """Time-weighted average price (simple mean of trade prices)."""
        with self._lock:
            now = datetime.now(UTC)
            cutoff = now - timedelta(minutes=window_minutes)
            prices: list[Decimal] = []
            while self._vwap_window and self._vwap_window[0][2] < cutoff:
                self._vwap_window.popleft()
            for price, _, _ in self._vwap_window:
                prices.append(price)
            if not prices:
                return None
            return sum(prices, Decimal("0")) / Decimal(str(len(prices)))

    def trade_tape(self, limit: int | None = None) -> list[Trade]:
        """Return recent trades (most recent last)."""
        with self._lock:
            tape = list(self._tape)
        return tape[-limit:] if limit else tape

    def build_ohlcv(self, bar_start: datetime, bar_end: datetime) -> OHLCVBar | None:
        """Aggregate trades within a time window into an OHLCV bar."""
        with self._lock:
            trades = [t for t in self._tape if bar_start <= t.timestamp < bar_end]
        if not trades:
            return None
        prices = [t.price for t in trades]
        volumes = [t.quantity for t in trades]
        notional = sum((p * q for p, q in zip(prices, volumes)), Decimal("0"))
        total_vol = sum(volumes, Decimal("0"))
        return OHLCVBar(
            symbol=self.symbol,
            open=prices[0],
            high=max(prices),
            low=min(prices),
            close=prices[-1],
            volume=total_vol,
            vwap=notional / total_vol if total_vol else prices[-1],
            start=bar_start,
            end=bar_end,
            trade_count=len(trades),
        )

    def snapshot(self) -> dict[str, object]:
        """Serialize current market data state."""
        l1 = self.get_l1()
        return {
            "symbol": self.symbol,
            "l1": l1.__dict__ if l1 else None,
            "tape_size": len(self._tape),
            "seq": self._seq,
        }
