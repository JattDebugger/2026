#include "MatchingEngine.hpp"

namespace trading {

MatchingEngine::MatchingEngine() {
    // Pre-allocate space in order_map to prevent resizing on the critical path
    order_map_.reserve(1'000'000);
}

Order* MatchingEngine::process_order(OrderId id, Side side, OrderType type, Quantity quantity, Price price, Timestamp timestamp, std::vector<Trade>& trades) {
    if (quantity == 0) return nullptr;

    Order* order = order_pool_.allocate();
    order->id = id;
    order->side = side;
    order->type = type;
    order->quantity = quantity;
    order->open_quantity = quantity;
    order->filled_quantity = 0;
    order->price = price;
    order->timestamp = timestamp;
    order->status = OrderStatus::New;
    order->prev = nullptr;
    order->next = nullptr;

    order_map_[id] = order;

    lob_.add_order(order, trades);

    // Memory management: If the order is fully resolved (filled, canceled, rejected) and
    // it's not in the book anymore, we could potentially free it.
    // However, in this simulator, we might want to keep the order state queryable via order_map_.
    // For maximum latency, if an order is no longer active, you might immediately deallocate it.
    // We'll leave it allocated for consistency and lookup, similar to standard HFT gateways.

    return order;
}

bool MatchingEngine::cancel_order(OrderId id) {
    auto it = order_map_.find(id);
    if (it != order_map_.end()) {
        Order* order = it->second;
        if (order->is_active()) {
            lob_.cancel_order(order);
            return true;
        }
    }
    return false;
}

} // namespace trading
