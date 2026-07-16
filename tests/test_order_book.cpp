#include <gtest/gtest.h>
#include "order_book.hpp"

using namespace quant;

class OrderBookTest : public ::testing::Test {
protected:
    OrderBook book{SymbolId(1)};
};

TEST_F(OrderBookTest, AddAndGetBest) {
    Order b1(OrderId(1), SymbolId(1), Price(100), Quantity(10), Side::Buy, OrderType::Limit);
    Order a1(OrderId(2), SymbolId(1), Price(105), Quantity(10), Side::Sell, OrderType::Limit);

    book.add_order(b1);
    book.add_order(a1);

    EXPECT_EQ(book.get_best_bid()->value, 100);
    EXPECT_EQ(book.get_best_ask()->value, 105);
}

TEST_F(OrderBookTest, CancelOrder) {
    Order b1(OrderId(1), SymbolId(1), Price(100), Quantity(10), Side::Buy, OrderType::Limit);
    book.add_order(b1);
    EXPECT_EQ(book.get_best_bid()->value, 100);

    book.cancel_order(OrderId(1));
    EXPECT_FALSE(book.get_best_bid().has_value());
}

TEST_F(OrderBookTest, ReduceOrder) {
    Order b1(OrderId(1), SymbolId(1), Price(100), Quantity(10), Side::Buy, OrderType::Limit);
    book.add_order(b1);

    // Reduce from 10 to 4
    book.reduce_order(OrderId(1), Quantity(4));

    // Total qty logic is internal to the book right now, but best bid remains 100
    EXPECT_EQ(book.get_best_bid()->value, 100);
}

TEST_F(OrderBookTest, PricePriority) {
    Order b1(OrderId(1), SymbolId(1), Price(100), Quantity(10), Side::Buy, OrderType::Limit);
    Order b2(OrderId(2), SymbolId(1), Price(102), Quantity(10), Side::Buy, OrderType::Limit);

    book.add_order(b1);
    book.add_order(b2);

    EXPECT_EQ(book.get_best_bid()->value, 102);
}
