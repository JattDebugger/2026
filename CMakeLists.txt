cmake_minimum_required(VERSION 3.20)
project(QuantitativeTradingSimulator VERSION 1.0.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

# Enable aggressive warnings
set(CMAKE_CXX_FLAGS "${CMAKE_CXX_FLAGS} -O3 -flto -march=native -Wall -Wextra -Wpedantic -Wno-conversion -Wshadow -Wnon-virtual-dtor -Wold-style-cast -Wcast-align -Wunused -Woverloaded-virtual -pedantic -Wformat=2")

# Setup include directory
include_directories(${CMAKE_CURRENT_SOURCE_DIR}/include)

# Google Test
include(FetchContent)
FetchContent_Declare(
  googletest
  URL https://github.com/google/googletest/archive/03597a01ee50ed33e9dfd640b249b4be3799d395.zip
)
# Prevent overriding parent project's compiler/linker settings
set(gtest_force_shared_crt ON CACHE BOOL "" FORCE)
FetchContent_MakeAvailable(googletest)

# Google Benchmark
FetchContent_Declare(
  googlebenchmark
  URL https://github.com/google/benchmark/archive/refs/tags/v1.8.3.zip
)
set(BENCHMARK_ENABLE_TESTING OFF CACHE BOOL "" FORCE)
FetchContent_MakeAvailable(googlebenchmark)

# Source files
set(SOURCES
    src/order_book.cpp
    src/matching_engine.cpp
    src/risk_engine.cpp
    src/market_data_engine.cpp
    src/portfolio_manager.cpp
    src/backtesting_engine.cpp
)

# Core Library
add_library(quant_sim_core ${SOURCES})
target_include_directories(quant_sim_core PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/include)

# Tests
enable_testing()

add_executable(test_order_book tests/test_order_book.cpp)
target_link_libraries(test_order_book PRIVATE quant_sim_core gtest_main)
include(GoogleTest)
gtest_discover_tests(test_order_book)
add_executable(test_matching_engine tests/test_matching_engine.cpp)
target_link_libraries(test_matching_engine PRIVATE quant_sim_core gtest_main)
gtest_discover_tests(test_matching_engine)
add_executable(test_stress tests/test_stress.cpp)
target_link_libraries(test_stress PRIVATE quant_sim_core gtest_main)
gtest_discover_tests(test_stress)

add_executable(matching_benchmark benchmarks/matching_benchmark.cpp)
target_link_libraries(matching_benchmark PRIVATE quant_sim_core benchmark::benchmark_main)
add_executable(test_backtesting_engine tests/test_backtesting_engine.cpp)
target_link_libraries(test_backtesting_engine PRIVATE quant_sim_core gtest_main)
gtest_discover_tests(test_backtesting_engine)
