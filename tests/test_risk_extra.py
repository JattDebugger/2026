"""Tests for risk engine alerts, limits, and liquidation."""

from __future__ import annotations

from decimal import Decimal

from exchange.domain.models.enums import OrderSide
from exchange.domain.models.execution import Execution
from exchange.domain.models.position import Position
from risk.risk_engine import (
    RiskAlertSeverity,
    RiskEngine,
    RiskLimits,
)


def _exec(side: OrderSide, price: Decimal, qty: Decimal, acct: str = "acc") -> Execution:
    return Execution(
        order_id="o",
        symbol="AAPL",
        side=side,
        price=price,
        quantity=qty,
        account_id=acct,
        trade_id="t",
    )


def _capture(re: RiskEngine) -> list:
    alerts: list = []
    re._on_alert = lambda a: alerts.append(a)
    return alerts


def test_daily_loss_critical() -> None:
    re = RiskEngine()
    re.register_account("acc", Decimal("100000"))
    re.set_limits(RiskLimits(account_id="acc", max_daily_loss=Decimal("100")))
    re.apply_execution(_exec(OrderSide.BUY, Decimal("100"), Decimal("100")))
    alerts = _capture(re)
    re.apply_execution(_exec(OrderSide.SELL, Decimal("50"), Decimal("100")))
    assert any(a.severity == RiskAlertSeverity.CRITICAL for a in alerts)
    assert re._daily_pnl["acc"] == Decimal("-5000")


def test_gross_exposure_warning() -> None:
    re = RiskEngine()
    re.register_account("acc", Decimal("100000"))
    re.set_limits(RiskLimits(account_id="acc", max_gross_exposure=Decimal("1000")))
    re._positions["acc"] = {
        "AAPL": Position(
            symbol="AAPL",
            quantity=Decimal("200"),
            avg_price=Decimal("10"),
            market_price=Decimal("10"),
        ),
    }
    alerts = _capture(re)
    re._check_limits("acc", "AAPL")
    assert any(a.severity == RiskAlertSeverity.WARNING for a in alerts)


def test_leverage_warning() -> None:
    re = RiskEngine()
    re.register_account("acc", Decimal("100"))
    re.set_limits(RiskLimits(account_id="acc", max_leverage=Decimal("4")))
    re._positions["acc"] = {
        "AAPL": Position(
            symbol="AAPL",
            quantity=Decimal("1000"),
            avg_price=Decimal("10"),
            market_price=Decimal("10"),
        ),
    }
    alerts = _capture(re)
    re._check_limits("acc", "AAPL")
    assert re.leverage("acc") == Decimal("100")
    assert any(a.severity == RiskAlertSeverity.WARNING for a in alerts)


def test_liquidation_threshold() -> None:
    re = RiskEngine()
    re.register_account("acc", Decimal("1000"))
    re.set_limits(RiskLimits(account_id="acc", liquidation_threshold=Decimal("0.8")))
    re._positions["acc"] = {
        "AAPL": Position(
            symbol="AAPL",
            quantity=Decimal("900"),
            avg_price=Decimal("1"),
            market_price=Decimal("1"),
        ),
    }
    # gross exposure 900 / margin 1000 = 0.9 >= 0.8 -> liquidation
    assert re.margin_used_pct("acc") == Decimal("0.9")
    assert re.check_liquidation("acc") is True
    alerts = _capture(re)
    re._check_limits("acc", "AAPL")
    assert any(a.severity == RiskAlertSeverity.LIQUIDATION for a in alerts)


def test_no_limits_returns_empty() -> None:
    re = RiskEngine()
    # No limits registered -> check_order reports unknown account
    errs = re.check_order(_exec(OrderSide.BUY, Decimal("100"), Decimal("10")))
    assert any("No risk limits" in e for e in errs)
    # apply_execution without limits is a no-op on alerts
    alerts = _capture(re)
    re.apply_execution(_exec(OrderSide.BUY, Decimal("100"), Decimal("10")))
    assert alerts == []


def test_metrics_zero_margin() -> None:
    re = RiskEngine()
    re.register_account("acc", Decimal("0"))
    assert re.gross_exposure("acc") == Decimal("0")
    assert re.leverage("acc") == Decimal("0")
    assert re.margin_used_pct("acc") == Decimal("0")


def test_inventory_and_unrealized() -> None:
    re = RiskEngine()
    re.register_account("acc", Decimal("100000"))
    re._positions["acc"] = {
        "AAPL": Position(
            symbol="AAPL",
            quantity=Decimal("50"),
            avg_price=Decimal("100"),
            market_price=Decimal("110"),
        ),
    }
    assert re.inventory("acc", "AAPL") == Decimal("50")
    assert re.inventory("acc") == Decimal("50")
    assert re.unrealized_pnl("acc") == Decimal("500")


def test_set_limits_registers_account() -> None:
    re = RiskEngine()
    re.set_limits(RiskLimits(account_id="acc"))
    assert "acc" in re._limits
    assert "acc" in re._positions
