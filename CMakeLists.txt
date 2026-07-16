cmake_minimum_required(VERSION 3.20)
project(TradingSimulator VERSION 1.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

# Optimization flags
set(CMAKE_CXX_FLAGS_RELEASE "-O3 -march=native -flto -DNDEBUG")
set(CMAKE_CXX_FLAGS_DEBUG "-g -O0 -fsanitize=address,undefined")

# Strict warnings
add_compile_options(
    -Wall
    -Wextra
    -Werror

    -Wshadow
    -Wnon-virtual-dtor
    -Wold-style-cast
    -Wcast-align
    -Wunused




    -Wnull-dereference
    -Wdouble-promotion
    -Wformat=2
    -Wimplicit-fallthrough
)

include_directories(include)

# Google Test dependency
include(FetchContent)
FetchContent_Declare(
  googletest
  URL https://github.com/google/googletest/archive/03597a01ee50ed33e9dfd640b249b4be3799d395.zip
)
FetchContent_MakeAvailable(googletest)

# Google Benchmark dependency
FetchContent_Declare(
  googlebenchmark
  URL https://github.com/google/benchmark/archive/refs/tags/v1.8.3.zip
)
FetchContent_MakeAvailable(googlebenchmark)

# Core Library
add_library(TradingEngine
    src/LimitOrderBook.cpp
    src/MatchingEngine.cpp
    src/RiskEngine.cpp
    src/MarketDataEngine.cpp
)
target_include_directories(TradingEngine PUBLIC include)
target_compile_options(TradingEngine PRIVATE $<$<CONFIG:Release>:-O3 -march=native -flto>)

# Stress Test
add_executable(stress_test tests/stress_test.cpp)
target_link_libraries(stress_test PRIVATE TradingEngine GTest::gtest_main)

# Benchmark
add_executable(engine_benchmark benchmarks/engine_benchmark.cpp)
target_link_libraries(engine_benchmark PRIVATE TradingEngine benchmark::benchmark benchmark::benchmark_main)
