"""Momentum strategy for QuantX HFT Simulator.

Trades in the direction of recent price movement. Buys when price
rises above a short-term baseline, sells when it falls below.
"""

from __future__ import annotations

from collections import deque
from decimal import Decimal

from exchange.domain.models.order import Order
from strategies.base_strategy import BaseStrategy, StrategyContext


class MomentumStrategy(BaseStrategy):
    """Follows short-term price momentum."""

    def __init__(
        self,
        symbol: str,
        account_id: str,
        window: int = 20,
        threshold: Decimal = Decimal("0.001"),
        order_size: Decimal = Decimal("100"),
        **params: object,
    ) -> None:
        super().__init__(symbol, account_id, **params)
        self.window = window
        self.threshold = threshold
        self.order_size = order_size
        self._prices: deque[Decimal] = deque(maxlen=window)

    def on_tick(self, ctx: StrategyContext) -> list[Order]:
        if ctx.last_price is None:
            return []
        self._prices.append(ctx.last_price)
        if len(self._prices) < self.window:
            return []

        avg = sum(self._prices, Decimal("0")) / Decimal(str(len(self._prices)))
        change = (ctx.last_price - avg) / avg

        if change > self.threshold and ctx.best_ask is not None:
            return [self._buy_market(self.order_size)]
        if change < -self.threshold and ctx.best_bid is not None:
            return [self._sell_market(self.order_size)]
        return []
