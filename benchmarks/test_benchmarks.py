"""Benchmarks for the hot paths (matching, order book, risk, analytics)."""

from __future__ import annotations

from decimal import Decimal

from analytics.analytics_engine import AnalyticsEngine
from exchange.domain.models.enums import OrderSide
from exchange.domain.models.execution import Execution
from exchange.domain.models.order import Order
from matching.matching_engine import MatchingEngine
from matching._matching_engine import MatchingEngineNative
from orderbook.models.order_book import LimitOrderBook
from risk.risk_engine import RiskEngine, RiskLimits


def test_benchmark_matching(benchmark) -> None:
    def run() -> None:
        eng = MatchingEngine("AAPL", fee_rate=Decimal("0"))
        for i in range(500):
            eng.submit(
                Order.create_limit(
                    "AAPL",
                    OrderSide.SELL,
                    Decimal("100"),
                    Decimal(str(100 + i)),
                    f"s{i}",
                    order_id=f"s{i}",
                )
            )
        for i in range(500):
            eng.submit(
                Order.create_market(
                    "AAPL", OrderSide.BUY, Decimal("100"), f"b{i}", order_id=f"b{i}"
                )
            )

    benchmark(run)


def test_benchmark_matching_native(benchmark) -> None:
    """Throughput comparison: native Cython engine vs pure-Python engine."""
    def run() -> None:
        eng = MatchingEngineNative("AAPL", fee_rate=Decimal("0"))
        for i in range(500):
            eng.submit(
                Order.create_limit(
                    "AAPL",
                    OrderSide.SELL,
                    Decimal("100"),
                    Decimal(str(100 + i)),
                    f"s{i}",
                    order_id=f"s{i}",
                )
            )
        for i in range(500):
            eng.submit(
                Order.create_market(
                    "AAPL", OrderSide.BUY, Decimal("100"), f"b{i}", order_id=f"b{i}"
                )
            )

    benchmark(run)


def test_benchmark_native_single_submit(benchmark) -> None:
    """Per-order (single cross) latency for the native engine — p50/p95/p99.

    Seeded with a constant-depth ask book; each iteration crosses exactly one
    top-of-book level and the consumed resting order is replaced so the book
    depth stays stable across the whole benchmark run.
    """
    eng = MatchingEngineNative("AAPL", fee_rate=Decimal("0"))
    for i in range(50):
        eng.submit(
            Order.create_limit(
                "AAPL", OrderSide.SELL, Decimal("100"), Decimal(str(100 + i)), f"s{i}", order_id=f"s{i}"
            )
        )

    repl = 50

    def run() -> None:
        nonlocal repl
        eng.submit(Order.create_market("AAPL", OrderSide.BUY, Decimal("100"), "b0", order_id="b0"))
        eng.submit(
            Order.create_limit(
                "AAPL", OrderSide.SELL, Decimal("100"), Decimal("100"), f"r{repl}", order_id=f"r{repl}"
            )
        )
        repl += 1

    benchmark(run)


def test_benchmark_orderbook(benchmark) -> None:
    def run() -> None:
        lob = LimitOrderBook("AAPL")
        for i in range(1000):
            lob.add_order(
                Order.create_limit(
                    "AAPL",
                    OrderSide.BUY,
                    Decimal("100"),
                    Decimal(str(1000 + i)),
                    f"o{i}",
                )
            )
        for i in range(1000):
            lob.cancel_order(f"o{i}")

    benchmark(run)


def test_benchmark_risk(benchmark) -> None:
    def run() -> None:
        re = RiskEngine()
        re.register_account("acc", Decimal("1_000_000"))
        re.set_limits(RiskLimits(account_id="acc"))
        for i in range(1000):
            re.apply_execution(
                Execution(
                    order_id=f"o{i}",
                    symbol="AAPL",
                    side=OrderSide.BUY,
                    price=Decimal("100"),
                    quantity=Decimal("1"),
                    account_id="acc",
                    trade_id=f"t{i}",
                )
            )

    benchmark(run)


def test_benchmark_analytics(benchmark) -> None:
    eng = AnalyticsEngine()
    series = [Decimal(str(i * 10)) for i in range(1000)]

    def run() -> None:
        eng.full_report(pnl_series=series, trades=[], latencies_us=[100.0, 200.0])

    benchmark(run)
