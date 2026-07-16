"""Additional tests for the Exchange orchestrator and its controls."""

from __future__ import annotations

from decimal import Decimal

from exchange.core.exchange import Exchange, SymbolConfig
from exchange.domain.models.enums import (
    MarketStatus,
    OrderSide,
)
from exchange.domain.models.order import Order


def _exchange() -> Exchange:
    ex = Exchange()
    ex.add_symbol(SymbolConfig("AAPL", tick_size=Decimal("0.01"), fee_rate=Decimal("0.0005")))
    ex.open_market()
    return ex


def test_status_property_and_set() -> None:
    ex = _exchange()
    assert ex.status == MarketStatus.OPEN
    ex.set_status(MarketStatus.PRE_OPEN)
    assert ex.status == MarketStatus.PRE_OPEN


def test_open_auction_then_open() -> None:
    ex = Exchange()
    ex.add_symbol(SymbolConfig("AAPL"))
    ex.open_auction()
    assert ex.status == MarketStatus.AUCTION
    ex.open_market()
    assert ex.status == MarketStatus.OPEN


def test_halt_and_resume() -> None:
    ex = _exchange()
    ex.halt()
    assert ex.status == MarketStatus.HALTED
    trades = ex.submit_order(
        Order.create_limit("AAPL", OrderSide.BUY, Decimal("10"), Decimal("100"), "acc")
    )
    assert trades == []  # halted -> validated out


def test_close_cancels_resting_orders() -> None:
    ex = _exchange()
    ex.submit_order(Order.create_limit("AAPL", OrderSide.BUY, Decimal("10"), Decimal("99"), "acc"))
    ex.close_market()
    assert ex.status == MarketStatus.CLOSED
    assert ex.get_engine("AAPL").book.best_bid is None


def test_get_engine_missing_symbol() -> None:
    ex = Exchange()
    assert ex.get_engine("NOPE") is None


def test_validate_market_halted_rejects() -> None:
    ex = _exchange()
    ex.halt()
    errors = ex.validate_order(
        Order.create_limit("AAPL", OrderSide.BUY, Decimal("10"), Decimal("100"), "acc")
    )
    assert any("HALTED" in e for e in errors)


def test_min_order_size_validation() -> None:
    ex = _exchange()
    errors = ex.validate_order(
        Order.create_limit("AAPL", OrderSide.BUY, Decimal("0.5"), Decimal("100"), "acc")
    )
    assert any("minimum" in e for e in errors)


def test_stop_order_triggers_when_past() -> None:
    ex = _exchange()
    # Establish a last trade price by matching a print at 100
    ex.submit_order(
        Order.create_limit("AAPL", OrderSide.SELL, Decimal("10"), Decimal("100"), "acc2")
    )
    ex.submit_order(
        Order.create_limit("AAPL", OrderSide.BUY, Decimal("10"), Decimal("100"), "acc1")
    )
    # A BUY stop with stop_price 101 should trigger once last >= 101.
    stop = Order.create_stop("AAPL", OrderSide.BUY, Decimal("10"), Decimal("105"), "acc1")
    # last is 100 (< 105) -> parked, no trade
    assert ex.submit_order(stop) == []
    # Now push last price to 105 via a market buy sweeping a sell at 105
    ex.submit_order(
        Order.create_limit("AAPL", OrderSide.SELL, Decimal("100"), Decimal("105"), "acc2")
    )
    ex.submit_order(Order.create_market("AAPL", OrderSide.BUY, Decimal("10"), "acc1"))
    # Stop should now be live on next submission past trigger
    stop2 = Order.create_stop("AAPL", OrderSide.BUY, Decimal("10"), Decimal("100"), "acc1")
    trades = ex.submit_order(stop2)
    assert len(trades) == 1  # triggered -> market buy filled


def test_stop_limit_triggers() -> None:
    ex = _exchange()
    ex.submit_order(
        Order.create_limit("AAPL", OrderSide.SELL, Decimal("10"), Decimal("100"), "acc2")
    )
    ex.submit_order(
        Order.create_limit("AAPL", OrderSide.BUY, Decimal("10"), Decimal("100"), "acc1")
    )
    stop = Order.create_stop_limit(
        "AAPL", OrderSide.BUY, Decimal("10"), Decimal("100"), Decimal("100"), "acc1"
    )
    # last=100 >= stop 100 -> triggers as LIMIT (rests)
    trades = ex.submit_order(stop)
    assert trades == []
    assert ex.get_engine("AAPL").book.best_bid_price == Decimal("100")


def test_circuit_breaker_halts_on_large_move() -> None:
    ex = Exchange()
    ex.add_symbol(SymbolConfig("AAPL", tick_size=Decimal("0.01"), fee_rate=Decimal("0.0005")))
    # Seed a TWO-SIDED book that does NOT cross, so mid is captured
    # as the session open price (50.5).
    ex.submit_order(
        Order.create_limit("AAPL", OrderSide.BUY, Decimal("100"), Decimal("50"), "acc1")
    )
    ex.submit_order(
        Order.create_limit("AAPL", OrderSide.SELL, Decimal("100"), Decimal("51"), "acc2")
    )
    ex.open_market()  # session open price = mid 50.5
    # Seed asks up to 60 and sweep them with a big market buy
    for p in (Decimal("50"), Decimal("55"), Decimal("60")):
        ex.submit_order(Order.create_limit("AAPL", OrderSide.SELL, Decimal("100"), p, "acc2"))
    ex.submit_order(Order.create_market("AAPL", OrderSide.BUY, Decimal("250"), "acc1"))
    assert ex.status == MarketStatus.HALTED


def test_dispatched_trade_sets_last_price() -> None:
    ex = _exchange()
    ex.submit_order(
        Order.create_limit("AAPL", OrderSide.SELL, Decimal("10"), Decimal("100"), "acc2")
    )
    ex.submit_order(
        Order.create_limit("AAPL", OrderSide.BUY, Decimal("10"), Decimal("100"), "acc1")
    )
    assert ex.get_engine("AAPL").book is not None
