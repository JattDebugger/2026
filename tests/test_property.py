"""Property-based tests for matching-engine invariants (hypothesis)."""

from __future__ import annotations

from decimal import Decimal

from hypothesis import given, settings
from hypothesis import strategies as st

from exchange.domain.models.enums import OrderSide
from exchange.domain.models.order import Order
from matching.matching_engine import MatchingEngine


@given(
    asks=st.lists(
        st.tuples(
            st.integers(min_value=1, max_value=1000),
            st.integers(min_value=1, max_value=1000),
        ),
        min_size=1,
        max_size=25,
    ),
    qty=st.integers(min_value=1, max_value=5000),
)
@settings(max_examples=150)
def test_market_buy_fills_within_limits(asks, qty) -> None:
    eng = MatchingEngine("AAPL")
    for i, (p, q) in enumerate(asks):
        eng.submit(
            Order.create_limit("AAPL", OrderSide.SELL, Decimal(str(q)), Decimal(str(p)), f"s{i}")
        )
    total_liq = sum((Decimal(str(q)) for _, q in asks), Decimal("0"))
    trades = eng.submit(Order.create_market("AAPL", OrderSide.BUY, Decimal(str(qty)), "acc1"))
    filled = sum((t.quantity for t in trades), Decimal("0"))
    # Never fills more than ordered or more than available.
    assert filled <= Decimal(str(qty))
    assert filled <= total_liq
    # Sweep is best-price-first, so prices are non-decreasing.
    prices = [t.price for t in trades]
    assert prices == sorted(prices)
    # If liquidity was sufficient the book is drained.
    if Decimal(str(qty)) >= total_liq:
        assert eng.book.best_ask is None


@given(
    n_levels=st.integers(min_value=2, max_value=20),
    qty=st.integers(min_value=1, max_value=10),
)
@settings(max_examples=100)
def test_fifo_same_price_fills_earliest(n_levels, qty) -> None:
    eng = MatchingEngine("AAPL")
    for i in range(n_levels):
        eng.submit(
            Order.create_limit("AAPL", OrderSide.SELL, Decimal(str(qty)), Decimal("100"), f"s{i}")
        )
    trades = eng.submit(Order.create_market("AAPL", OrderSide.BUY, Decimal(str(qty)), "acc1"))
    # Single price level: the earliest seller is hit first.
    assert trades[0].sell_account_id == "s0"


@given(
    bid=st.integers(min_value=1, max_value=500),
    ask=st.integers(min_value=1, max_value=500),
    qty=st.integers(min_value=1, max_value=100),
)
@settings(max_examples=100)
def test_non_crossing_rests(bid, ask, qty) -> None:
    eng = MatchingEngine("AAPL")
    # A buy with a price strictly below the best ask must rest, not cross.
    if bid >= ask:
        return
    eng.submit(
        Order.create_limit("AAPL", OrderSide.SELL, Decimal(str(qty)), Decimal(str(ask)), "acc2")
    )
    trades = eng.submit(
        Order.create_limit("AAPL", OrderSide.BUY, Decimal(str(qty)), Decimal(str(bid)), "acc1")
    )
    assert trades == []
    assert eng.book.best_bid_price == Decimal(str(bid))
    assert eng.book.best_ask_price == Decimal(str(ask))


@given(
    levels=st.lists(
        st.tuples(
            st.integers(min_value=1, max_value=500),
            st.integers(min_value=1, max_value=500),
        ),
        min_size=1,
        max_size=20,
    ),
)
@settings(max_examples=100)
def test_book_invariants(levels) -> None:
    """Resting book preserves price-time priority and total volume."""
    from orderbook.models.order_book import LimitOrderBook

    lob = LimitOrderBook("AAPL")
    for i, (p, q) in enumerate(levels):
        lob.add_order(
            Order.create_limit("AAPL", OrderSide.SELL, Decimal(str(q)), Decimal(str(p)), f"o{i}")
        )
    # Asks are stored in ascending price order.
    prices = [lvl.price for lvl in lob._asks.values()]
    assert prices == sorted(prices)
    # Total volume equals the sum of inputs.
    total = sum((Decimal(str(q)) for _, q in levels), Decimal("0"))
    assert lob.total_volume(OrderSide.SELL) == total
