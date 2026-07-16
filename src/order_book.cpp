#include "order_book.hpp"

namespace quant {

OrderBook::OrderBook(SymbolId symbol) : symbol_(symbol) {}

void OrderBook::add_order(Order order) {
    if (order.side == Side::Buy) {
        auto& level = bids_[order.price];
        level.price = order.price;
        level.orders.push_back(order);
        level.total_quantity.value += order.remaining().value;
        order_map_[order.id] = std::prev(level.orders.end());
    } else {
        auto& level = asks_[order.price];
        level.price = order.price;
        level.orders.push_back(order);
        level.total_quantity.value += order.remaining().value;
        order_map_[order.id] = std::prev(level.orders.end());
    }
}

void OrderBook::remove_order_iterator(std::list<Order>::iterator it) {
    const Order& order = *it;

    if (order.side == Side::Buy) {
        auto level_it = bids_.find(order.price);
        if (level_it != bids_.end()) {
            level_it->second.total_quantity.value -= order.remaining().value;
            level_it->second.orders.erase(it);
            if (level_it->second.orders.empty()) {
                bids_.erase(level_it);
            }
        }
    } else {
        auto level_it = asks_.find(order.price);
        if (level_it != asks_.end()) {
            level_it->second.total_quantity.value -= order.remaining().value;
            level_it->second.orders.erase(it);
            if (level_it->second.orders.empty()) {
                asks_.erase(level_it);
            }
        }
    }
}

void OrderBook::cancel_order(OrderId id) {
    auto it = order_map_.find(id);
    if (it != order_map_.end()) {
        remove_order_iterator(it->second);
        order_map_.erase(it);
    }
}

void OrderBook::reduce_order(OrderId id, Quantity new_quantity) {
    auto it = order_map_.find(id);
    if (it != order_map_.end()) {
        Order& order = *(it->second);
        if (new_quantity.value < order.remaining().value) {
            Quantity diff{order.remaining().value - new_quantity.value};
            order.quantity.value -= diff.value;

            if (order.side == Side::Buy) {
                bids_[order.price].total_quantity.value -= diff.value;
            } else {
                asks_[order.price].total_quantity.value -= diff.value;
            }
        }
    }
}

std::optional<Price> OrderBook::get_best_bid() const noexcept {
    if (bids_.empty()) return std::nullopt;
    return bids_.begin()->first;
}

std::optional<Price> OrderBook::get_best_ask() const noexcept {
    if (asks_.empty()) return std::nullopt;
    return asks_.begin()->first;
}

} // namespace quant
