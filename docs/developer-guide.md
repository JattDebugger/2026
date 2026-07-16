# Developer Guide

## Environment

QuantX targets Python 3.13 and uses `uv` for dependency management.

```bash
uv sync --extra dev        # install runtime + dev deps
uv run pytest              # run the test suite
uv run ruff check .        # lint
uv run black .             # format
uv run mypy .              # type-check (strict)
```

## Project Layout

```
exchange/      domain models + exchange orchestration
orderbook/     limit order book + price levels
matching/      matching engine
execution/     execution handler (fills → accounts)
marketdata/    market data generation
risk/          risk engine
analytics/     performance analytics
dashboard/     Dash dashboard
replay/        historical replay
api/           REST API
websocket/     WebSocket API
strategies/    trading strategies
config/        YAML configuration
simulation/    end-to-end driver
cli/           Typer CLI
tests/         unit + integration tests
benchmarks/    performance benchmarks
docs/          MkDocs documentation
```

## Writing a Strategy

Subclass `strategies.BaseStrategy` and implement `on_tick(ctx)`:

```python
from decimal import Decimal
from strategies.base_strategy import BaseStrategy

class MyStrategy(BaseStrategy):
    def on_tick(self, ctx):
        if ctx.mid_price is None:
            return []
        return [self._buy_limit(ctx.mid_price - Decimal("0.01"), Decimal("100"))]
```

Register it in `config/default.yaml` under `strategies` and add a
mapping in `simulation/_build_strategy`.

## Running a Simulation

```python
from config.config_loader import load_config
from simulation.simulation_engine import SimulationEngine

cfg = load_config("config/default.yaml")
sim = SimulationEngine(cfg)
sim.setup()
result = sim.run(ticks=10_000)
print(result.report)
```

## Benchmarking

```bash
uv run quantx benchmark --orders 1000000
```
