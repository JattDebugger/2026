"""Stress test: matching engine under millions of orders.

Verifies correctness (every aggressive order is matched against the
book without crashing or corrupting state) and reports throughput.
"""

from __future__ import annotations

import time
from decimal import Decimal

from exchange.domain.models.enums import OrderSide
from exchange.domain.models.order import Order
from matching.matching_engine import MatchingEngine

N_ORDERS = 1_000_000  # one million aggressive order submissions


def test_million_orders_stress() -> None:
    eng = MatchingEngine("AAPL", fee_rate=Decimal("0"))

    # Seed liquidity: 1000 price levels, each with 1000 units = 1,000,000
    # resting units. Few resting orders, millions of aggressive ones.
    for i in range(1000):
        eng.submit(
            Order.create_limit(
                "AAPL",
                OrderSide.SELL,
                Decimal("1000"),
                Decimal(str(100 + i)),
                f"seed-{i}",
            )
        )

    start = time.perf_counter()
    total_filled = 0
    for i in range(N_ORDERS):
        trades = eng.submit(Order.create_market("AAPL", OrderSide.BUY, Decimal("1"), f"aggr-{i}"))
        total_filled += sum((t.quantity for t in trades), Decimal("0"))
    elapsed = time.perf_counter() - start

    # Every unit was consumed; the book is fully drained.
    assert total_filled == Decimal(str(N_ORDERS))
    assert eng.book.best_ask is None
    assert eng.book.best_bid is None

    throughput = N_ORDERS / elapsed
    # Surface the result for the benchmark report.
    print(f"\n[stress] {N_ORDERS:,} orders in {elapsed:.3f}s " f"-> {throughput:,.0f} orders/sec")


def test_million_orders_deterministic_fill() -> None:
    """FIFO + price-time invariant holds at scale."""
    eng = MatchingEngine("AAPL")
    # 1000 sellers at the same price, then 1,000,000 buys of qty 1.
    n_rest = 1000
    for i in range(n_rest):
        eng.submit(
            Order.create_limit("AAPL", OrderSide.SELL, Decimal("1"), Decimal("100"), f"seed-{i}")
        )
    first_trades: list = []
    for i in range(N_ORDERS):
        trades = eng.submit(Order.create_market("AAPL", OrderSide.BUY, Decimal("1"), f"aggr-{i}"))
        if i < 3:
            first_trades.extend(t.sell_account_id for t in trades)
    # The earliest resting seller is filled first.
    assert first_trades[0] == "seed-0"
    assert first_trades[1] == "seed-1"
    assert first_trades[2] == "seed-2"
    assert eng.book.best_ask is None
