#include <gtest/gtest.h>
#include "matching_engine.h"

using namespace QuantSim;

class MatchingEngineTest : public ::testing::Test {
protected:
    void SetUp() override {
        me = std::make_unique<MatchingEngine>();
    }
    std::unique_ptr<MatchingEngine> me;
};

TEST_F(MatchingEngineTest, BasicLimitOrderCross) {
    Order buy{1, 1, 100, 0, 10, 10, Side::Buy, OrderType::Limit, TimeInForce::Day, OrderStatus::New, currentTimestamp()};
    auto trades1 = me->processOrder(buy);
    EXPECT_TRUE(trades1.empty());

    OrderBook* book = me->getOrderBook(1);
    EXPECT_EQ(book->getBestBid(), 100);

    Order sell{2, 1, 100, 0, 5, 5, Side::Sell, OrderType::Limit, TimeInForce::Day, OrderStatus::New, currentTimestamp()};
    auto trades2 = me->processOrder(sell);

    EXPECT_EQ(trades2.size(), 1);
    EXPECT_EQ(trades2[0].quantity, 5);
    EXPECT_EQ(trades2[0].price, 100);
    EXPECT_EQ(sell.status, OrderStatus::Filled);
    EXPECT_EQ(me->getOrderBook(1)->getBestBid(), 100);
}

TEST_F(MatchingEngineTest, MarketOrder) {
    Order buy1{1, 1, 100, 0, 10, 10, Side::Buy, OrderType::Limit, TimeInForce::Day, OrderStatus::New, currentTimestamp()};
    Order buy2{2, 1, 99, 0, 10, 10, Side::Buy, OrderType::Limit, TimeInForce::Day, OrderStatus::New, currentTimestamp()};
    me->processOrder(buy1);
    me->processOrder(buy2);

    Order marketSell{3, 1, 0, 0, 15, 15, Side::Sell, OrderType::Market, TimeInForce::Day, OrderStatus::New, currentTimestamp()};
    auto trades = me->processOrder(marketSell);

    EXPECT_EQ(trades.size(), 2);
    EXPECT_EQ(trades[0].quantity, 10);
    EXPECT_EQ(trades[0].price, 100);
    EXPECT_EQ(trades[1].quantity, 5);
    EXPECT_EQ(trades[1].price, 99);
    EXPECT_EQ(marketSell.status, OrderStatus::Filled);
}

TEST_F(MatchingEngineTest, IOCOrder) {
    Order buy{1, 1, 100, 0, 10, 10, Side::Buy, OrderType::Limit, TimeInForce::Day, OrderStatus::New, currentTimestamp()};
    me->processOrder(buy);

    Order iocSell{2, 1, 100, 0, 15, 15, Side::Sell, OrderType::IOC, TimeInForce::IOC, OrderStatus::New, currentTimestamp()};
    auto trades = me->processOrder(iocSell);

    EXPECT_EQ(trades.size(), 1);
    EXPECT_EQ(trades[0].quantity, 10);
    EXPECT_EQ(iocSell.status, OrderStatus::PartiallyFilled); // Based on how OrderBook updates it at the end
    EXPECT_EQ(iocSell.leavesQuantity, 0);
}

TEST_F(MatchingEngineTest, FOKOrder) {
    Order buy{1, 1, 100, 0, 10, 10, Side::Buy, OrderType::Limit, TimeInForce::Day, OrderStatus::New, currentTimestamp()};
    me->processOrder(buy);

    Order fokSell{2, 1, 100, 0, 15, 15, Side::Sell, OrderType::FOK, TimeInForce::FOK, OrderStatus::New, currentTimestamp()};
    auto trades = me->processOrder(fokSell);

    EXPECT_TRUE(trades.empty());
    EXPECT_EQ(fokSell.status, OrderStatus::Canceled);
}

TEST_F(MatchingEngineTest, PostOnlyOrder) {
    Order buy{1, 1, 100, 0, 10, 10, Side::Buy, OrderType::Limit, TimeInForce::Day, OrderStatus::New, currentTimestamp()};
    me->processOrder(buy);

    Order postOnlySell{2, 1, 100, 0, 10, 10, Side::Sell, OrderType::PostOnly, TimeInForce::Day, OrderStatus::New, currentTimestamp()};
    auto trades = me->processOrder(postOnlySell);

    EXPECT_TRUE(trades.empty());
    EXPECT_EQ(postOnlySell.status, OrderStatus::Rejected);
}

TEST_F(MatchingEngineTest, StopOrder) {
    Order buy{1, 1, 100, 0, 10, 10, Side::Buy, OrderType::Limit, TimeInForce::Day, OrderStatus::New, currentTimestamp()};
    me->processOrder(buy);

    Order stopSell{2, 1, 0, 100, 10, 10, Side::Sell, OrderType::Stop, TimeInForce::Day, OrderStatus::New, currentTimestamp()};
    auto tradesStop = me->processOrder(stopSell);
    EXPECT_TRUE(tradesStop.empty());

    Order triggerSell{3, 1, 100, 0, 5, 5, Side::Sell, OrderType::Limit, TimeInForce::Day, OrderStatus::New, currentTimestamp()};
    auto tradesTrigger = me->processOrder(triggerSell);

    EXPECT_EQ(tradesTrigger.size(), 2);
    EXPECT_EQ(tradesTrigger[0].makerOrderId, 1);
    EXPECT_EQ(tradesTrigger[0].takerOrderId, 3);
    EXPECT_EQ(tradesTrigger[1].makerOrderId, 1);
    EXPECT_EQ(tradesTrigger[1].takerOrderId, 2);
}
