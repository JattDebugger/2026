"""Unit tests for core domain models."""

from __future__ import annotations

from decimal import Decimal

import pytest

from exchange.domain.models.enums import OrderSide, OrderType, TimeInForce
from exchange.domain.models.execution import Execution
from exchange.domain.models.order import Order
from exchange.domain.models.position import Position
from exchange.domain.models.trade import Trade


def test_order_limit_requires_price() -> None:
    with pytest.raises(ValueError):
        Order.create_limit("AAPL", OrderSide.BUY, Decimal("10"), None, "acc")


def test_order_market_rejects_price() -> None:
    with pytest.raises(ValueError):
        Order(
            symbol="AAPL",
            side=OrderSide.BUY,
            order_type=OrderType.MARKET,
            quantity=Decimal("10"),
            price=Decimal("100"),
            account_id="acc",
        )


def test_order_remaining_quantity() -> None:
    o = Order.create_limit("AAPL", OrderSide.BUY, Decimal("100"), Decimal("10"), "acc")
    partial = o.model_copy(update={"filled_quantity": Decimal("30")})
    assert partial.remaining_quantity == Decimal("70")
    assert partial.is_active
    assert not partial.is_complete


def test_order_factories() -> None:
    assert (
        Order.create_ioc("AAPL", OrderSide.BUY, Decimal("10"), Decimal("10"), "acc").time_in_force
        == TimeInForce.IOC
    )
    assert (
        Order.create_fok("AAPL", OrderSide.BUY, Decimal("10"), Decimal("10"), "acc").time_in_force
        == TimeInForce.FOK
    )
    assert (
        Order.create_stop("AAPL", OrderSide.BUY, Decimal("10"), Decimal("90"), "acc").order_type
        == OrderType.STOP
    )


def test_trade_notional() -> None:
    t = Trade(
        symbol="AAPL",
        price=Decimal("100"),
        quantity=Decimal("5"),
        aggressor_side="BUY",
        buy_order_id="b",
        sell_order_id="s",
        buy_account_id="acc1",
        sell_account_id="acc2",
    )
    assert t.notional == Decimal("500")


def test_execution_signed_quantity() -> None:
    buy = Execution(
        order_id="o",
        symbol="AAPL",
        side=OrderSide.BUY,
        price=Decimal("100"),
        quantity=Decimal("5"),
        account_id="acc",
        trade_id="t",
    )
    sell = Execution(
        order_id="o",
        symbol="AAPL",
        side=OrderSide.SELL,
        price=Decimal("100"),
        quantity=Decimal("5"),
        account_id="acc",
        trade_id="t",
    )
    assert buy.signed_quantity == Decimal("5")
    assert sell.signed_quantity == Decimal("-5")


def test_position_open_and_increase() -> None:
    p = Position(symbol="AAPL")
    p.apply_fill("BUY", Decimal("100"), Decimal("10"))
    assert p.quantity == Decimal("100")
    assert p.avg_price == Decimal("10")
    p.apply_fill("BUY", Decimal("100"), Decimal("12"))
    assert p.quantity == Decimal("200")
    assert p.avg_price == Decimal("11")


def test_position_reduce_realizes_pnl() -> None:
    p = Position(symbol="AAPL")
    p.apply_fill("BUY", Decimal("100"), Decimal("10"))
    p.apply_fill("SELL", Decimal("100"), Decimal("15"))
    assert p.quantity == Decimal("0")
    assert p.realized_pnl == Decimal("500")
    assert p.unrealized_pnl == Decimal("0")


def test_position_flip() -> None:
    p = Position(symbol="AAPL")
    p.apply_fill("BUY", Decimal("100"), Decimal("10"))
    p.apply_fill("SELL", Decimal("150"), Decimal("12"))
    assert p.quantity == Decimal("-50")
    assert p.avg_price == Decimal("12")
    assert p.realized_pnl == Decimal("200")


def test_position_unrealized_pnl() -> None:
    p = Position(
        symbol="AAPL", quantity=Decimal("100"), avg_price=Decimal("10"), market_price=Decimal("12")
    )
    assert p.unrealized_pnl == Decimal("200")
