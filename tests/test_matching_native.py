"""Integration tests for the native Cython matching engine.

The native ``MatchingEngineNative`` must produce trades that are
*semantically identical* to the pure-Python ``MatchingEngine`` for the
same order stream, while preserving FIFO / price-time priority and
cancellation behaviour.

Because the native engine round-trips prices/quantities through
``float`` (and the Python engine uses ``Decimal``), comparisons are done
on normalized values (``Decimal`` rebuilt from ``str``), not raw string
forms. Order ids are injected explicitly so both engines share the same
resting-order identifiers and matching partners can be compared 1:1.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from exchange.domain.models.enums import OrderSide, OrderType
from exchange.domain.models.order import Order
from matching.matching_engine import MatchingEngine as PyEngine
from matching._matching_engine import MatchingEngineNative as NativeEngine

# Use explicit, deterministic ids so both engines attribute trades to the
# same resting orders.
SELL_IDS = [f"s{i}" for i in range(200)]
BUY_IDS = [f"b{i}" for i in range(200)]


def _norm(value) -> Decimal:
    """Normalize a price/quantity to a canonical Decimal."""
    return Decimal(str(value))


def _normalize(trades: list) -> list[tuple]:
    """Project trades to comparable semantic tuples (partner ids + values)."""
    out = []
    for t in trades:
        out.append(
            (
                _norm(t.price),
                _norm(t.quantity),
                t.aggressor_side.value,
                t.buy_order_id,
                t.sell_order_id,
            )
        )
    return out


def _mk_limit(oid: str, side: OrderSide, qty: str, price: str) -> Order:
    """Build a limit order with an EXPLICIT order_id for parity comparison."""
    return Order(
        order_id=oid,
        symbol="AAPL",
        side=side,
        order_type=OrderType.LIMIT,
        quantity=Decimal(qty),
        price=Decimal(price),
        account_id="acc",
    )


def _mk_market(oid: str, side: OrderSide, qty: str) -> Order:
    """Build a market order with an EXPLICIT order_id for parity comparison."""
    return Order(
        order_id=oid,
        symbol="AAPL",
        side=side,
        order_type=OrderType.MARKET,
        quantity=Decimal(qty),
        account_id="acc",
    )


def _run_sequence(engine_cls, orders: list[Order]) -> list[tuple]:
    eng = engine_cls("AAPL", fee_rate=Decimal("0"))
    all_trades: list = []
    for o in orders:
        all_trades.extend(eng.submit(o))
    return _normalize(all_trades)


def test_native_matches_python_limit_market_cross() -> None:
    sell = [
        _mk_limit(SELL_IDS[i], OrderSide.SELL, "100", str(100 + i))
        for i in range(50)
    ]
    buy = [
        _mk_market(BUY_IDS[i], OrderSide.BUY, "100")
        for i in range(50)
    ]
    seq = sell + buy

    py = _run_sequence(PyEngine, seq)
    nat = _run_sequence(NativeEngine, seq)
    assert nat == py
    assert len(nat) == 50  # each market buy crosses one resting sell


def test_native_matches_python_fifo_partial_fill() -> None:
    # One large resting sell; three small buys arrive FIFO.
    resting = _mk_limit(SELL_IDS[0], OrderSide.SELL, "300", "100")
    buys = [
        _mk_market(BUY_IDS[i], OrderSide.BUY, "100")
        for i in range(3)
    ]
    seq = [resting] + buys

    py = _run_sequence(PyEngine, seq)
    nat = _run_sequence(NativeEngine, seq)
    assert nat == py
    # 3 trades, each 100 qty, all against the single resting order
    assert len(nat) == 3
    for price, qty, _side, _b, s in nat:
        assert price == Decimal("100") and qty == Decimal("100") and s == SELL_IDS[0]


def test_native_matches_python_price_time_priority() -> None:
    # Two price levels; aggressive buy must consume the better (lower) ask first.
    asks_low = _mk_limit(SELL_IDS[0], OrderSide.SELL, "100", "100")
    asks_high = _mk_limit(SELL_IDS[1], OrderSide.SELL, "100", "101")
    buy = _mk_market(BUY_IDS[0], OrderSide.BUY, "200")
    seq = [asks_low, asks_high, buy]

    nat = _run_sequence(NativeEngine, seq)
    py = _run_sequence(PyEngine, seq)
    assert nat == py
    # first 100 at price 100 (low), remaining 100 at price 101 (high)
    assert nat[0] == (Decimal("100"), Decimal("100"), "BUY", BUY_IDS[0], SELL_IDS[0])
    assert nat[1] == (Decimal("101"), Decimal("100"), "BUY", BUY_IDS[0], SELL_IDS[1])


def test_native_best_prices_after_rest() -> None:
    eng = NativeEngine("AAPL", fee_rate=Decimal("0"))
    eng.submit(Order.create_limit("AAPL", OrderSide.BUY, Decimal("100"), Decimal("99"), "b0"))
    eng.submit(Order.create_limit("AAPL", OrderSide.SELL, Decimal("100"), Decimal("101"), "s0"))
    assert eng.best_bid_price() == Decimal("99")
    assert eng.best_ask_price() == Decimal("101")


def test_native_cancel_removes_liquidity() -> None:
    eng = NativeEngine("AAPL", fee_rate=Decimal("0"))
    resting = Order(
        order_id="s0",
        symbol="AAPL",
        side=OrderSide.SELL,
        order_type=OrderType.LIMIT,
        quantity=Decimal("100"),
        price=Decimal("100"),
        account_id="acc",
    )
    eng.submit(resting)
    assert eng.best_ask_price() == Decimal("100")
    eng.cancel("s0")
    assert eng.best_ask_price() is None


def test_native_fok_reject_when_insufficient() -> None:
    eng = NativeEngine("AAPL", fee_rate=Decimal("0"))
    eng.submit(Order.create_limit("AAPL", OrderSide.SELL, Decimal("50"), Decimal("100"), "s0"))
    # FOK buy of 100 cannot be filled -> no trades, nothing rests
    trades = eng.submit(
        Order.create_fok("AAPL", OrderSide.BUY, Decimal("100"), Decimal("100"), "b0")
    )
    assert trades == []
    assert eng.best_bid_price() is None  # FOK does not rest
    assert eng.best_ask_price() == Decimal("100")  # original sell still there
