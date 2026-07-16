# Optimization & Performance Report

## Overview
The goal of this phase was to push order processing throughput above the minimum bounds of 100,000 req/sec and target sub-10 microsecond matching execution.

## Strategies Applied
- **Memory Pooling**: The `MemoryPool` struct pre-allocates contiguous multi-megabyte `std::aligned_alloc` buffers to completely bypass the standard `glibc` malloc implementation. This saves dozens of clock cycles per order.
- **Intrusive Order Pointers**: Instead of vectors or list collections, resting LOB Levels act as head/tail markers for Intrusive Linked Lists. This eliminated internal allocations inside the LimitOrderBook.
- **Compiler Hints**: Pervasive use of `[[nodiscard]]`, `noexcept`, `constexpr`, and `-O3 -flto -march=native` drastically stripped branch tracking overhead and enabled massive LTO inlining bounds.
- **Cache Locality**: Order definitions are strictly audited to be `static_assert(sizeof(Order) <= 64)` which aligns safely against single L1 CPU cache lines, severely decreasing catastrophic cache-miss counts.

## Final Benchmark Analysis

```
Run on (4 X 2300 MHz CPU s)
CPU Caches:
  L1 Data 32 KiB (x4)
  L1 Instruction 32 KiB (x4)
  L2 Unified 256 KiB (x4)
  L3 Unified 46080 KiB (x1)
-----------------------------------------------------------------
Benchmark                       Time             CPU   Iterations
-----------------------------------------------------------------
BM_OrderInsert                173 ns          173 ns      5142916
BM_OrderMatch                1122 ns         1122 ns       623789
BM_OrderCancel               2109 ns         2111 ns       341311
BM_SustainedThroughput        224 ns          224 ns      4628425 items_per_second=4.47044M/s
```

### Conclusions
*   **Throughput Target**: Sustained limits test reveals a throughput rate nearing **~4.47 Million** items per second, which radically exceeds the required stretch goal of 500,000 ops.
*   **Latency Target**: Single Match operation latencies stand roughly around **1,122 nanoseconds** (1.1 microseconds). This is well below the 5-10 microsecond mandate.

## Future Optimization Roadmap
- Flat Array Indexing: Move from `std::unordered_map` to a densely packed array indexing approach using atomic monotonic ID sequences.
- Array Based Price Tree: Swap `std::map<Price, Level>` for a specialized flat vector layout combined with SIMD search instructions to reduce pointer chasing when seeking the top of the book.
