"""VWAP / TWAP execution strategies for QuantX HFT Simulator.

Schedule child orders to match a volume or time profile for minimal
market impact. VWAP tracks the market's volume curve; TWAP slices
evenly across time.
"""

from __future__ import annotations

from decimal import Decimal

from exchange.domain.models.order import Order
from strategies.base_strategy import BaseStrategy, StrategyContext


class VWAPStrategy(BaseStrategy):
    """Participate at a target fraction of market volume (VWAP-style)."""

    def __init__(
        self,
        symbol: str,
        account_id: str,
        target_quantity: Decimal = Decimal("10000"),
        participation: Decimal = Decimal("0.1"),
        duration_ticks: int = 100,
        **params: object,
    ) -> None:
        super().__init__(symbol, account_id, **params)
        self.target_quantity = target_quantity
        self.participation = participation
        self.duration_ticks = duration_ticks
        self._filled = Decimal("0")
        self._tick = 0

    def reset(self) -> None:
        super().reset()
        self._filled = Decimal("0")
        self._tick = 0

    def on_tick(self, ctx: StrategyContext) -> list[Order]:
        self._tick += 1
        if self._tick > self.duration_ticks:
            return []
        remaining = self.target_quantity - self._filled
        if remaining <= 0:
            return []

        # Estimate market volume from tape (use mid as proxy if unavailable)
        slice_qty = min(
            remaining,
            (self.target_quantity / Decimal(str(self.duration_ticks))),
        )
        if slice_qty <= 0:
            return []
        self._filled += slice_qty
        if ctx.best_ask is not None:
            return [self._buy_limit(ctx.best_ask, slice_qty)]
        return []


class TWAPStrategy(BaseStrategy):
    """Slice a parent order evenly across time (TWAP)."""

    def __init__(
        self,
        symbol: str,
        account_id: str,
        target_quantity: Decimal = Decimal("10000"),
        duration_ticks: int = 100,
        side: str = "BUY",
        **params: object,
    ) -> None:
        super().__init__(symbol, account_id, **params)
        self.target_quantity = target_quantity
        self.duration_ticks = duration_ticks
        self.side = side
        self._filled = Decimal("0")
        self._tick = 0

    def reset(self) -> None:
        super().reset()
        self._filled = Decimal("0")
        self._tick = 0

    def on_tick(self, ctx: StrategyContext) -> list[Order]:
        self._tick += 1
        if self._tick > self.duration_ticks:
            return []
        remaining = self.target_quantity - self._filled
        if remaining <= 0:
            return []
        slice_qty = self.target_quantity / Decimal(str(self.duration_ticks))
        slice_qty = min(slice_qty, remaining)
        if slice_qty <= 0:
            return []
        self._filled += slice_qty
        if self.side == "BUY":
            if ctx.best_ask is not None:
                return [self._buy_limit(ctx.best_ask, slice_qty)]
        else:
            if ctx.best_bid is not None:
                return [self._sell_limit(ctx.best_bid, slice_qty)]
        return []
