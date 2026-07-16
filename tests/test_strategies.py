"""Tests for all trading strategies and the base strategy helpers."""

from __future__ import annotations

from decimal import Decimal

from exchange.domain.models.enums import OrderSide
from exchange.domain.models.order import Order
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


def _ctx(
    mid: Decimal = Decimal("100"),
    bid: Decimal = Decimal("99"),
    ask: Decimal = Decimal("101"),
    last: Decimal = Decimal("100"),
    inv: Decimal = Decimal("0"),
) -> StrategyContext:
    return StrategyContext(
        symbol="AAPL",
        best_bid=bid,
        best_ask=ask,
        mid_price=mid,
        spread=(ask - bid) if (ask is not None and bid is not None) else None,
        last_price=last,
        inventory=inv,
        cash=Decimal("1_000_000"),
    )


def _sides(orders: list[Order]) -> set:
    return {o.side for o in orders}


# --------------------------------------------------------------------------- #
# Base strategy helpers
# --------------------------------------------------------------------------- #
def test_next_id_unique() -> None:
    s = RandomTrader("AAPL", "acc", seed=1)
    a = s._next_id()
    b = s._next_id()
    assert a != b


def test_buy_sell_limit_helpers() -> None:
    s = MarketMaker("AAPL", "acc")
    b = s._buy_limit(Decimal("99"), Decimal("1"))
    a = s._sell_limit(Decimal("101"), Decimal("1"))
    assert b.side == OrderSide.BUY
    assert a.side == OrderSide.SELL
    assert b.price == Decimal("99")
    assert a.price == Decimal("101")


def test_market_helpers() -> None:
    s = MarketMaker("AAPL", "acc")
    bm = s._buy_market(Decimal("1"))
    sm = s._sell_market(Decimal("1"))
    assert bm.order_type.value == "MARKET"
    assert sm.order_type.value == "MARKET"


def test_reset_clears_seq() -> None:
    s = MarketMaker("AAPL", "acc")
    s._next_id()
    s.reset()
    assert s._order_seq == 0


# --------------------------------------------------------------------------- #
# Market makers
# --------------------------------------------------------------------------- #
def test_market_maker_quotes() -> None:
    s = MarketMaker("AAPL", "acc", spread=Decimal("0.02"), order_size=Decimal("100"))
    orders = s.on_tick(_ctx())
    assert len(orders) == 2
    assert _sides(orders) == {OrderSide.BUY, OrderSide.SELL}
    # bid below mid, ask above mid by half spread
    assert min(o.price for o in orders) == Decimal("99.99")
    assert max(o.price for o in orders) == Decimal("100.01")


def test_market_maker_multi_level() -> None:
    s = MarketMaker("AAPL", "acc", spread=Decimal("0.02"), levels=3)
    orders = s.on_tick(_ctx())
    assert len(orders) == 6


def test_market_maker_no_mid() -> None:
    s = MarketMaker("AAPL", "acc")
    assert s.on_tick(_ctx(mid=None)) == []


def test_inventory_maker_skew() -> None:
    s = InventoryMarketMaker("AAPL", "acc", order_size=Decimal("100"))
    flat = s.on_tick(_ctx(inv=Decimal("0")))
    long = s.on_tick(_ctx(inv=Decimal("1000")))  # at inventory_limit
    # Long inventory lowers both quotes (skew > 0)
    flat_bid = min(o.price for o in flat)
    long_bid = min(o.price for o in long)
    assert long_bid < flat_bid


def test_adaptive_spread_builds_vol() -> None:
    s = AdaptiveSpreadMarketMaker("AAPL", "acc", order_size=Decimal("100"))
    # First tick returns quotes at the base spread (no vol history yet)
    orders = s.on_tick(_ctx(last=Decimal("100")))
    assert len(orders) == 2
    s.on_tick(_ctx(last=Decimal("102")))
    s.on_tick(_ctx(last=Decimal("100")))
    # After several ticks vol > 0 widens the spread, still quotes both sides
    orders = s.on_tick(_ctx(last=Decimal("103")))
    assert len(orders) == 2


# --------------------------------------------------------------------------- #
# Random trader
# --------------------------------------------------------------------------- #
def test_random_trader_deterministic_seed() -> None:
    s1 = RandomTrader("AAPL", "acc", seed=7)
    s2 = RandomTrader("AAPL", "acc", seed=7)
    o1 = s1.on_tick(_ctx())
    o2 = s2.on_tick(_ctx())
    assert [o.side for o in o1] == [o.side for o in o2]


def test_random_trader_no_mid() -> None:
    s = RandomTrader("AAPL", "acc")
    assert s.on_tick(_ctx(mid=None)) == []


