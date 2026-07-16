"""Benchmark the matching engine and order book.

Usage:
    uv run python scripts/run_benchmark.py --orders 1000000
"""

from __future__ import annotations

import argparse
import time
from decimal import Decimal

from exchange.core.exchange import Exchange, SymbolConfig
from exchange.domain.models.enums import OrderSide
from exchange.domain.models.order import Order


def benchmark(orders: int) -> dict[str, object]:
    ex = Exchange()
    ex.add_symbol(SymbolConfig("AAPL", tick_size=Decimal("0.01")))
    ex.open_market()

    # Seed resting sell liquidity
    for i in range(2000):
        ex.submit_order(
            Order.create_limit(
                "AAPL",
                OrderSide.SELL,
                Decimal("10"),
                Decimal("100.00") + Decimal(str(i)) * Decimal("0.01"),
                f"seed-{i}",
            )
        )

    start = time.perf_counter()
    trades = 0
    for i in range(orders):
        t = ex.submit_order(Order.create_market("AAPL", OrderSide.BUY, Decimal("1"), f"b{i}"))
        trades += len(t)
    elapsed = time.perf_counter() - start

    return {
        "orders": orders,
        "trades": trades,
        "elapsed_sec": elapsed,
        "orders_per_sec": orders / elapsed if elapsed else 0,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="QuantX matching benchmark")
    parser.add_argument("--orders", type=int, default=100_000)
    parser.add_argument("--symbol", default="AAPL")
    args = parser.parse_args()
    stats = benchmark(args.orders)
    print("=" * 50)
    print("QuantX Matching Engine Benchmark")
    print("=" * 50)
    print(f"Orders matched : {stats['orders']:,}")
    print(f"Trades         : {stats['trades']:,}")
    print(f"Elapsed        : {stats['elapsed_sec']:.3f}s")
    print(f"Throughput     : {stats['orders_per_sec']:,.0f} orders/sec")


if __name__ == "__main__":
    main()
