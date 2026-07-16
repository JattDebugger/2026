# Architecture

QuantX follows a Clean Architecture layering: domain models at the
center, surrounded by engine components (order book, matching, risk,
analytics), adapters (API, WebSocket, replay), and the simulation
orchestrator that wires them together.

## Data Flow

```
            ┌─────────────┐
 Strategies │             │
   (agents)  │  Exchange   │  order validation, sessions,
            │ Orchestrator │  circuit breakers, fees
            └──────┬──────┘
                   │ submit_order
            ┌──────▼──────┐
            │  Matching   │  price-time priority, IOC/FOK/stop
            │   Engine    │  partial fills, sweeps
            └──────┬──────┘
                   │ Trade / Execution
        ┌──────────┼───────────────┐
        ▼          ▼               ▼
   Order Book  Risk Engine    Market Data
   (LOB FIFO)  (PnL/limits)   (L1/L2/tape)
                              │
                              ▼
                        Analytics Engine  ──►  Dashboard / API / WS
```

## Key Components

| Layer | Package | Responsibility |
|-------|---------|----------------|
| Domain | `exchange.domain.models` | Immutable Pydantic models |
| Book | `orderbook` | Price levels, FIFO queues |
| Matching | `matching` | Trade generation |
| Exchange | `exchange.core` | Orchestration & controls |
| Market Data | `marketdata` | Quotes, tape, bars |
| Risk | `risk` | Limits, PnL, liquidation |
| Strategies | `strategies` | Signal → orders |
| Impact | `market_impact` | Almgren-Chriss |
| Analytics | `analytics` | Performance metrics |
| Presentation | `dashboard`, `api`, `websocket` | UIs & APIs |
| Replay | `replay` | Historical data |
| Config | `config` | YAML schemas |
| Simulation | `simulation` | End-to-end driver |

## Order Book Design

- `SortedDict` keyed by price gives O(log n) level lookup.
- Bids stored with negated keys for descending iteration.
- Each `PriceLevel` holds a `deque` of orders → O(1) FIFO append/pop.
- Aggregate volume maintained per level for O(1) depth queries.

## Matching Semantics

1. Aggressive orders match against the best opposite level.
2. Within a level, FIFO order is respected.
3. IOC cancels any unfilled remainder; FOK pre-checks available liquidity.
4. Stop/Stop-Limit are normalized to MARKET/LIMIT on trigger.
5. Each match emits one `Trade` and two `Execution` records.
