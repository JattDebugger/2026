# Architecture Documentation

## Core Components

### `MatchingEngine` (`include/MatchingEngine.hpp`)
The primary facade of the application. It receives raw order requests (Market, Limit, IOC, FOK) and handles their lifecycle.
- Internally wraps the `LimitOrderBook` and pre-trade `RiskEngine`.
- Uses an `unordered_map` for fast O(1) order ID to pointer translation (useful for instantaneous cancellation).
- Integrates the `MemoryPool` to fetch fresh objects gracefully.

### `LimitOrderBook` (`include/LimitOrderBook.hpp`)
Maintains the centralized state of all open resting orders.
- Bids and Asks are tracked via `std::map<Price, Level>`. While a flat hash map or flat vector might offer slightly improved cache coherency, standard maps guarantee sorting invariants easily while keeping memory lookups predictable.
- Uses `Level` groupings which store pointers to an intrusive doubly-linked list (`Order::prev`, `Order::next`). This ensures `O(1)` order insertion and removal while preserving deterministic Price-Time priority.
- Performs FOK lookaheads to evaluate liquidity safely before triggering mutation paths.

### `MemoryPool` (`include/MemoryPool.hpp`)
To dodge unpredictable OS-level heap locking latency in the critical hot loop, `MemoryPool` allocates huge continuous arenas upfront.
- Frees loop back into a contiguous linked "free list" making sequential allocations essentially `O(1)` pointer math.

### `RiskEngine` & `MarketDataEngine`
Simulates surrounding sub-systems commonly found in institutional gateways.
- `RiskEngine` enforces inline pre-trade position checks and exposure caps.
- `MarketDataEngine` counts and formats trades to be broadcast to theoretical downstream components.
