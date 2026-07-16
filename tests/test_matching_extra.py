"""Additional matching-engine tests (fees, stops, crossing, partials)."""

from __future__ import annotations

from decimal import Decimal

from exchange.domain.models.enums import OrderSide, TradeSide
from exchange.domain.models.execution import Execution
from exchange.domain.models.order import Order
from matching.matching_engine import MatchingEngine


def _engine(on_exec: object = None) -> MatchingEngine:
    return MatchingEngine("AAPL", on_execution=on_exec, fee_rate=Decimal("0.001"))


def _collect() -> list[Execution]:
    seen: list[Execution] = []
    return seen, lambda e: seen.append(e)


def test_stop_normalizes_to_market() -> None:
    eng = _engine()
    # resting sell; a STOP buy should be normalized to MARKET and fill
    eng.submit(Order.create_limit("AAPL", OrderSide.SELL, Decimal("100"), Decimal("100"), "acc2"))
    trades = eng.submit(
        Order.create_stop("AAPL", OrderSide.BUY, Decimal("10"), Decimal("100"), "acc1")
    )
    assert len(trades) == 1
    assert trades[0].price == Decimal("100")


def test_buy_limit_below_ask_rests() -> None:
    eng = _engine()
    eng.submit(Order.create_limit("AAPL", OrderSide.SELL, Decimal("100"), Decimal("101"), "acc2"))
    trades = eng.submit(
        Order.create_limit("AAPL", OrderSide.BUY, Decimal("100"), Decimal("100"), "acc1")
    )
    assert trades == []  # 100 < best ask 101 -> rests, no cross
    assert eng.book.best_bid_price == Decimal("100")


def test_sell_limit_above_bid_rests() -> None:
    eng = _engine()
    eng.submit(Order.create_limit("AAPL", OrderSide.BUY, Decimal("100"), Decimal("100"), "acc1"))
    trades = eng.submit(
        Order.create_limit("AAPL", OrderSide.SELL, Decimal("100"), Decimal("101"), "acc2")
    )
    assert trades == []  # 101 > best bid 100 -> rests
    assert eng.book.best_ask_price == Decimal("101")


def test_partial_fill_consumes_resting() -> None:
    eng = _engine()
    eng.submit(Order.create_limit("AAPL", OrderSide.SELL, Decimal("100"), Decimal("100"), "acc2"))
    # Buy only 50 of the 100 resting -> partial fill, 50 remains
    trades = eng.submit(
        Order.create_limit("AAPL", OrderSide.BUY, Decimal("50"), Decimal("100"), "acc1")
    )
    assert len(trades) == 1
    assert trades[0].quantity == Decimal("50")
    # resting sell should still be there with 50 remaining
    assert eng.book.best_ask_price == Decimal("100")
    assert eng.book.best_ask.order_count == 1


def test_on_execution_receives_fees() -> None:
    seen, cb = _collect()
    eng = _engine(cb)
    eng.submit(Order.create_limit("AAPL", OrderSide.SELL, Decimal("100"), Decimal("100"), "acc2"))
    eng.submit(Order.create_limit("AAPL", OrderSide.BUY, Decimal("100"), Decimal("100"), "acc1"))
    # taker (aggressor) pays fee, maker pays none
    taker = [e for e in seen if e.liquidity_flag == "taker"]
    maker = [e for e in seen if e.liquidity_flag == "maker"]
    assert taker and maker
    assert taker[0].fee > 0
    assert maker[0].fee == Decimal("0")


def test_snapshot_shape() -> None:
    eng = _engine()
    eng.submit(Order.create_limit("AAPL", OrderSide.BUY, Decimal("100"), Decimal("99"), "acc1"))
    snap = eng.snapshot()
    assert snap["symbol"] == "AAPL"
    assert snap["bids"]


def test_ioc_market_partial_cancels() -> None:
    eng = _engine()
    eng.submit(Order.create_limit("AAPL", OrderSide.SELL, Decimal("30"), Decimal("100"), "acc2"))
    order = Order.create_ioc("AAPL", OrderSide.BUY, Decimal("100"), Decimal("100"), "acc1")
    trades = eng.submit(order)
    # Only 30 available; IOC remainder is cancelled
    assert len(trades) == 1
    assert trades[0].quantity == Decimal("30")
    assert eng.book.best_ask is None
    assert eng.book.best_bid is None


def test_trade_aggressor_side() -> None:
    eng = _engine()
    eng.submit(Order.create_limit("AAPL", OrderSide.SELL, Decimal("100"), Decimal("100"), "acc2"))
    trades = eng.submit(Order.create_market("AAPL", OrderSide.BUY, Decimal("100"), "acc1"))
    assert trades[0].aggressor_side == TradeSide.BUY
