"""Edge-case tests for market impact and Almgren-Chriss models."""

from __future__ import annotations

from decimal import Decimal

from market_impact.market_impact import (
    AlmgrenChriss,
    ImpactParams,
    MarketImpact,
)


def test_temporary_impact_zero_horizon() -> None:
    p = ImpactParams()
    assert MarketImpact.temporary_impact(p, Decimal("100"), Decimal("0")) == Decimal("0")


def test_permanent_impact_zero_adv() -> None:
    p = ImpactParams()
    assert MarketImpact.permanent_impact(p, Decimal("100"), Decimal("0")) == Decimal("0")


def test_liquidity_curve_empty_order() -> None:
    depth = [(Decimal("100"), Decimal("50")), (Decimal("101"), Decimal("50"))]
    assert MarketImpact.liquidity_consumption_curve(depth, Decimal("0")) == Decimal("0")


def test_liquidity_curve_partial_first_level() -> None:
    depth = [(Decimal("100"), Decimal("50"))]
    # want 30 of 50 available at 100 -> vwap 100
    vwap = MarketImpact.liquidity_consumption_curve(depth, Decimal("30"))
    assert vwap == Decimal("100")


def test_liquidity_curve_multi_level() -> None:
    depth = [(Decimal("100"), Decimal("50")), (Decimal("101"), Decimal("50"))]
    vwap = MarketImpact.liquidity_consumption_curve(depth, Decimal("75"))
    expected = (Decimal("50") * Decimal("100") + Decimal("25") * Decimal("101")) / Decimal("75")
    assert abs(vwap - expected) < Decimal("1e-9")


def test_slippage_signed() -> None:
    # Buying above arrival is a positive cost
    assert MarketImpact.slippage(Decimal("100"), Decimal("102"), Decimal("10")) == Decimal("20")
    # Signed value: selling below arrival yields a negative number
    assert MarketImpact.slippage(Decimal("100"), Decimal("98"), Decimal("10")) == Decimal("-20")


def test_expected_cost_positive_and_scales() -> None:
    ac = AlmgrenChriss(
        ImpactParams(permanent_impact=Decimal("0.1"), temporary_impact=Decimal("0.2"))
    )
    c1 = ac.expected_cost(Decimal("1000"), Decimal("10"))
    c2 = ac.expected_cost(Decimal("2000"), Decimal("10"))
    assert c1 > 0
    assert c2 > c1  # larger quantity -> larger cost


def test_optimal_schedule_kappa_zero() -> None:
    # Zero volatility -> linear decay branch
    ac = AlmgrenChriss(ImpactParams(volatility=Decimal("0"), risk_aversion=Decimal("1")))
    sched = ac.optimal_schedule(Decimal("1000"), Decimal("10"), n_steps=4)
    assert len(sched) == 5
    assert sched[0] == Decimal("1000")
    assert sched[-1] == Decimal("0")


def test_optimal_schedule_decreasing() -> None:
    ac = AlmgrenChriss(ImpactParams(volatility=Decimal("0.02"), risk_aversion=Decimal("1")))
    sched = ac.optimal_schedule(Decimal("1000"), Decimal("10"), n_steps=5)
    assert sched[0] == Decimal("1000")
    assert sched[-1] == Decimal("0")
    # monotonic non-increasing remaining inventory
    for i in range(len(sched) - 1):
        assert sched[i] >= sched[i + 1]


def test_optimal_schedule_invalid_inputs() -> None:
    ac = AlmgrenChriss(ImpactParams())
    assert ac.optimal_schedule(Decimal("0"), Decimal("10")) == [Decimal("0")]
    assert ac.optimal_schedule(Decimal("100"), Decimal("0")) == [Decimal("0")]
