# Tutorial: Your First Simulation

This tutorial walks through running a market-making simulation and
inspecting the results.

## 1. Configuration

Edit `config/default.yaml` to include a market-maker strategy:

```yaml
strategies:
  - name: mm1
    type: market_maker
    symbol: AAPL
    account_id: acc-1
    enabled: true
    params:
      spread: 0.02
      order_size: 100
```

## 2. Run the Simulation

```python
from config.config_loader import load_config
from simulation.simulation_engine import SimulationEngine

cfg = load_config("config/default.yaml")
sim = SimulationEngine(cfg)
sim.setup()
result = sim.run(ticks=5_000)
print(f"orders submitted: {result.orders_submitted}")
print(f"trades: {result.trades}")
print(f"errors: {len(result.errors)}")
print(result.report)
```

## 3. Inspect the Book

```python
eng = sim.exchange.get_engine("AAPL")
print(eng.book.depth(5))
print("mid:", eng.book.mid_price, "spread:", eng.book.spread)
```

## 4. Check Risk State

```python
print("inventory:", sim.risk.inventory("acc-1", "AAPL"))
print("unrealized pnl:", sim.risk.unrealized_pnl("acc-1"))
print("leverage:", sim.risk.leverage("acc-1"))
```

## 5. Benchmark Throughput

```python
stats = sim.benchmark(orders=200_000)
print(f"{stats['orders_per_sec']:.0f} orders/sec")
```

## 6. Launch the Dashboard

```bash
uv run quantx dashboard
```

Open http://127.0.0.1:8050 to see the live order book, depth chart,
candlesticks, trade tape, PnL, and latency histogram.
