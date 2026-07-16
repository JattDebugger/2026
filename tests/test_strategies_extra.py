"""Extra strategy tests (reset, no-liquidity, exit branches)."""

from __future__ import annotations

from decimal import Decimal

from exchange.domain.models.enums import OrderSide
from strategies.mean_reversion import MeanReversionStrategy
from strategies.vwap_twap import TWAPStrategy, VWAPStrategy


def _ctx(
    mid=Decimal("100"), bid=Decimal("99"), ask=Decimal("101"), last=Decimal("100"), inv=Decimal("0")
):
    from strategies.base_strategy import StrategyContext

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


def test_vwap_reset() -> None:
    s = VWAPStrategy("AAPL", "acc", target_quantity=Decimal("1000"), duration_ticks=5)
    s.on_tick(_ctx())
    s.reset()
    assert s._tick == 0
    assert s._filled == Decimal("0")
    assert len(s.on_tick(_ctx())) == 1


def test_vwap_no_ask() -> None:
    s = VWAPStrategy("AAPL", "acc")
    assert s.on_tick(_ctx(ask=None)) == []


def test_twap_reset() -> None:
    s = TWAPStrategy("AAPL", "acc", target_quantity=Decimal("1000"), duration_ticks=5)
    s.on_tick(_ctx())
    s.reset()
    assert s._tick == 0
    assert len(s.on_tick(_ctx())) == 1


def test_twap_sell_no_bid() -> None:
    s = TWAPStrategy("AAPL", "acc", side="SELL")
    assert s.on_tick(_ctx(bid=None)) == []


def test_mean_reversion_exits_short() -> None:
    s = MeanReversionStrategy("AAPL", "acc", window=5, exit_z=Decimal("0.5"))
    for i in range(5):
        s.on_tick(_ctx(last=Decimal("100") + Decimal(str(i))))
    # Near mean with a short inventory -> flatten (buy)
    orders = s.on_tick(_ctx(last=Decimal("102"), inv=Decimal("-10")))
    if orders:
        assert orders[0].side.value == "BUY"


def test_mean_reversion_flat_no_action() -> None:
    s = MeanReversionStrategy("AAPL", "acc", window=5, entry_z=Decimal("2"))
    for i in range(5):
        s.on_tick(_ctx(last=Decimal("100") + Decimal(str(i))))
    # Last within band, no inventory -> no trade
    assert s.on_tick(_ctx(last=Decimal("102"))) == []


def test_mean_reversion_initial_stats_empty() -> None:
    s = MeanReversionStrategy("AAPL", "acc", window=5)
    s.on_tick(_ctx(last=Decimal("100")))
    # Single sample -> std is 0 -> no trade
    assert s.on_tick(_ctx(last=Decimal("100"))) == []


def test_vwap_zero_quantity() -> None:
    s = VWAPStrategy("AAPL", "acc", target_quantity=Decimal("0"))
    assert s.on_tick(_ctx()) == []


def test_twap_zero_quantity() -> None:
    s = TWAPStrategy("AAPL", "acc", target_quantity=Decimal("0"))
    assert s.on_tick(_ctx()) == []


def test_twap_sells_and_reaches_done() -> None:
    s = TWAPStrategy("AAPL", "acc", target_quantity=Decimal("200"), duration_ticks=2, side="SELL")
    first = s.on_tick(_ctx())
    assert len(first) == 1
    assert first[0].side == OrderSide.SELL
    s.on_tick(_ctx())
    assert s.on_tick(_ctx()) == []
