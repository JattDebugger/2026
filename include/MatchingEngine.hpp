#pragma once

#include "Types.hpp"
#include "Order.hpp"
#include "MemoryPool.hpp"
#include "LimitOrderBook.hpp"
#include <unordered_map>
#include <vector>

namespace trading {

class MatchingEngine {
public:
    MatchingEngine();
    ~MatchingEngine() = default;

    // Delete copy and move semantics
    MatchingEngine(const MatchingEngine&) = delete;
    MatchingEngine& operator=(const MatchingEngine&) = delete;
    MatchingEngine(MatchingEngine&&) = delete;
    MatchingEngine& operator=(MatchingEngine&&) = delete;

    // Returns a pointer to the order or nullptr if rejected
    Order* process_order(OrderId id, Side side, OrderType type, Quantity quantity, Price price, Timestamp timestamp, std::vector<Trade>& trades);

    bool cancel_order(OrderId id);

private:
    LimitOrderBook lob_;
    MemoryPool<Order> order_pool_;

    // Fast lookup for cancelations.
    // In strict HFT, a flat array mapped by OrderId might be used if OrderIds are dense.
    std::unordered_map<OrderId, Order*> order_map_;
};

} // namespace trading
