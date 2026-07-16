"""Arbitrage strategy for QuantX HFT Simulator.

Exploits cross-venue price discrepancies. In a single-symbol
simulation, it watches for transient dislocations between the last
trade price and the mid (e.g., after a sweep) to capture mean
reversion with tight risk controls.
"""

from __future__ import annotations

from decimal import Decimal

from exchange.domain.models.order import Order
from strategies.base_strategy import BaseStrategy, StrategyContext


class ArbitrageStrategy(BaseStrategy):
    """Stat-arb style dislocated-price capture."""

    def __init__(
        self,
        symbol: str,
        account_id: str,
        edge: Decimal = Decimal("0.01"),
        order_size: Decimal = Decimal("100"),
        max_inventory: Decimal = Decimal("2000"),
        **params: object,
    ) -> None:
        super().__init__(symbol, account_id, **params)
        self.edge = edge
        self.order_size = order_size
        self.max_inventory = max_inventory

    def on_tick(self, ctx: StrategyContext) -> list[Order]:
        if ctx.last_price is None or ctx.mid_price is None:
            return []
        # Buy when last trade printed well below mid; sell when above
        dislocation = ctx.last_price - ctx.mid_price
        if (
            dislocation < -self.edge
            and ctx.inventory < self.max_inventory
            and ctx.best_ask is not None
        ):
            return [self._buy_limit(ctx.best_ask, self.order_size)]
        if (
            dislocation > self.edge
            and ctx.inventory > -self.max_inventory
            and ctx.best_bid is not None
        ):
            return [self._sell_limit(ctx.best_bid, self.order_size)]
        return []
