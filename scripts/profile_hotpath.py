"""Profile the matching-engine hot path to find bottlenecks.

Run: .venv/Scripts/python.exe scripts/profile_hotpath.py
"""

from __future__ import annotations

import cProfile
import pstats
from decimal import Decimal

from exchange.domain.models.enums import OrderSide
from exchange.domain.models.order import Order
from matching.matching_engine import MatchingEngine


def seed(eng: MatchingEngine, n: int) -> None:
    for i in range(n):
        eng.submit(
            Order.create_limit(
                "AAPL", OrderSide.SELL, Decimal("100"), Decimal(str(100 + i)), f"s{i}"
            )
        )


def workload() -> None:
    for _ in range(200):  # amplify hot path for stable profiling
        eng = MatchingEngine("AAPL", fee_rate=Decimal("0"))
        seed(eng, 500)
        for i in range(500):
            eng.submit(Order.create_market("AAPL", OrderSide.BUY, Decimal("100"), f"b{i}"))


prof = cProfile.Profile()
prof.enable()
workload()
prof.disable()

stats = pstats.Stats(prof).sort_stats("cumulative")
stats.print_stats(25)
