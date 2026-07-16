#include "LimitOrderBook.hpp"
#include <algorithm>

namespace trading {

void LimitOrderBook::add_order(Order* order, std::vector<Trade>& trades) {
    if (order->type == OrderType::FOK) {
        // Peek at available liquidity
        Quantity available = 0;
        if (order->side == Side::Buy) {
            for (auto it = asks_.begin(); it != asks_.end() && it->first <= order->price; ++it) {
                available += it->second.total_quantity;
                if (available >= order->quantity) break;
            }
        } else {
            for (auto it = bids_.begin(); it != bids_.end() && it->first >= order->price; ++it) {
                available += it->second.total_quantity;
                if (available >= order->quantity) break;
            }
        }

        if (available < order->quantity) {
            order->status = OrderStatus::Canceled;
            return;
        }
    }

    if (order->type == OrderType::Market || order->type == OrderType::IOC || order->type == OrderType::FOK) {
        match_order(order, trades);

        if (order->open_quantity > 0) {
            order->status = OrderStatus::Canceled;
        }
        return;
    }

    if (order->type == OrderType::PostOnly) {
        // Check if it would match immediately
        if (order->side == Side::Buy) {
            if (!asks_.empty() && order->price >= asks_.begin()->first) {
                order->status = OrderStatus::Rejected;
                return;
            }
        } else {
            if (!bids_.empty() && order->price <= bids_.begin()->first) {
                order->status = OrderStatus::Rejected;
                return;
            }
        }
    }

    match_order(order, trades);

    if (order->open_quantity > 0) {
        add_to_book(order);
    }
}

void LimitOrderBook::cancel_order(Order* order) {
    if (order->is_active()) {
        remove_from_book(order);
        order->status = OrderStatus::Canceled;
    }
}

void LimitOrderBook::match_order(Order* taker, std::vector<Trade>& trades) {
    if (taker->side == Side::Buy) {
        match_against_levels(taker, asks_, trades);
    } else {
        match_against_levels(taker, bids_, trades);
    }
}

template<typename MapType>
void LimitOrderBook::match_against_levels(Order* taker, MapType& levels, std::vector<Trade>& trades) {
    auto it = levels.begin();
    while (it != levels.end() && taker->open_quantity > 0) {
        Price level_price = it->first;

        // Price check for any type of limit-bound order (Limit, IOC, FOK, PostOnly)
        // Market orders execute at any available price, so they skip this check.
        if (taker->type != OrderType::Market) {
            if (taker->side == Side::Buy && taker->price < level_price) {
                break;
            }
            if (taker->side == Side::Sell && taker->price > level_price) {
                break;
            }
        }

        Level& level = it->second;
        Order* maker = level.head;

        while (maker != nullptr && taker->open_quantity > 0) {
            Quantity trade_qty = std::min(taker->open_quantity, maker->open_quantity);

            trades.push_back(Trade{
                .maker_order_id = maker->id,
                .taker_order_id = taker->id,
                .price = level_price,
                .quantity = trade_qty,
                .timestamp = taker->timestamp
            });

            taker->open_quantity -= trade_qty;
            taker->filled_quantity += trade_qty;
            maker->open_quantity -= trade_qty;
            maker->filled_quantity += trade_qty;
            level.total_quantity -= trade_qty;

            if (taker->open_quantity == 0) {
                taker->status = OrderStatus::Filled;
            } else {
                taker->status = OrderStatus::PartiallyFilled;
            }

            Order* next_maker = maker->next;

            if (maker->open_quantity == 0) {
                maker->status = OrderStatus::Filled;
                remove_from_book(maker);
            } else {
                maker->status = OrderStatus::PartiallyFilled;
            }

            maker = next_maker;
        }

        if (level.head == nullptr) {
            it = levels.erase(it);
        } else {
            ++it;
        }
    }
}

void LimitOrderBook::add_to_book(Order* order) {
    Level* level = nullptr;
    if (order->side == Side::Buy) {
        level = &bids_[order->price];
    } else {
        level = &asks_[order->price];
    }

    order->prev = level->tail;
    order->next = nullptr;

    if (level->tail != nullptr) {
        level->tail->next = order;
    } else {
        level->head = order;
    }

    level->tail = order;
    level->total_quantity += order->open_quantity;
}

void LimitOrderBook::remove_from_book(Order* order) {
    Level* level = nullptr;
    if (order->side == Side::Buy) {
        auto it = bids_.find(order->price);
        if (it != bids_.end()) {
            level = &it->second;
        }
    } else {
        auto it = asks_.find(order->price);
        if (it != asks_.end()) {
            level = &it->second;
        }
    }

    if (level) {
        if (order->prev != nullptr) {
            order->prev->next = order->next;
        } else {
            level->head = order->next;
        }

        if (order->next != nullptr) {
            order->next->prev = order->prev;
        } else {
            level->tail = order->prev;
        }

        level->total_quantity -= order->open_quantity;

        // Note: we don't erase the level here to keep the remove operation O(1) in the common case.
        // Empty levels are cleaned up during matching.
    }

    order->prev = nullptr;
    order->next = nullptr;
}

} // namespace trading
