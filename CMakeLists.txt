cmake_minimum_required(VERSION 3.14)
project(QuantSim CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)

if(CMAKE_BUILD_TYPE STREQUAL "Release" OR NOT CMAKE_BUILD_TYPE)
    set(CMAKE_CXX_FLAGS "${CMAKE_CXX_FLAGS} -O3 -march=native -flto")
endif()

set(CMAKE_CXX_FLAGS "${CMAKE_CXX_FLAGS} -Wall -Wextra -Wpedantic  -Wshadow -Wnon-virtual-dtor -Wold-style-cast -Wcast-align -Wunused -Woverloaded-virtual")

include(FetchContent)

FetchContent_Declare(
  googletest
  URL https://github.com/google/googletest/archive/03597a01ee50ed33e9dfd640b249b4be3799d395.zip
)
set(gtest_force_shared_crt ON CACHE BOOL "" FORCE)
FetchContent_MakeAvailable(googletest)

FetchContent_Declare(
  benchmark
  URL https://github.com/google/benchmark/archive/v1.8.3.zip
)
set(BENCHMARK_ENABLE_TESTING OFF CACHE BOOL "" FORCE)
FetchContent_MakeAvailable(benchmark)

include_directories(src)

add_library(QuantSimCore
    src/order_book.cpp
    src/matching_engine.cpp
    src/risk_engine.cpp
    src/market_data.cpp
    src/execution.cpp
    src/backtest.cpp
    src/infrastructure.cpp
)

add_executable(QuantSim src/main.cpp)
target_link_libraries(QuantSim PRIVATE QuantSimCore)

enable_testing()

add_executable(QuantSimTests tests/test_matching.cpp)
target_link_libraries(QuantSimTests PRIVATE QuantSimCore GTest::gtest_main)

add_executable(QuantSimStress tests/stress_test.cpp)
target_link_libraries(QuantSimStress PRIVATE QuantSimCore GTest::gtest_main)

add_test(NAME QuantSimTests COMMAND QuantSimTests)
add_test(NAME QuantSimStress COMMAND QuantSimStress)

add_executable(QuantSimBenchmarks benchmarks/benchmark_matching.cpp)
target_link_libraries(QuantSimBenchmarks PRIVATE QuantSimCore benchmark::benchmark)