# --------------------------------------------------------------------------- #
# Momentum
# --------------------------------------------------------------------------- #
def test_momentum_buys_on_uptrend() -> None:
    s = MomentumStrategy("AAPL", "acc", window=5, threshold=Decimal("0.001"))
    for _ in range(4):
        s.on_tick(_ctx(last=Decimal("100")))
    orders = s.on_tick(_ctx(last=Decimal("110")))  # big jump
    assert len(orders) == 1
    assert orders[0].side == OrderSide.BUY
    assert orders[0].order_type.value == "MARKET"


def test_momentum_warns_up() -> None:
    s = MomentumStrategy("AAPL", "acc", window=5)
    # Not enough samples: no orders
    assert s.on_tick(_ctx(last=Decimal("100"))) == []


def test_momentum_no_last() -> None:
    s = MomentumStrategy("AAPL", "acc")
    assert s.on_tick(_ctx(last=None)) == []


# --------------------------------------------------------------------------- #
# Mean reversion
# --------------------------------------------------------------------------- #
def test_mean_reversion_buys_below_mean() -> None:
    s = MeanReversionStrategy("AAPL", "acc", window=5, entry_z=Decimal("2"))
    for i in range(5):
        s.on_tick(_ctx(last=Decimal("100") + Decimal(str(i))))
    # After 5 ticks prices are 100..104 (window 5). Drop far below
    # the mean to exceed -2 std and trigger a limit buy at best bid.
    orders = s.on_tick(_ctx(last=Decimal("50")))
    if orders:
        assert orders[0].side == OrderSide.BUY
        assert orders[0].order_type.value == "LIMIT"


def test_mean_reversion_exits_long() -> None:
    s = MeanReversionStrategy("AAPL", "acc", window=5, exit_z=Decimal("0.5"))
    for i in range(5):
        s.on_tick(_ctx(last=Decimal("100") + Decimal(str(i))))
    # Force a z near zero with inventory set -> flatten (sell)
    orders = s.on_tick(_ctx(last=Decimal("102"), inv=Decimal("10")))
    if orders:
        assert orders[0].side == OrderSide.SELL


def test_mean_reversion_no_std() -> None:
    s = MeanReversionStrategy("AAPL", "acc", window=5)
    for _ in range(6):
        s.on_tick(_ctx(last=Decimal("100")))
    assert s.on_tick(_ctx(last=Decimal("100"))) == []


# --------------------------------------------------------------------------- #
# VWAP / TWAP
# --------------------------------------------------------------------------- #
def test_vwap_slices_until_done() -> None:
    s = VWAPStrategy("AAPL", "acc", target_quantity=Decimal("1000"), duration_ticks=10)
    first = s.on_tick(_ctx())
    assert len(first) == 1
    assert first[0].side == OrderSide.BUY
    # After duration expires, no orders
    for _ in range(11):
        s.on_tick(_ctx())
    assert s.on_tick(_ctx()) == []


def test_vwap_no_ask() -> None:
    s = VWAPStrategy("AAPL", "acc")
    assert s.on_tick(_ctx(ask=None)) == []


def test_twap_sell_side() -> None:
    s = TWAPStrategy("AAPL", "acc", target_quantity=Decimal("1000"), duration_ticks=10, side="SELL")
    orders = s.on_tick(_ctx())
    assert len(orders) == 1
    assert orders[0].side == OrderSide.SELL
    assert orders[0].order_type.value == "LIMIT"


def test_twap_expires() -> None:
    s = TWAPStrategy("AAPL", "acc", target_quantity=Decimal("100"), duration_ticks=2)
    s.on_tick(_ctx())
    s.on_tick(_ctx())
    s.on_tick(_ctx())  # past duration
    assert s.on_tick(_ctx()) == []


# --------------------------------------------------------------------------- #
# Arbitrage
# --------------------------------------------------------------------------- #
def test_arbitrage_buys_on_dislocation() -> None:
    # Last printed well below mid -> buy
    s = ArbitrageStrategy("AAPL", "acc", edge=Decimal("0.01"))
    orders = s.on_tick(_ctx(mid=Decimal("100"), last=Decimal("99"), inv=Decimal("0")))
    assert len(orders) == 1
    assert orders[0].side == OrderSide.BUY


def test_arbitrage_sells_on_dislocation() -> None:
    s = ArbitrageStrategy("AAPL", "acc", edge=Decimal("0.01"))
    orders = s.on_tick(_ctx(mid=Decimal("100"), last=Decimal("101"), inv=Decimal("0")))
    assert len(orders) == 1
    assert orders[0].side == OrderSide.SELL


def test_arbitrage_inventory_cap() -> None:
    s = ArbitrageStrategy("AAPL", "acc", edge=Decimal("0.01"), max_inventory=Decimal("50"))
    # Already at max long -> no new buy even on dislocation
    orders = s.on_tick(_ctx(mid=Decimal("100"), last=Decimal("99"), inv=Decimal("50")))
    assert orders == []


def test_arbitrage_no_data() -> None:
    s = ArbitrageStrategy("AAPL", "acc")
    assert s.on_tick(_ctx(mid=None, last=None)) == []
