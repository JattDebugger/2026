# Architecture

The simulator consists of several core components:
1. **Order Book**: High-performance contiguous memory structures for tracking Bids/Asks.
2. **Matching Engine**: Processes orders and manages matching based on Price-Time Priority.
3. **Risk Engine**: Validates incoming orders against risk limits.
4. **Market Data Engine**: Broadcasts market data updates.
5. **Portfolio Manager**: Tracks positions and PnL.
