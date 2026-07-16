"""Additional tests for the analytics engine."""

from __future__ import annotations

from decimal import Decimal

from analytics.analytics_engine import AnalyticsEngine
from exchange.domain.models.enums import TradeSide
from exchange.domain.models.trade import Trade


def _trade(price: Decimal, qty: Decimal) -> Trade:
    return Trade(
        symbol="AAPL",
        price=price,
        quantity=qty,
        aggressor_side=TradeSide.BUY,
        buy_order_id="b",
        sell_order_id="s",
        buy_account_id="a",
        sell_account_id="a",
    )


def test_calmar() -> None:
    eng = AnalyticsEngine()
    assert eng.calmar_ratio(0.2, 0.1) == 2.0
    assert eng.calmar_ratio(0.2, 0.0) == 0.0


def test_returns_from_pnl() -> None:
    eng = AnalyticsEngine()
    rets = eng.returns_from_pnl([Decimal("0"), Decimal("10"), Decimal("5")])
    # First return is measured from a zero baseline
    assert rets[0] == 0.0
    assert rets[1] == 10.0
    assert rets[2] == -5.0


def test_expectancy_empty() -> None:
    eng = AnalyticsEngine()
    assert eng.expectancy([]) == Decimal("0")


def test_profit_factor_no_loss() -> None:
    eng = AnalyticsEngine()
    assert eng.profit_factor([Decimal("10"), Decimal("5")]) == float("inf")


def test_profit_factor_flat() -> None:
    eng = AnalyticsEngine()
    assert eng.profit_factor([Decimal("0"), Decimal("0")]) == 0.0


def test_win_rate_empty() -> None:
    eng = AnalyticsEngine()
    assert eng.win_rate([]) == 0.0


def test_inventory_turnover() -> None:
    eng = AnalyticsEngine()
    positions = [Decimal("10"), Decimal("-5"), Decimal("20")]
    tv = eng.inventory_turnover(positions, Decimal("350"))
    avg = sum((abs(p) for p in positions), Decimal("0")) / Decimal("3")
    assert tv == Decimal("350") / avg


def test_inventory_turnover_empty() -> None:
    eng = AnalyticsEngine()
    assert eng.inventory_turnover([], Decimal("10")) == Decimal("0")
    assert eng.inventory_turnover([Decimal("0")], Decimal("10")) == Decimal("0")


def test_latency_stats_empty() -> None:
    eng = AnalyticsEngine()
    assert eng.latency_stats([]) == {
        "mean": 0.0,
        "p50": 0.0,
        "p95": 0.0,
        "p99": 0.0,
        "max": 0.0,
    }


def test_latency_stats_pct() -> None:
    eng = AnalyticsEngine()
    # 6 elements: p50 -> index min(5, int(0.5*6)=3 -> 40
    stats = eng.latency_stats([10.0, 20.0, 30.0, 40.0, 50.0, 60.0])
    assert stats["mean"] == 35.0
    assert stats["max"] == 60.0
    assert stats["p50"] == 40.0
    assert stats["p95"] == 60.0  # capped at last index


def test_turnover_metric() -> None:
    eng = AnalyticsEngine()
    assert eng.turnover([_trade(Decimal("10"), Decimal("2"))]) == Decimal("20")


def test_full_report() -> None:
    eng = AnalyticsEngine()
    # Series with a drawdown: 0 -> 150 -> 100
    report = eng.full_report(
        pnl_series=[Decimal("0"), Decimal("150"), Decimal("100")],
        trades=[_trade(Decimal("10"), Decimal("5"))],
        latencies_us=[100.0, 200.0, 300.0],
    )
    assert report.total_pnl == Decimal("250")  # sum of the series
    assert report.trades == 1
    assert report.avg_latency_us == 200.0
    assert report.max_drawdown > 0  # fell back from 150 to 100
    assert report.sharpe != 0.0 or report.sortino != 0.0
