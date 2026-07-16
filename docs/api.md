# API Reference

## REST API (`api.rest_api`)

| Method | Path | Description |
|--------|------|-------------|
| POST | `/orders` | Submit an order |
| DELETE | `/cancel` | Cancel by `order_id` |
| GET | `/book/{symbol}` | Order book snapshot (top N levels) |
| GET | `/trades/{symbol}` | Recent trade tape |
| GET | `/pnl/{account_id}` | Realized + unrealized PnL |
| GET | `/positions/{account_id}` | Position snapshot |
| GET | `/analytics` | Aggregate performance metrics |

### Example

```bash
curl -X POST http://localhost:8000/orders \
  -H 'content-type: application/json' \
  -d '{"symbol":"AAPL","side":"BUY","order_type":"LIMIT",
       "quantity":"100","price":"99.50","account_id":"acc-1"}'
```

## WebSocket API (`websocket.ws_api`)

Channels: `quotes`, `trades`, `book`, `pnl`, `latency`, `all`.

```python
from websocket.ws_api import WebSocketServer, StreamChannel

server = WebSocketServer()
server.push_trade({"symbol": "AAPL", "price": "100.00", "qty": "10"})
```

## Core Classes

- `exchange.core.Exchange` — multi-symbol orchestrator
- `matching.MatchingEngine` — per-symbol matching
- `orderbook.LimitOrderBook` — book state
- `risk.RiskEngine` — limits & PnL
- `analytics.AnalyticsEngine` — metrics
- `strategies.BaseStrategy` — strategy base class
- `simulation.SimulationEngine` — end-to-end driver
