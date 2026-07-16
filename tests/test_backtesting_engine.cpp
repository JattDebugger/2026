#include <gtest/gtest.h>
#include "backtesting_engine.hpp"

using namespace quant;

class BacktestingEngineTest : public ::testing::Test {
protected:
    BacktestingEngine engine;
};

TEST_F(BacktestingEngineTest, SendOrderCreatesBookSafely) {
    Order b1(OrderId(1), SymbolId(1), Price(100), Quantity(10), Side::Buy, OrderType::Limit);
    engine.send_order(b1);

    // Check portfolio positions via the backtesting engine's internal manager
    EXPECT_EQ(engine.get_portfolio().get_position(SymbolId(1)).quantity, 0);
}
