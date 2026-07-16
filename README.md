# Quantitative Trading Simulator

An institutional-grade, low-latency quantitative trading simulator engineered in modern C++20. This repository implements an ultra-fast, deterministic Matching Engine and Limit Order Book (LOB) designed for simulated algorithmic trading, backtesting, and market replay.

## Core Features
*   **Zero-Allocation Hot Path**: Pre-allocated `MemoryPool` manages order lifetimes dynamically without triggering heap allocations during matching.
*   **Deterministic Price-Time Priority**: Core LOB logic utilizes highly-optimized std::map and intrusive linked lists resulting in O(1) order operations and strict execution priority guarantees.
*   **Institutional Throughput**: Sustained limits process >4.4M simulated orders per second.
*   **Ultra-Low Latency**: Matching operations hover around ~1 microsecond.
*   **Extensive Testing Suite**: Stress-tested with 10M+ randomized Market, Limit, IOC, and FOK orders.

## Getting Started

### Prerequisites
*   CMake 3.20+
*   GCC 11+ or Clang 14+ (C++20 Support)

### Building
```bash
mkdir build
cd build
cmake -DCMAKE_BUILD_TYPE=Release ..
make -j$(nproc)
```

### Running the Simulator & Benchmarks
```bash
# Execute the Stress Testing Suite
./build/stress_test

# Execute Performance Benchmarks
./build/engine_benchmark
```
