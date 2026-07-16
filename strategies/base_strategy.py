"""Base strategy interface for QuantX HFT Simulator.

All trading strategies implement a common interface so they can be
plugged into the simulation engine uniformly. Strategies receive market
data and emit orders.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from exchange.domain.models.enums import OrderSide
from exchange.domain.models.order import Order


@dataclass
class StrategyContext:
    """Runtime context passed to strategies each tick.

    Attributes:
        symbol: Instrument being traded.
        best_bid: Current best bid (or None).
        best_ask: Current best ask (or None).
        mid_price: Mid price (or None).
        spread: Bid-ask spread (or None).
        last_price: Last trade price (or None).
        inventory: Current net position.
        cash: Available cash.
        timestamp: Current simulation time.
        market_data: Full MarketDataGenerator reference (optional).
        risk_state: Risk metrics snapshot (optional).
    """

    symbol: str
    best_bid: Decimal | None = None
    best_ask: Decimal | None = None
    mid_price: Decimal | None = None
    spread: Decimal | None = None
    last_price: Decimal | None = None
    inventory: Decimal = Decimal("0")
    cash: Decimal = Decimal("0")
    timestamp: Any = None
    market_data: Any = None
    risk_state: Any = None


class BaseStrategy(ABC):
    """Abstract base class for all trading strategies."""

    def __init__(self, symbol: str, account_id: str, **params: Any) -> None:
        self.symbol = symbol
        self.account_id = account_id
        self.params: dict[str, Any] = params
        self._order_seq = 0

    @abstractmethod
    def on_tick(self, ctx: StrategyContext) -> list[Order]:
        """Generate orders for the current tick.

        Args:
            ctx: Current market and account state.

        Returns:
            List of orders to submit (may be empty).
        """
        raise NotImplementedError

    def reset(self) -> None:
        """Reset internal state between sessions."""
        self._order_seq = 0

    def _next_id(self) -> str:
        self._order_seq += 1
        return f"{self.__class__.__name__}-{self.symbol}-{self._order_seq}"

    def _buy_limit(self, price: Decimal, qty: Decimal) -> Order:
        return Order.create_limit(
            symbol=self.symbol,
            side=OrderSide.BUY,
            quantity=qty,
            price=price,
            account_id=self.account_id,
            client_order_id=self._next_id(),
        )

    def _sell_limit(self, price: Decimal, qty: Decimal) -> Order:
        return Order.create_limit(
            symbol=self.symbol,
            side=OrderSide.SELL,
            quantity=qty,
            price=price,
            account_id=self.account_id,
            client_order_id=self._next_id(),
        )

    def _buy_market(self, qty: Decimal) -> Order:
        return Order.create_market(
            symbol=self.symbol,
            side=OrderSide.BUY,
            quantity=qty,
            account_id=self.account_id,
            client_order_id=self._next_id(),
        )

    def _sell_market(self, qty: Decimal) -> Order:
        return Order.create_market(
            symbol=self.symbol,
            side=OrderSide.SELL,
            quantity=qty,
            account_id=self.account_id,
            client_order_id=self._next_id(),
        )
