"""Tests for the execution handler."""

from __future__ import annotations

from decimal import Decimal

from exchange.domain.models.account import Account
from exchange.domain.models.enums import OrderSide
from exchange.domain.models.execution import Execution
from exchange.domain.models.trade import Trade
from execution.execution_handler import ExecutionHandler, ExecutionReport


def _trade() -> Trade:
    return Trade(
        symbol="AAPL",
        price=Decimal("100"),
        quantity=Decimal("10"),
        aggressor_side="BUY",
        buy_order_id="b1",
        sell_order_id="s1",
        buy_account_id="acc1",
        sell_account_id="acc2",
    )


def test_apply_trade_updates_accounts() -> None:
    accounts = {
        "acc1": Account(account_id="acc1", cash_balance=Decimal("1_000_000")),
        "acc2": Account(account_id="acc2", cash_balance=Decimal("1_000_000")),
    }
    handler = ExecutionHandler(accounts)
    executions = handler.apply_trade(_trade())
    assert len(executions) == 2
    assert accounts["acc1"].positions["AAPL"].quantity == Decimal("10")
    assert accounts["acc2"].positions["AAPL"].quantity == Decimal("-10")


def test_make_report_callback() -> None:
    seen = []
    handler = ExecutionHandler(on_report=lambda r: seen.append(r))
    report = handler.make_report(
        "b1",
        "AAPL",
        OrderSide.BUY,
        Decimal("100"),
        Decimal("10"),
        Decimal("0"),
        "FILLED",
        Decimal("0.05"),
    )
    assert isinstance(report, ExecutionReport)
    assert len(seen) == 1
    assert seen[0].order_id == "b1"


def test_apply_trade_emits_execution() -> None:
    seen = []
    handler = ExecutionHandler(on_execution=lambda e: seen.append(e))
    handler.apply_trade(_trade())
    assert len(seen) == 2
    assert all(isinstance(e, Execution) for e in seen)
    assert {e.side.value for e in seen} == {"BUY", "SELL"}
