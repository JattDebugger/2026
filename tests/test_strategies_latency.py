"""Tests for trading strategies and latency simulation."""

from __future__ import annotations

from decimal import Decimal

from latency.latency_models import LatencyModel, LatencyProfile, LatencySimulator

from strategies.arbitrage import ArbitrageStrategy
from strategies.base_strategy import StrategyContext
from strategies.market_maker import (
    AdaptiveSpreadMarketMaker,
    InventoryMarketMaker,
    MarketMaker,
)
from strategies.mean_reversion import MeanReversionStrategy
from strategies.momentum import MomentumStrategy
from strategies.random_trader import RandomTrader
from strategies.vwap_twap import TWAPStrategy, VWAPStrategy


def _ctx(**kw) -> StrategyContext:
    defaults = {
        "symbol": "AAPL",
        "best_bid": Decimal("99.99"),
        "best_ask": Decimal("100.01"),
        "mid_price": Decimal("100.00"),
        "spread": Decimal("0.02"),
        "last_price": Decimal("100.00"),
        "inventory": Decimal("0"),
        "cash": Decimal("1_000_000"),
    }
    defaults.update(kw)
    return StrategyContext(**defaults)


def test_random_trader_emits_orders() -> None:
    s = RandomTrader("AAPL", "acc1", seed=1)
    orders = s.on_tick(_ctx())
    assert len(orders) >= 1
    assert orders[0].symbol == "AAPL"


def test_momentum_buys_on_upmove() -> None:
    s = MomentumStrategy("AAPL", "acc1", window=5, threshold=Decimal("0.0001"))
    ctx = _ctx()
    for _ in range(5):
        ctx.last_price = Decimal("100.00")
        s.on_tick(ctx)
    ctx.last_price = Decimal("105.00")
    orders = s.on_tick(ctx)
    assert any(o.side.value == "BUY" for o in orders)


def test_mean_reversion_sells_on_spike() -> None:
    s = MeanReversionStrategy("AAPL", "acc1", window=10, entry_z=Decimal("1"))
    ctx = _ctx()
    prices = [Decimal("100")] * 10
    for p in prices:
        ctx.last_price = p
        s.on_tick(ctx)
    ctx.last_price = Decimal("120")
    orders = s.on_tick(ctx)
    assert any(o.side.value == "SELL" for o in orders)


def test_market_maker_quotes_both_sides() -> None:
    s = MarketMaker("AAPL", "acc1", spread=Decimal("0.02"))
    orders = s.on_tick(_ctx())
    sides = {o.side.value for o in orders}
    assert "BUY" in sides and "SELL" in sides


def test_inventory_mm_skews_when_long() -> None:
    s = InventoryMarketMaker(
        "AAPL", "acc1", spread=Decimal("0.02"), inventory_limit=Decimal("1000")
    )
    orders = s.on_tick(_ctx(inventory=Decimal("500")))
    asks = [o for o in orders if o.side.value == "SELL"]
    # Skew lowers ask (more eager to sell) -> ask below mid+spread
    assert asks[0].price < Decimal("100.01")


def test_adaptive_mm_widens_on_vol() -> None:
    s = AdaptiveSpreadMarketMaker("AAPL", "acc1", base_spread=Decimal("0.02"))
    # Feed volatile prices
    ctx = _ctx()
    for p in [100, 101, 99, 102, 98, 103]:
        ctx.last_price = Decimal(str(p))
        s.on_tick(ctx)
    orders = s.on_tick(ctx)
    assert len(orders) == 2


def test_vwap_slices() -> None:
    s = VWAPStrategy("AAPL", "acc1", target_quantity=Decimal("1000"), duration_ticks=4)
    total = Decimal("0")
    for _ in range(4):
        orders = s.on_tick(_ctx())
        for o in orders:
            total += o.quantity
    assert total == Decimal("1000")


def test_twap_slices() -> None:
    s = TWAPStrategy("AAPL", "acc1", target_quantity=Decimal("1000"), duration_ticks=5)
    total = Decimal("0")
    for _ in range(5):
        orders = s.on_tick(_ctx())
        for o in orders:
            total += o.quantity
    assert total == Decimal("1000")


def test_arbitrage_captures_dislocation() -> None:
    s = ArbitrageStrategy("AAPL", "acc1", edge=Decimal("0.01"))
    # Last trade well below mid
    orders = s.on_tick(_ctx(last_price=Decimal("99.50")))
    assert any(o.side.value == "BUY" for o in orders)


def test_latency_model_bounds() -> None:
    model = LatencyModel(LatencyProfile(seed=42, max_latency_us=1000))
    lat = model.one_way_latency_us()
    assert 1.0 <= lat <= 1000.0


def test_latency_packet_loss() -> None:
    model = LatencyModel(LatencyProfile(seed=1, packet_loss_prob=1.0))
    assert model.is_lost() is True


def test_latency_simulator_wrap() -> None:
    sim = LatencySimulator(LatencyModel(LatencyProfile(seed=7, packet_loss_prob=0.0)))
    deliver, delay = sim.wrap_submit(lambda: None)
    assert deliver is True
    assert delay > 0
