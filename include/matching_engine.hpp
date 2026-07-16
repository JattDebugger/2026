#pragma once

#include "order_book.hpp"
#include <unordered_map>
#include <vector>

namespace quant {

struct Fill {
    OrderId order_id;
    SymbolId symbol;
    Price price;
    Quantity quantity;
    Side side;
};

class MatchingEngine {
public:
    void process_order(Order order);
    void cancel_order(SymbolId symbol, OrderId id);

    const OrderBook* get_order_book(SymbolId symbol) const;

    // Test access
    const std::vector<Fill>& get_fills() const { return fills_; }
    void clear_fills() { fills_.clear(); }

private:
    std::unordered_map<SymbolId, OrderBook> order_books_;
    std::vector<Fill> fills_;

    bool would_match(const OrderBook& book, const Order& order) const;
    bool can_fill_completely(const OrderBook& book, const Order& order) const;

    void match_limit_order(OrderBook& book, Order& order);
    void match_market_order(OrderBook& book, Order& order);
};

} // namespace quant
