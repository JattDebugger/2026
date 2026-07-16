"""Unit tests for the Matching Engine."""

from __future__ import annotations

from decimal import Decimal

from exchange.domain.models.enums import OrderSide, TradeSide
from exchange.domain.models.order import Order
from matching.matching_engine import MatchingEngine


def _engine() -> MatchingEngine:
    return MatchingEngine("AAPL")


def test_limit_buy_fills_against_resting_sell() -> None:
    eng = _engine()
    eng.submit(Order.create_limit("AAPL", OrderSide.SELL, Decimal("100"), Decimal("101"), "acc2"))
    trades = eng.submit(
        Order.create_limit("AAPL", OrderSide.BUY, Decimal("100"), Decimal("101"), "acc1")
    )
    assert len(trades) == 1
    assert trades[0].price == Decimal("101")
    assert trades[0].quantity == Decimal("100")
    assert trades[0].aggressor_side == TradeSide.BUY


def test_passive_limit_rests() -> None:
    eng = _engine()
    trades = eng.submit(
        Order.create_limit("AAPL", OrderSide.BUY, Decimal("100"), Decimal("99"), "acc1")
    )
    assert trades == []
    assert eng.book.best_bid_price == Decimal("99")


def test_partial_fill() -> None:
    eng = _engine()
    eng.submit(Order.create_limit("AAPL", OrderSide.SELL, Decimal("50"), Decimal("100"), "acc2"))
    trades = eng.submit(
        Order.create_limit("AAPL", OrderSide.BUY, Decimal("100"), Decimal("100"), "acc1")
    )
    assert len(trades) == 1
    assert trades[0].quantity == Decimal("50")
    # Remaining buy should rest
    assert eng.book.best_bid_price == Decimal("100")


def test_ioc_cancels_remainder() -> None:
    eng = _engine()
    eng.submit(Order.create_limit("AAPL", OrderSide.SELL, Decimal("50"), Decimal("100"), "acc2"))
    order = Order.create_ioc("AAPL", OrderSide.BUY, Decimal("100"), Decimal("100"), "acc1")
    trades = eng.submit(order)
    assert len(trades) == 1
    # IOC remainder must not rest
    assert eng.book.best_bid is None


def test_fok_rejected_if_insufficient_liquidity() -> None:
    eng = _engine()
    eng.submit(Order.create_limit("AAPL", OrderSide.SELL, Decimal("50"), Decimal("100"), "acc2"))
    order = Order.create_fok("AAPL", OrderSide.BUY, Decimal("200"), Decimal("100"), "acc1")
    trades = eng.submit(order)
    assert trades == []
    # FOK rejected -> order must not rest in the book
    assert eng.book.best_bid is None


def test_fok_fills_if_sufficient() -> None:
    eng = _engine()
    eng.submit(Order.create_limit("AAPL", OrderSide.SELL, Decimal("200"), Decimal("100"), "acc2"))
    order = Order.create_fok("AAPL", OrderSide.BUY, Decimal("200"), Decimal("100"), "acc1")
    trades = eng.submit(order)
    assert len(trades) == 1
    # Fully filled -> both sides consumed, book empty
    assert eng.book.best_ask is None
    assert eng.book.best_bid is None


def test_market_order_sweeps() -> None:
    eng = _engine()
    eng.submit(Order.create_limit("AAPL", OrderSide.SELL, Decimal("50"), Decimal("100"), "acc2"))
    eng.submit(Order.create_limit("AAPL", OrderSide.SELL, Decimal("50"), Decimal("101"), "acc3"))
    trades = eng.submit(Order.create_market("AAPL", OrderSide.BUY, Decimal("80"), "acc1"))
    assert len(trades) == 2
    assert sum((t.quantity for t in trades), Decimal("0")) == Decimal("80")


def test_empty_book_market_no_trade() -> None:
    eng = _engine()
    trades = eng.submit(Order.create_market("AAPL", OrderSide.BUY, Decimal("10"), "acc1"))
    assert trades == []


def test_price_time_priority() -> None:
    eng = _engine()
    eng.submit(Order.create_limit("AAPL", OrderSide.SELL, Decimal("100"), Decimal("100"), "acc2"))
    eng.submit(Order.create_limit("AAPL", OrderSide.SELL, Decimal("100"), Decimal("100"), "acc3"))
    # Buy 100 should hit the earlier seller first (acc2)
    trades = eng.submit(Order.create_market("AAPL", OrderSide.BUY, Decimal("100"), "acc1"))
    assert trades[0].sell_account_id == "acc2"


def test_cancel_resting_order() -> None:
    eng = _engine()
    order = Order.create_limit("AAPL", OrderSide.BUY, Decimal("100"), Decimal("99"), "acc1")
    eng.submit(order)
    removed = eng.cancel(order.order_id)
    assert removed is not None
    assert eng.book.best_bid is None
