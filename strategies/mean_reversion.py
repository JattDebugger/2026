"""Mean reversion strategy for QuantX HFT Simulator.

Trades against recent price deviations, expecting reversion to the
short-term average. Buys when price is below the mean, sells above.
"""

from __future__ import annotations

from collections import deque
from decimal import Decimal

from exchange.domain.models.order import Order
from strategies.base_strategy import BaseStrategy, StrategyContext


class MeanReversionStrategy(BaseStrategy):
    """Fades short-term price extremes."""

    def __init__(
        self,
        symbol: str,
        account_id: str,
        window: int = 50,
        entry_z: Decimal = Decimal("2"),
        exit_z: Decimal = Decimal("0.5"),
        order_size: Decimal = Decimal("100"),
        **params: object,
    ) -> None:
        super().__init__(symbol, account_id, **params)
        self.window = window
        self.entry_z = entry_z
        self.exit_z = exit_z
        self.order_size = order_size
        self._prices: deque[Decimal] = deque(maxlen=window)

    def _stats(self) -> tuple[Decimal, Decimal]:
        n = len(self._prices)
        if n == 0:
            return Decimal("0"), Decimal("0")
        mean = sum(self._prices, Decimal("0")) / Decimal(str(n))
        var = sum(((p - mean) ** 2 for p in self._prices), Decimal("0")) / Decimal(str(n))
        std = var.sqrt() if var > 0 else Decimal("0")
        return mean, std

    def on_tick(self, ctx: StrategyContext) -> list[Order]:
        if ctx.last_price is None:
            return []
        self._prices.append(ctx.last_price)
        if len(self._prices) < self.window:
            return []

        mean, std = self._stats()
        if std == 0:
            return []

        z = (ctx.last_price - mean) / std

        # Mean reversion: buy below mean, sell above
        if z < -self.entry_z and ctx.best_bid is not None:
            return [self._buy_limit(ctx.best_bid, self.order_size)]
        if z > self.entry_z and ctx.best_ask is not None:
            return [self._sell_limit(ctx.best_ask, self.order_size)]
        # Exit: flatten when back near mean
        if abs(z) < self.exit_z and ctx.inventory != 0:
            if ctx.inventory > 0 and ctx.best_bid is not None:
                return [self._sell_market(abs(ctx.inventory))]
            if ctx.inventory < 0 and ctx.best_ask is not None:
                return [self._buy_market(abs(ctx.inventory))]
        return []
