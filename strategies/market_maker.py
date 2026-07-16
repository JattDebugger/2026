"""Market making strategies for QuantX HFT Simulator.

Provides liquidity by quoting on both sides of the book. Variants:
- MarketMaker: symmetric quotes around mid.
- InventoryMarketMaker: skews quotes to reduce inventory.
- AdaptiveSpreadMarketMaker: widens/narrows spread by volatility.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from exchange.domain.models.order import Order
from strategies.base_strategy import BaseStrategy, StrategyContext


class MarketMaker(BaseStrategy):
    """Symmetric two-sided quote around mid price."""

    def __init__(
        self,
        symbol: str,
        account_id: str,
        spread: Decimal = Decimal("0.02"),
        order_size: Decimal = Decimal("100"),
        levels: int = 1,
        **params: Any,
    ) -> None:
        super().__init__(symbol, account_id, **params)
        self.spread = spread
        self.order_size = order_size
        self.levels = levels

    def on_tick(self, ctx: StrategyContext) -> list[Order]:
        if ctx.mid_price is None:
            return []
        half = self.spread / 2
        orders: list[Order] = []
        for i in range(self.levels):
            offset = half + Decimal(str(i)) * self.spread
            bid = ctx.mid_price - offset
            ask = ctx.mid_price + offset
            orders.append(self._buy_limit(bid, self.order_size))
            orders.append(self._sell_limit(ask, self.order_size))
        return orders


class InventoryMarketMaker(MarketMaker):
    """Market maker that skews quotes to control inventory."""

    def __init__(
        self,
        symbol: str,
        account_id: str,
        spread: Decimal = Decimal("0.02"),
        order_size: Decimal = Decimal("100"),
        inventory_limit: Decimal = Decimal("1000"),
        skew_factor: Decimal = Decimal("0.5"),
        **params: Any,
    ) -> None:
        super().__init__(symbol, account_id, spread=spread, order_size=order_size, **params)
        self.inventory_limit = inventory_limit
        self.skew_factor = skew_factor

    def on_tick(self, ctx: StrategyContext) -> list[Order]:
        if ctx.mid_price is None:
            return []
        # Inventory skew: if long, raise bid/lower ask to sell more
        inv_ratio = Decimal("0")
        if self.inventory_limit > 0:
            inv_ratio = ctx.inventory / self.inventory_limit
        skew = inv_ratio * self.skew_factor * self.spread
        half = self.spread / 2
        bid = ctx.mid_price - half - skew
        ask = ctx.mid_price + half - skew
        return [self._buy_limit(bid, self.order_size), self._sell_limit(ask, self.order_size)]


class AdaptiveSpreadMarketMaker(MarketMaker):
    """Market maker that adapts spread to recent volatility."""

    def __init__(
        self,
        symbol: str,
        account_id: str,
        base_spread: Decimal = Decimal("0.02"),
        order_size: Decimal = Decimal("100"),
        vol_window: int = 50,
        vol_multiplier: Decimal = Decimal("2"),
        **params: Any,
    ) -> None:
        super().__init__(symbol, account_id, spread=base_spread, order_size=order_size, **params)
        self.base_spread = base_spread
        self.vol_window = vol_window
        self.vol_multiplier = vol_multiplier
        self._prices: list[Decimal] = []
        self._last: Decimal | None = None

    def on_tick(self, ctx: StrategyContext) -> list[Order]:
        if ctx.last_price is None or ctx.mid_price is None:
            return []
        self._prices.append(ctx.last_price)
        if len(self._prices) > self.vol_window:
            self._prices.pop(0)
        # Realized volatility proxy: stddev of returns
        if len(self._prices) >= 2:
            rets = [abs(self._prices[i] - self._prices[i - 1]) for i in range(1, len(self._prices))]
            vol = sum(rets, Decimal("0")) / Decimal(str(len(rets)))
        else:
            vol = Decimal("0")
        spread = self.base_spread + vol * self.vol_multiplier
        half = spread / 2
        return [
            self._buy_limit(ctx.mid_price - half, self.order_size),
            self._sell_limit(ctx.mid_price + half, self.order_size),
        ]
