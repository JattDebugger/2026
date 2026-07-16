#include <gtest/gtest.h>
#include "matching_engine.hpp"

using namespace quant;

class MatchingEngineTest : public ::testing::Test {
protected:
    MatchingEngine engine;

    void SetUp() override {
        engine.clear_fills();
    }
};

TEST_F(MatchingEngineTest, LimitOrderMatching) {
    Order b1(OrderId(1), SymbolId(1), Price(100), Quantity(10), Side::Buy, OrderType::Limit);
    Order s1(OrderId(2), SymbolId(1), Price(99), Quantity(5), Side::Sell, OrderType::Limit);

    engine.process_order(b1);
    EXPECT_EQ(engine.get_fills().size(), 0);

    engine.process_order(s1);

    // Check fills
    ASSERT_EQ(engine.get_fills().size(), 2);
    EXPECT_EQ(engine.get_fills()[0].price.value, 100);
    EXPECT_EQ(engine.get_fills()[0].quantity.value, 5);

    const auto* book = engine.get_order_book(SymbolId(1));
    EXPECT_EQ(book->get_best_bid()->value, 100);
    EXPECT_FALSE(book->get_best_ask().has_value());
}

TEST_F(MatchingEngineTest, MarketOrderMatching) {
    Order s1(OrderId(1), SymbolId(1), Price(100), Quantity(10), Side::Sell, OrderType::Limit);
    engine.process_order(s1);

    Order b1(OrderId(2), SymbolId(1), Price(0), Quantity(10), Side::Buy, OrderType::Market);
    engine.process_order(b1);

    ASSERT_EQ(engine.get_fills().size(), 2);
    EXPECT_EQ(engine.get_fills()[0].price.value, 100);
    EXPECT_EQ(engine.get_fills()[0].quantity.value, 10);

    const auto* book = engine.get_order_book(SymbolId(1));
    EXPECT_FALSE(book->get_best_ask().has_value());
}

TEST_F(MatchingEngineTest, IOCOrder) {
    Order s1(OrderId(1), SymbolId(1), Price(100), Quantity(5), Side::Sell, OrderType::Limit);
    engine.process_order(s1);

    Order b1(OrderId(2), SymbolId(1), Price(100), Quantity(10), Side::Buy, OrderType::IOC);
    engine.process_order(b1);

    ASSERT_EQ(engine.get_fills().size(), 2);
    EXPECT_EQ(engine.get_fills()[0].quantity.value, 5);

    const auto* book = engine.get_order_book(SymbolId(1));
    EXPECT_FALSE(book->get_best_bid().has_value()); // Remaining 5 should not be added
}

TEST_F(MatchingEngineTest, FOKOrder) {
    Order s1(OrderId(1), SymbolId(1), Price(100), Quantity(5), Side::Sell, OrderType::Limit);
    engine.process_order(s1);

    // This FOK should not execute because there's only 5 available
    Order b1(OrderId(2), SymbolId(1), Price(100), Quantity(10), Side::Buy, OrderType::FOK);
    engine.process_order(b1);

    EXPECT_EQ(engine.get_fills().size(), 0);

    // This FOK should execute completely
    Order b2(OrderId(3), SymbolId(1), Price(100), Quantity(5), Side::Buy, OrderType::FOK);
    engine.process_order(b2);

    EXPECT_EQ(engine.get_fills().size(), 2);
}
