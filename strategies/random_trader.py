"""Random trader strategy for QuantX HFT Simulator.

Generates random buy/sell orders to provide baseline liquidity and
noise. Useful for testing and as a benchmark baseline.
"""

from __future__ import annotations

import random
from decimal import Decimal

from exchange.domain.models.enums import OrderSide
from exchange.domain.models.order import Order
from strategies.base_strategy import BaseStrategy, StrategyContext


class RandomTrader(BaseStrategy):
    """Submits random limit/market orders around the mid price."""

    def __init__(
        self,
        symbol: str,
        account_id: str,
        order_size: Decimal = Decimal("100"),
        tick_offset: int = 2,
        market_prob: float = 0.3,
        seed: int | None = 42,
        **params: object,
    ) -> None:
        super().__init__(symbol, account_id, **params)
        self.order_size = order_size
        self.tick_offset = tick_offset
        self.market_prob = market_prob
        # Encapsulated RNG: reproducible and isolated from global random state.
        self._rng = random.Random(seed)

    def on_tick(self, ctx: StrategyContext) -> list[Order]:
        if ctx.mid_price is None:
            return []
        side = self._rng.choice([OrderSide.BUY, OrderSide.SELL])
        if self._rng.random() < self.market_prob:
            return [
                Order.create_market(
                    symbol=self.symbol,
                    side=side,
                    quantity=self.order_size,
                    account_id=self.account_id,
                    client_order_id=self._next_id(),
                )
            ]
        offset = self._rng.randint(1, self.tick_offset)
        if side == OrderSide.BUY:
            price = ctx.mid_price - Decimal(str(offset))
            return [self._buy_limit(price, self.order_size)]
        price = ctx.mid_price + Decimal(str(offset))
        return [self._sell_limit(price, self.order_size)]
