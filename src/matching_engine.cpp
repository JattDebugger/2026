#include "matching_engine.hpp"

namespace quant {

void MatchingEngine::process_order(Order order) {
    if (order_books_.find(order.symbol) == order_books_.end()) {
        order_books_.emplace(order.symbol, OrderBook(order.symbol));
    }

    OrderBook& book = order_books_.at(order.symbol);

    switch (order.type) {
        case OrderType::Limit:
            match_limit_order(book, order);
            if (!order.is_filled()) book.add_order(order);
            break;

        case OrderType::Market:
            match_market_order(book, order);
            // Remaining market order is generally canceled if liquidity exhausted
            break;

        case OrderType::IOC:
            match_limit_order(book, order);
            // Do not add to book, let remaining cancel
            break;

        case OrderType::FOK:
            if (can_fill_completely(book, order)) {
                match_limit_order(book, order);
            }
            break;

        case OrderType::PostOnly:
            if (!would_match(book, order)) {
                book.add_order(order);
            }
            break;

        case OrderType::Stop:
        case OrderType::StopLimit:
            // For simplicity, add to a stop order book (omitted for brevity, or assume these hit
            // risk engine first to be triggered. We'll add it directly to book if triggered).
            // A full implementation would keep a separate priority queue for Stop orders based on stop_price.
            break;
    }
}

void MatchingEngine::cancel_order(SymbolId symbol, OrderId id) {
    if (auto it = order_books_.find(symbol); it != order_books_.end()) {
        it->second.cancel_order(id);
    }
}

const OrderBook* MatchingEngine::get_order_book(SymbolId symbol) const {
    auto it = order_books_.find(symbol);
    if (it != order_books_.end()) {
        return &it->second;
    }
    return nullptr;
}

bool MatchingEngine::would_match(const OrderBook& book, const Order& order) const {
    if (order.side == Side::Buy) {
        auto best_ask = book.get_best_ask();
        return best_ask.has_value() && best_ask.value() <= order.price;
    } else {
        auto best_bid = book.get_best_bid();
        return best_bid.has_value() && best_bid.value() >= order.price;
    }
}

bool MatchingEngine::can_fill_completely(const OrderBook& book, const Order& order) const {
    Quantity accum{0};
    if (order.side == Side::Buy) {
        for (const auto& [price, level] : book.asks_) {
            if (price > order.price) break;
            accum.value += level.total_quantity.value;
            if (accum.value >= order.quantity.value) return true;
        }
    } else {
        for (const auto& [price, level] : book.bids_) {
            if (price < order.price) break;
            accum.value += level.total_quantity.value;
            if (accum.value >= order.quantity.value) return true;
        }
    }
    return false;
}

void MatchingEngine::match_limit_order(OrderBook& book, Order& order) {
    if (order.side == Side::Buy) {
        while (!order.is_filled() && !book.asks_.empty()) {
            auto best_ask_it = book.asks_.begin();
            if (best_ask_it->first > order.price) break;

            auto& level = best_ask_it->second;
            while (!order.is_filled() && !level.orders.empty()) {
                Order& resting = level.orders.front();
                Quantity match_qty{std::min(order.remaining().value, resting.remaining().value)};

                order.executed_quantity.value += match_qty.value;
                resting.executed_quantity.value += match_qty.value;
                level.total_quantity.value -= match_qty.value;

                fills_.push_back({order.id, order.symbol, resting.price, match_qty, order.side});
                fills_.push_back({resting.id, resting.symbol, resting.price, match_qty, resting.side});

                if (resting.is_filled()) {
                    book.order_map_.erase(resting.id);
                    level.orders.pop_front();
                }
            }
            if (level.orders.empty()) {
                book.asks_.erase(best_ask_it);
            }
        }
    } else {
        while (!order.is_filled() && !book.bids_.empty()) {
            auto best_bid_it = book.bids_.begin();
            if (best_bid_it->first < order.price) break;

            auto& level = best_bid_it->second;
            while (!order.is_filled() && !level.orders.empty()) {
                Order& resting = level.orders.front();
                Quantity match_qty{std::min(order.remaining().value, resting.remaining().value)};

                order.executed_quantity.value += match_qty.value;
                resting.executed_quantity.value += match_qty.value;
                level.total_quantity.value -= match_qty.value;

                fills_.push_back({order.id, order.symbol, resting.price, match_qty, order.side});
                fills_.push_back({resting.id, resting.symbol, resting.price, match_qty, resting.side});

                if (resting.is_filled()) {
                    book.order_map_.erase(resting.id);
                    level.orders.pop_front();
                }
            }
            if (level.orders.empty()) {
                book.bids_.erase(best_bid_it);
            }
        }
    }
}

void MatchingEngine::match_market_order(OrderBook& book, Order& order) {
    if (order.side == Side::Buy) {
        while (!order.is_filled() && !book.asks_.empty()) {
            auto best_ask_it = book.asks_.begin();
            auto& level = best_ask_it->second;

            while (!order.is_filled() && !level.orders.empty()) {
                Order& resting = level.orders.front();
                Quantity match_qty{std::min(order.remaining().value, resting.remaining().value)};

                order.executed_quantity.value += match_qty.value;
                resting.executed_quantity.value += match_qty.value;
                level.total_quantity.value -= match_qty.value;

                fills_.push_back({order.id, order.symbol, resting.price, match_qty, order.side});
                fills_.push_back({resting.id, resting.symbol, resting.price, match_qty, resting.side});

                if (resting.is_filled()) {
                    book.order_map_.erase(resting.id);
                    level.orders.pop_front();
                }
            }
            if (level.orders.empty()) {
                book.asks_.erase(best_ask_it);
            }
        }
    } else {
        while (!order.is_filled() && !book.bids_.empty()) {
            auto best_bid_it = book.bids_.begin();
            auto& level = best_bid_it->second;

            while (!order.is_filled() && !level.orders.empty()) {
                Order& resting = level.orders.front();
                Quantity match_qty{std::min(order.remaining().value, resting.remaining().value)};

                order.executed_quantity.value += match_qty.value;
                resting.executed_quantity.value += match_qty.value;
                level.total_quantity.value -= match_qty.value;

                fills_.push_back({order.id, order.symbol, resting.price, match_qty, order.side});
                fills_.push_back({resting.id, resting.symbol, resting.price, match_qty, resting.side});

                if (resting.is_filled()) {
                    book.order_map_.erase(resting.id);
                    level.orders.pop_front();
                }
            }
            if (level.orders.empty()) {
                book.bids_.erase(best_bid_it);
            }
        }
    }
}

} // namespace quant
