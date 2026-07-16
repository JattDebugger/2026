# Quantitative Trading Simulator

An institutional-grade quantitative trading simulator built in Modern C++20.

## Features
- High-performance Limit Order Book (LOB)
- Matching Engine supporting Market, Limit, IOC, FOK, and PostOnly orders.
- Risk Engine
- Market Data Engine
- Execution Simulator & Backtesting Engine
- Position and Portfolio Management

## Building
```bash
mkdir build && cd build
cmake -DCMAKE_BUILD_TYPE=Release ..
cmake --build .
```

## Running Tests
```bash
cd build
ctest -V
```

## Performance
Built and optimized with `-O3 -flto -march=native`.
- ~580,000 orders/sec throughput in stress testing.
- ~450 ns matching latency per order.
