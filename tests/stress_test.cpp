#include <gtest/gtest.h>
#include "MatchingEngine.hpp"
#include <random>
#include <vector>

using namespace trading;

class StressTest : public ::testing::Test {
protected:
    MatchingEngine engine;
    std::mt19937_64 rng{42}; // deterministic seed
};

TEST_F(StressTest, DeterministicMassiveLoad) {
    constexpr int NUM_ORDERS = 10'000'000;

    std::uniform_int_distribution<int> side_dist(0, 1);
    std::uniform_int_distribution<int> type_dist(0, 4);
    std::uniform_int_distribution<Price> price_dist(90, 110);
    std::uniform_int_distribution<Quantity> qty_dist(1, 100);

    uint64_t total_trades_generated = 0;

    std::vector<Trade> trades;
    trades.reserve(100); // reuse vector for low allocation overhead

    for (int i = 1; i <= NUM_ORDERS; ++i) {
        OrderId id = i;
        Side side = static_cast<Side>(side_dist(rng));
        OrderType type = static_cast<OrderType>(type_dist(rng));
        Price price = price_dist(rng);
        Quantity qty = qty_dist(rng);
        Timestamp ts = i; // simple monotonic timestamp

        trades.clear();
        engine.process_order(id, side, type, qty, price, ts, trades);

        total_trades_generated += trades.size();

        // Periodically test cancels
        if (i % 10 == 0) {
            std::uniform_int_distribution<OrderId> cancel_dist(1, i);
            engine.cancel_order(cancel_dist(rng));
        }
    }

    // Assert something to ensure it ran properly
    EXPECT_GT(total_trades_generated, 0);
}

TEST_F(StressTest, PriceTimePriorityValidation) {
    std::vector<Trade> trades;

    // Add two bids at the same price
    engine.process_order(1, Side::Buy, OrderType::Limit, 10, 100, 1, trades);
    engine.process_order(2, Side::Buy, OrderType::Limit, 10, 100, 2, trades);

    // Add a bid at a better price
    engine.process_order(3, Side::Buy, OrderType::Limit, 10, 101, 3, trades);

    EXPECT_TRUE(trades.empty());

    // Sell 15 to sweep the book
    engine.process_order(4, Side::Sell, OrderType::Market, 15, 0, 4, trades);

    ASSERT_EQ(trades.size(), 2);

    // First trade should be against order 3 (better price)
    EXPECT_EQ(trades[0].maker_order_id, 3);
    EXPECT_EQ(trades[0].price, 101);
    EXPECT_EQ(trades[0].quantity, 10);

    // Second trade should be against order 1 (time priority)
    EXPECT_EQ(trades[1].maker_order_id, 1);
    EXPECT_EQ(trades[1].price, 100);
    EXPECT_EQ(trades[1].quantity, 5);
}

TEST_F(StressTest, PartialFillsAndRemainingQuantities) {
    std::vector<Trade> trades;

    // Buy 100
    Order* maker = engine.process_order(1, Side::Buy, OrderType::Limit, 100, 100, 1, trades);

    // Sell 40
    Order* taker1 = engine.process_order(2, Side::Sell, OrderType::Limit, 40, 100, 2, trades);

    ASSERT_EQ(trades.size(), 1);
    EXPECT_EQ(trades[0].quantity, 40);

    EXPECT_EQ(maker->open_quantity, 60);
    EXPECT_EQ(maker->filled_quantity, 40);
    EXPECT_EQ(maker->status, OrderStatus::PartiallyFilled);

    EXPECT_EQ(taker1->open_quantity, 0);
    EXPECT_EQ(taker1->filled_quantity, 40);
    EXPECT_EQ(taker1->status, OrderStatus::Filled);

    trades.clear();

    // Sell 70 (should only fill 60)
    Order* taker2 = engine.process_order(3, Side::Sell, OrderType::Limit, 70, 100, 3, trades);

    ASSERT_EQ(trades.size(), 1);
    EXPECT_EQ(trades[0].quantity, 60);

    EXPECT_EQ(maker->open_quantity, 0);
    EXPECT_EQ(maker->filled_quantity, 100);
    EXPECT_EQ(maker->status, OrderStatus::Filled);

    EXPECT_EQ(taker2->open_quantity, 10);
    EXPECT_EQ(taker2->filled_quantity, 60);
    EXPECT_EQ(taker2->status, OrderStatus::PartiallyFilled);
}

TEST_F(StressTest, IOCAndFOKHandling) {
    std::vector<Trade> trades;

    // Maker Buy 50
    engine.process_order(1, Side::Buy, OrderType::Limit, 50, 100, 1, trades);

    // Taker Sell 100 FOK (should be canceled, not enough liquidity)
    Order* fok = engine.process_order(2, Side::Sell, OrderType::FOK, 100, 100, 2, trades);
    EXPECT_TRUE(trades.empty());
    EXPECT_EQ(fok->status, OrderStatus::Canceled);

    // Taker Sell 60 IOC (should fill 50, and cancel 10)
    Order* ioc = engine.process_order(3, Side::Sell, OrderType::IOC, 60, 100, 3, trades);
    ASSERT_EQ(trades.size(), 1);
    EXPECT_EQ(trades[0].quantity, 50);
    EXPECT_EQ(ioc->status, OrderStatus::Canceled);
    EXPECT_EQ(ioc->filled_quantity, 50);
    EXPECT_EQ(ioc->open_quantity, 10);
}
