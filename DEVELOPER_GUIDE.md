# Developer Guide

## Design Principles
1.  **No `new` or `malloc` on the hot path**. Ever. If you introduce a new feature that tracks state, utilize the existing `MemoryPool` pattern.
2.  **Pass by Pointer/Reference**. Avoid copying the `Order` struct.
3.  **Strictly NO Exceptions**. We don't use exceptions for control flow. Check returns and boolean statuses directly.
4.  **Hardware Friendliness**. Strive to keep data structures aligned to 64-byte cache lines.

## Directory Structure
- `src/` - Implementation files (`.cpp`)
- `include/` - Header files (`.hpp`)
- `tests/` - Google Test files. Keep tests deterministic.
- `benchmarks/` - Google Benchmark profiles.

## Writing Tests
Always ensure any new logic validates deterministic guarantees.
When working on new matching behaviors (e.g. Stop orders), create explicitly ordered scenarios in `stress_test.cpp` to validate exact partial fills.

## Code Quality
Ensure the project compiles with strict flags (`-Wall -Wextra -Werror`) on modern compilers. Use the Debug CMake configuration (`-DCMAKE_BUILD_TYPE=Debug`) which attaches AddressSanitizer and UndefinedBehaviorSanitizer to track down subtle C++ faults.
