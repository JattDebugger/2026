"""Unit tests for the Limit Order Book."""

from __future__ import annotations

from decimal import Decimal

from exchange.domain.models.enums import OrderSide, OrderType
from exchange.domain.models.order import Order
from orderbook.models.order_book import LimitOrderBook


def _buy(price: Decimal, qty: Decimal, oid: str = "o1") -> Order:
    return Order(
        symbol="AAPL",
        side=OrderSide.BUY,
        order_type=OrderType.LIMIT,
        quantity=qty,
        price=price,
        account_id="acc",
        order_id=oid,
        client_order_id=oid,
    )


def _sell(price: Decimal, qty: Decimal, oid: str = "o1") -> Order:
    return Order(
        symbol="AAPL",
        side=OrderSide.SELL,
        order_type=OrderType.LIMIT,
        quantity=qty,
        price=price,
        account_id="acc",
        order_id=oid,
        client_order_id=oid,
    )


def test_best_bid_ask_empty(lob: LimitOrderBook) -> None:
    assert lob.best_bid_price is None
    assert lob.best_ask_price is None
    assert lob.spread is None
    assert lob.mid_price is None


def test_add_and_best_bid(lob: LimitOrderBook) -> None:
    lob.add_order(_buy(Decimal("100.00"), Decimal("10")))
    assert lob.best_bid_price == Decimal("100.00")
    assert lob.best_ask_price is None


def test_fifo_priority_within_level(lob: LimitOrderBook) -> None:
    lob.add_order(_buy(Decimal("100.00"), Decimal("10"), "a"))
    lob.add_order(_buy(Decimal("100.00"), Decimal("5"), "b"))
    level = lob.best_bid
    assert level.front_order.client_order_id == "a"
    assert level.order_count == 2
    assert level.volume == Decimal("15")


def test_cancel_order(lob: LimitOrderBook) -> None:
    lob.add_order(_buy(Decimal("100.00"), Decimal("10"), "a"))
    removed = lob.cancel_order("a")
    assert removed is not None
    assert removed.client_order_id == "a"
    assert lob.best_bid is None


def test_cancel_missing_returns_none(lob: LimitOrderBook) -> None:
    assert lob.cancel_order("nope") is None


def test_modify_order(lob: LimitOrderBook) -> None:
    lob.add_order(_buy(Decimal("100.00"), Decimal("10"), "a"))
    updated = _buy(Decimal("100.50"), Decimal("20"), "a")
    lob.modify_order(updated)
    assert lob.best_bid_price == Decimal("100.50")
    assert lob.best_bid.volume == Decimal("20")


def test_spread_and_mid(lob: LimitOrderBook) -> None:
    lob.add_order(_buy(Decimal("100.00"), Decimal("10")))
    lob.add_order(_sell(Decimal("101.00"), Decimal("10")))
    assert lob.spread == Decimal("1.00")
    assert lob.mid_price == Decimal("100.50")


def test_is_crossed_false(lob: LimitOrderBook) -> None:
    lob.add_order(_buy(Decimal("100.00"), Decimal("10")))
    lob.add_order(_sell(Decimal("101.00"), Decimal("10")))
    assert lob.is_crossed is False


def test_depth_levels(lob: LimitOrderBook) -> None:
    lob.add_order(_buy(Decimal("99.00"), Decimal("5")))
    lob.add_order(_buy(Decimal("100.00"), Decimal("10")))
    lob.add_order(_sell(Decimal("101.00"), Decimal("7")))
    lob.add_order(_sell(Decimal("102.00"), Decimal("3")))
    depth = lob.depth(2)
    assert len(depth["bids"]) == 2
    assert len(depth["asks"]) == 2
    assert depth["bids"][0][0] == Decimal("100.00")


def test_total_volume(lob: LimitOrderBook) -> None:
    lob.add_order(_buy(Decimal("100.00"), Decimal("10")))
    lob.add_order(_buy(Decimal("99.00"), Decimal("5")))
    assert lob.total_volume(OrderSide.BUY) == Decimal("15")


def test_clear(lob: LimitOrderBook) -> None:
    lob.add_order(_buy(Decimal("100.00"), Decimal("10")))
    lob.add_order(_sell(Decimal("101.00"), Decimal("10")))
    lob.clear()
    assert lob.best_bid is None
    assert lob.best_ask is None
