# QuantX HFT Simulator

QuantX is an institutional-grade High-Frequency Trading (HFT) exchange
simulator written in Python 3.13. It emulates the architecture of a
modern electronic exchange and serves as a reference implementation of
market microstructure, matching engines, and quantitative trading
systems.

## Highlights

- Full limit order book with price-time priority (O(log n) operations)
- Matching engine supporting LIMIT, MARKET, IOC, FOK, STOP, STOP_LIMIT
- Exchange orchestration: sessions, auctions, halts, circuit breakers
- Market data: L1/L2, trade tape, OHLCV, VWAP/TWAP, snapshots
- Risk engine: inventory, PnL, exposure, margin, leverage, limits
- Nine trading strategies with a shared interface
- Latency and market-impact (Almgren-Chriss) modeling
- Analytics suite: Sharpe, Sortino, Calmar, drawdown, implementation shortfall
- Live dashboard, REST + WebSocket APIs, historical replay
- Typer CLI, pytest suite, and benchmark harness

## Getting Started

```bash
uv sync --extra dev
uv run quantx simulate --strategy market_maker --symbol AAPL --ticks 10000
uv run quantx dashboard
uv run pytest
```

See [Architecture](architecture.md) for the system design and
[Tutorial](tutorial.md) for a worked example.
