#pragma once

#include "Types.hpp"
#include "Order.hpp"
#include "MemoryPool.hpp"
#include <map>
#include <vector>

namespace trading {

struct Trade {
    OrderId maker_order_id;
    OrderId taker_order_id;
    Price price;
    Quantity quantity;
    Timestamp timestamp;
};

class LimitOrderBook {
public:
    LimitOrderBook() = default;
    ~LimitOrderBook() = default;

    // Delete copy and move semantics
    LimitOrderBook(const LimitOrderBook&) = delete;
    LimitOrderBook& operator=(const LimitOrderBook&) = delete;
    LimitOrderBook(LimitOrderBook&&) = delete;
    LimitOrderBook& operator=(LimitOrderBook&&) = delete;

    void add_order(Order* order, std::vector<Trade>& trades);
    void cancel_order(Order* order);

    // Using a map to quickly iterate levels in sorted order.
    // In an absolute highest-performance HFT system, a fixed size array or flat hash map + bitset
    // for active levels might be used, but std::map with custom allocators or flat arrays is a good start.
    // For now we'll use std::map to ensure correct sorting (descending for bids, ascending for asks).

    struct Level {
        Order* head{nullptr};
        Order* tail{nullptr};
        Quantity total_quantity{0};
    };

    // Bids sorted highest to lowest
    std::map<Price, Level, std::greater<Price>> bids_;
    // Asks sorted lowest to highest
    std::map<Price, Level, std::less<Price>> asks_;

private:
    void match_order(Order* taker, std::vector<Trade>& trades);

    void add_to_book(Order* order);
    void remove_from_book(Order* order);

    template<typename MapType>
    void match_against_levels(Order* taker, MapType& levels, std::vector<Trade>& trades);
};

} // namespace trading
