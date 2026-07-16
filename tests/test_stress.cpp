#include <gtest/gtest.h>
#include "matching_engine.hpp"
#include <random>
#include <chrono>

using namespace quant;

class StressTest : public ::testing::Test {
protected:
    MatchingEngine engine;
};

TEST_F(StressTest, MillionOrdersThroughput) {
    std::mt19937_64 rng(42);
    std::uniform_int_distribution<uint64_t> price_dist(90, 110);
    std::uniform_int_distribution<uint64_t> qty_dist(1, 100);
    std::uniform_int_distribution<int> side_dist(0, 1);

    constexpr size_t NUM_ORDERS = 1'000'000;

    auto start = std::chrono::high_resolution_clock::now();

    for (size_t i = 0; i < NUM_ORDERS; ++i) {
        Side side = side_dist(rng) == 0 ? Side::Buy : Side::Sell;
        Price price{static_cast<int64_t>(price_dist(rng))};
        Quantity qty{qty_dist(rng)};

        Order order(OrderId(i), SymbolId(1), price, qty, side, OrderType::Limit);
        engine.process_order(order);
    }

    auto end = std::chrono::high_resolution_clock::now();
    auto duration = std::chrono::duration_cast<std::chrono::milliseconds>(end - start).count();

    std::cout << "Processed " << NUM_ORDERS << " limit orders in " << duration << " ms.\n";
    std::cout << "Throughput: " << (static_cast<double>(NUM_ORDERS) / duration) * 1000.0 << " ops/sec.\n";

    EXPECT_GT(engine.get_fills().size(), 0);
}
