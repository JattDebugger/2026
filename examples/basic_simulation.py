"""Example: run a basic market-making simulation end to end.

Run with:
    uv run python examples/basic_simulation.py
"""

from __future__ import annotations

from config.config_loader import default_config
from simulation.simulation_engine import SimulationEngine


def main() -> None:
    cfg = default_config()
    sim = SimulationEngine(cfg)
    sim.setup()

    result = sim.run(ticks=2_000)
    print("=" * 50)
    print("QuantX Simulation — Basic Example")
    print("=" * 50)
    print(f"Orders submitted : {result.orders_submitted}")
    print(f"Trades generated : {result.trades}")
    print(f"Risk errors      : {len(result.errors)}")
    if result.report:
        print(f"Total PnL        : {result.report.total_pnl}")
        print(f"Win rate         : {result.report.win_rate:.2%}")
        print(f"Sharpe           : {result.report.sharpe:.3f}")

    eng = sim.exchange.get_engine("AAPL")
    if eng:
        print(f"Mid price        : {eng.book.mid_price}")
        print(f"Spread           : {eng.book.spread}")
        print(f"Book depth (top) : {eng.book.depth(3)}")

    bench = sim.benchmark(orders=50_000)
    print(f"Benchmark        : {bench['orders_per_sec']:.0f} orders/sec")


if __name__ == "__main__":
    main()
