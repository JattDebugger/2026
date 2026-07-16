# QuantX HFT Simulator

> Institutional-grade High-Frequency Trading (HFT) Exchange Simulator written in Python 3.13.

QuantX emulates the architecture of a modern electronic exchange (NASDAQ, CME, Binance, Coinbase) and demonstrates expertise in market microstructure, systems design, algorithms, quantitative finance, and software engineering.

## Features

- **Limit Order Book** — O(log n) price-time priority book with FIFO queues per price level.
- **Matching Engine** — Market / Limit / IOC / FOK / Stop / Stop-Limit orders, partial fills, sweeps, crossed-book handling.
- **Exchange** — Trading sessions, auctions, halts, circuit breakers, tick-size & fee enforcement, order validation.
- **Market Data** — L1/L2 quotes, trade tape, OHLCV, VWAP/TWAP, order book snapshots, streaming & replay feeds.
- **Risk Engine** — Inventory, PnL, exposure, margin, leverage, position & daily-loss limits, liquidation rules.
- **Strategies** — Random, Momentum, Mean Reversion, VWAP, TWAP, Market Maker, Inventory MM, Arbitrage, Adaptive Spread MM.
- **Latency Simulation** — Network / exchange / matching delay, jitter, packet loss, configurable profiles.
- **Market Impact** — Slippage, temporary & permanent impact, Almgren-Chriss optimal execution.
- **Analytics** — Sharpe, Sortino, Calmar, drawdown, profit factor, win rate, expectancy, implementation shortfall, latency/inventory/exposure/turnover metrics.
- **Dashboard** — Dark-themed live order book, depth chart, candlesticks, trade tape, PnL, inventory, latency histogram.
- **Replay** — NASDAQ / LOBSTER / Binance / Coinbase tick-by-tick replay.
- **APIs** — FastAPI REST + WebSocket streaming.
- **CLI** — `run`, `simulate`, `benchmark`, `dashboard`, `replay`, `backtest`, `report` (Typer).

## Architecture

```
Trading Bots → Exchange API → Matching Engine → Limit Order Book
                                      ↓
                              Trade Execution → Market Data Feed
                                      ↓
                                  Risk Engine → Analytics Engine → Dashboard
```

## Quick Start

```bash
# Install with uv
uv sync --extra dev

# Run a strategy simulation
uv run quantx simulate --strategy market_maker --symbol AAPL --ticks 10000

# Launch the dashboard
uv run quantx dashboard

# Benchmark the matching engine
uv run quantx benchmark --orders 100000

# Run tests
uv run pytest
```

## Repository Layout

```
exchange/      Domain models + exchange orchestrator
orderbook/     Limit order book + price levels
matching/      Matching engine
execution/     Execution handling
marketdata/    Market data generation
risk/          Risk engine
analytics/     Performance analytics
dashboard/     Dash dashboard
replay/        Historical replay
api/           REST API
websocket/     WebSocket API
strategies/    Trading strategies
config/        YAML configuration
tests/         Unit + integration tests
benchmarks/    Performance benchmarks
docs/          Documentation (MkDocs)
scripts/       Utility scripts
examples/      Example usage
assets/        Static assets
```

## Development

```bash
uv run ruff check .
uv run black .
uv run mypy .
uv run pytest --cov
```

## License

MIT
