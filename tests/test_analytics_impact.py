"""Tests for analytics and market impact models."""

from __future__ import annotations

from decimal import Decimal

from market_impact.market_impact import AlmgrenChriss, ImpactParams, MarketImpact

from analytics.analytics_engine import AnalyticsEngine


def test_sharpe_ratio_basic() -> None:
    eng = AnalyticsEngine()
    rets = [0.01, 0.02, -0.01, 0.03, 0.0]
    val = eng.sharpe_ratio(rets)
    assert val > 0


def test_sharpe_zero_std() -> None:
    eng = AnalyticsEngine()
    assert eng.sharpe_ratio([0.0, 0.0, 0.0]) == 0.0


def test_sortino_ratio() -> None:
    eng = AnalyticsEngine()
    rets = [0.01, -0.02, 0.03, -0.01, 0.02]
    assert eng.sortino_ratio(rets) != 0.0


def test_max_drawdown() -> None:
    eng = AnalyticsEngine()
    # Peak reaches 120, then troughs to 80 -> max decline 40 (not 50,
    # since 130 occurs after the trough and resets the running peak).
    curve = [100.0, 120.0, 90.0, 110.0, 80.0, 130.0]
    dd, dd_pct = eng.max_drawdown(curve)
    assert dd == 40.0
    assert abs(dd_pct - (40.0 / 120.0)) < 1e-9


def test_profit_factor() -> None:
    eng = AnalyticsEngine()
    pnls = [Decimal("10"), Decimal("-5"), Decimal("20"), Decimal("-3")]
    assert abs(eng.profit_factor(pnls) - (30.0 / 8.0)) < 1e-9


def test_win_rate() -> None:
    eng = AnalyticsEngine()
    pnls = [Decimal("10"), Decimal("-5"), Decimal("20"), Decimal("-3")]
    assert eng.win_rate(pnls) == 0.5


def test_expectancy() -> None:
    eng = AnalyticsEngine()
    pnls = [Decimal("10"), Decimal("-5"), Decimal("20"), Decimal("-3")]
    assert eng.expectancy(pnls) == Decimal("22") / Decimal("4")


def test_implementation_shortfall() -> None:
    eng = AnalyticsEngine()
    is_buy = eng.implementation_shortfall(Decimal("100"), Decimal("102"), Decimal("10"), "BUY")
    assert is_buy == Decimal("20")
    is_sell = eng.implementation_shortfall(Decimal("100"), Decimal("98"), Decimal("10"), "SELL")
    assert is_sell == Decimal("20")


def test_latency_stats() -> None:
    eng = AnalyticsEngine()
    stats = eng.latency_stats([10.0, 20.0, 30.0, 40.0, 50.0])
    assert stats["mean"] == 30.0
    assert stats["p50"] == 30.0
    assert stats["max"] == 50.0


def test_market_impact_slippage() -> None:
    slip = MarketImpact.slippage(Decimal("100"), Decimal("101"), Decimal("10"))
    assert slip == Decimal("10")


def test_market_impact_liquidity_curve() -> None:
    depth = [(Decimal("100"), Decimal("50")), (Decimal("101"), Decimal("50"))]
    vwap = MarketImpact.liquidity_consumption_curve(depth, Decimal("75"))
    # 50@100 + 25@101 = 5000 + 2525 = 7525 / 75 = 100.333...
    assert vwap == Decimal("7525") / Decimal("75")


def test_almgren_chriss_schedule() -> None:
    ac = AlmgrenChriss(ImpactParams(volatility=Decimal("0.02"), risk_aversion=Decimal("1")))
    sched = ac.optimal_schedule(Decimal("1000"), Decimal("10"), n_steps=5)
    assert len(sched) == 6
    assert sched[0] == Decimal("1000")
    assert sched[-1] == Decimal("0")


def test_almgren_chriss_cost_positive() -> None:
    ac = AlmgrenChriss(
        ImpactParams(permanent_impact=Decimal("0.1"), temporary_impact=Decimal("0.2"))
    )
    cost = ac.expected_cost(Decimal("1000"), Decimal("10"))
    assert cost > 0
