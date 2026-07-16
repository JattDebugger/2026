"""Additional tests for the order book and price level internals."""

from __future__ import annotations

from decimal import Decimal

from exchange.domain.models.enums import OrderSide, OrderType
from exchange.domain.models.order import Order
from orderbook.models.order_book import LimitOrderBook
from orderbook.models.price_level import PriceLevel


def _limit(side, price, qty, oid):
    return Order(
        symbol="AAPL",
        side=side,
        order_type=OrderType.LIMIT,
        quantity=qty,
        price=price,
        account_id="acc",
        order_id=oid,
    )


def test_price_level_add_and_volume() -> None:
    lvl = PriceLevel(Decimal("100"), OrderSide.BUY)
    lvl.add_order(_limit(OrderSide.BUY, Decimal("100"), Decimal("10"), "a"))
    assert lvl.volume == Decimal("10")
    assert lvl.order_count == 1
    assert lvl.front_order.order_id == "a"


def test_price_level_partial_fill() -> None:
    lvl = PriceLevel(Decimal("100"), OrderSide.BUY)
    lvl.add_order(_limit(OrderSide.BUY, Decimal("100"), Decimal("10"), "a"))
    lvl.partial_fill("a", Decimal("4"))
    assert lvl.volume == Decimal("6")
    assert lvl.front_order.remaining_quantity == Decimal("6")


def test_price_level_remove_order() -> None:
    lvl = PriceLevel(Decimal("100"), OrderSide.BUY)
    lvl.add_order(_limit(OrderSide.BUY, Decimal("100"), Decimal("10"), "a"))
    lvl.add_order(_limit(OrderSide.BUY, Decimal("100"), Decimal("5"), "b"))
    removed = lvl.remove_order("a")
    assert removed is not None
    assert removed.order_id == "a"
    assert lvl.volume == Decimal("5")
    assert lvl.front_order.order_id == "b"


def test_price_level_remove_missing() -> None:
    lvl = PriceLevel(Decimal("100"), OrderSide.BUY)
    assert lvl.remove_order("nope") is None


def test_price_level_pop_front() -> None:
    lvl = PriceLevel(Decimal("100"), OrderSide.BUY)
    lvl.add_order(_limit(OrderSide.BUY, Decimal("100"), Decimal("10"), "a"))
    lvl.add_order(_limit(OrderSide.BUY, Decimal("100"), Decimal("5"), "b"))
    popped = lvl.pop_front()
    assert popped.order_id == "a"
    assert lvl.front_order.order_id == "b"
    assert lvl.volume == Decimal("5")


def test_book_is_crossed_true() -> None:
    lob = LimitOrderBook("AAPL")
    lob.add_order(_limit(OrderSide.BUY, Decimal("101"), Decimal("10"), "a"))
    lob.add_order(_limit(OrderSide.SELL, Decimal("100"), Decimal("10"), "b"))
    assert lob.is_crossed is True


def test_book_depth_more_levels() -> None:
    lob = LimitOrderBook("AAPL")
    lob.add_order(_limit(OrderSide.BUY, Decimal("99"), Decimal("5"), "a"))
    lob.add_order(_limit(OrderSide.BUY, Decimal("100"), Decimal("10"), "b"))
    depth = lob.depth(1)
    assert len(depth["bids"]) == 1
    assert depth["bids"][0][0] == Decimal("100")


def test_book_total_volume() -> None:
    lob = LimitOrderBook("AAPL")
    lob.add_order(_limit(OrderSide.BUY, Decimal("99"), Decimal("5"), "a"))
    lob.add_order(_limit(OrderSide.SELL, Decimal("101"), Decimal("7"), "b"))
    assert lob.total_volume(OrderSide.BUY) == Decimal("5")
    assert lob.total_volume(OrderSide.SELL) == Decimal("7")


def test_book_snapshot_shape() -> None:
    lob = LimitOrderBook("AAPL")
    lob.add_order(_limit(OrderSide.BUY, Decimal("100"), Decimal("10"), "a"))
    snap = lob.snapshot()
    assert snap["symbol"] == "AAPL"
    assert snap["best_bid"] == Decimal("100")
