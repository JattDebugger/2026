"""Benchmarks for the matching engine and order book.

Uses pytest-benchmark if available; falls back to a simple timing loop.
Targets: measure matching throughput and order book operation latency.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from exchange.domain.models.enums import OrderSide
from exchange.domain.models.order import Order
from matching.matching_engine import MatchingEngine
from orderbook.models.order_book import LimitOrderBook


def _seed_book(eng: MatchingEngine, n: int) -> None:
    for i in range(n):
        price = Decimal("100.00") + Decimal(str(i)) * Decimal("0.01")
        eng.submit(Order.create_limit("AAPL", OrderSide.SELL, Decimal("10"), price, f"seed-{i}"))


def test_bench_matching_throughput(benchmark) -> None:  # type: ignore[name-defined]
    eng = MatchingEngine("AAPL")
    _seed_book(eng, 100)

    def _run() -> int:
        trades = eng.submit(Order.create_market("AAPL", OrderSide.BUY, Decimal("50"), "aggr"))
        return len(trades)

    result = benchmark(_run)
    assert result >= 1


def test_bench_orderbook_insert(benchmark) -> None:  # type: ignore[name-defined]
    lob = LimitOrderBook("AAPL")

    def _run() -> None:
        lob.add_order(
            Order.create_limit("AAPL", OrderSide.BUY, Decimal("10"), Decimal("99.50"), "bench")
        )

    benchmark(_run)
    assert lob.best_bid_price is not None


def test_bench_depth_query(benchmark) -> None:  # type: ignore[name-defined]
    eng = MatchingEngine("AAPL")
    _seed_book(eng, 50)

    def _run() -> dict:
        return eng.book.depth(10)

    result = benchmark(_run)
    assert "bids" in result and "asks" in result


@pytest.mark.parametrize("n_orders", [1_000, 10_000])
def test_matching_scale(n_orders: int) -> None:
    """Smoke benchmark for large order books (no pytest-benchmark dep)."""
    eng = MatchingEngine("AAPL")
    _seed_book(eng, n_orders // 10)
    trades = eng.submit(Order.create_market("AAPL", OrderSide.BUY, Decimal(str(n_orders)), "big"))
    assert len(trades) >= 1
