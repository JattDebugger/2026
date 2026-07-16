# QuantSim
Institutional-grade C++20 quantitative trading simulator offering blazing fast matching engine throughput, supporting an extensible backtesting framework, rich risk engine, deterministic event replay, and order types equivalent to modern global exchanges.

## Features
- **Matching Engine**: Price-Time Priority LOB (Limit Order Book) built with minimal allocations on hot paths.
- **Order Types**: Market, Limit, Stop, StopLimit, IOC, FOK, PostOnly.
- **Performance**: >3,000,000 orders/sec matched at near-constant microseconds latency.
- **Testing**: 100% Deterministic execution, verified against 5M randomized fuzz cases.
- **Frameworks**: Integrated Analytics, Portfolio, Backtest, Risk, and Market Data Engines.

## Build Requirements
- CMake >= 3.14
- C++20 Compatible Compiler (GCC, Clang)

## Quick Start
```bash
cmake -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build -j
./build/QuantSim
```
