#pragma once

#include "order.hpp"
#include <vector>
#include <map>
#include <list>
#include <unordered_map>
#include <optional>
#include <algorithm>

namespace quant {

// Forward declare MatchingEngine to be a friend
class MatchingEngine;

class OrderBook {
public:
    explicit OrderBook(SymbolId symbol);

    [[nodiscard]] SymbolId get_symbol() const noexcept { return symbol_; }

    void add_order(Order order);
    void cancel_order(OrderId id);

    // Modification: usually handled as cancel/replace in high-freq,
    // but for simplicity we can support modify_quantity.
    void reduce_order(OrderId id, Quantity new_quantity);

    // Get Best Bid / Best Ask
    [[nodiscard]] std::optional<Price> get_best_bid() const noexcept;
    [[nodiscard]] std::optional<Price> get_best_ask() const noexcept;

private:
    friend class MatchingEngine;

    SymbolId symbol_;

    // To avoid dynamic allocations in a real system we'd use intrusive lists and a memory pool.
    // For now, we will use a std::list for price-time priority queues at each price level,
    // and std::map to keep price levels sorted.
    // Optimization step later will convert this to a flat array/vector for cache locality.

    struct PriceLevel {
        Price price;
        std::list<Order> orders; // FIFO queue
        Quantity total_quantity{0};
    };

    // Use std::greater for Bids so highest price is first
    std::map<Price, PriceLevel, std::greater<Price>> bids_;

    // Use std::less for Asks so lowest price is first
    std::map<Price, PriceLevel, std::less<Price>> asks_;

    // Fast lookup for cancel/modify
    std::unordered_map<OrderId, std::list<Order>::iterator> order_map_;

    void remove_order_iterator(std::list<Order>::iterator it);
};

} // namespace quant
