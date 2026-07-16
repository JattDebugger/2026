#include "matching_engine.h"

namespace QuantSim {

MatchingEngine::MatchingEngine() {
    orderBooks.reserve(1024);
}

OrderBook* MatchingEngine::getOrderBook(SymbolId symbol) {
    auto it = orderBooks.find(symbol);
    if (it == orderBooks.end()) {
        auto res = orderBooks.emplace(symbol, OrderBook(symbol));
        return &(res.first->second);
    }
    return &(it->second);
}

std::vector<Trade> MatchingEngine::processOrder(Order& order) {
    std::vector<Trade> trades;

    if (order.quantity == 0 || order.leavesQuantity == 0) {
        order.status = OrderStatus::Rejected;
        return trades;
    }

    if (order.type == OrderType::Stop || order.type == OrderType::StopLimit) {
        stopOrders[order.symbol].push_back(order);
        order.status = OrderStatus::New;
        return trades;
    }

    OrderBook* book = getOrderBook(order.symbol);
    book->match(order, trades);

    if (order.leavesQuantity > 0 && order.status != OrderStatus::Rejected && order.status != OrderStatus::Canceled) {
        if (order.type == OrderType::Limit || order.type == OrderType::PostOnly) {
            book->addOrder(order);
        }
    }

    if (!trades.empty()) {
        Price lastTradePrice = trades.back().price;
        triggerStopOrders(order.symbol, lastTradePrice, trades);
    }

    return trades;
}

void MatchingEngine::triggerStopOrders(SymbolId symbol, Price lastTradePrice, std::vector<Trade>& trades) {
    auto it = stopOrders.find(symbol);
    if (it == stopOrders.end() || it->second.empty()) return;

    std::vector<Order>& stops = it->second;
    OrderBook* book = getOrderBook(symbol);

    for (size_t i = 0; i < stops.size(); ) {
        Order& so = stops[i];
        bool triggered = false;

        if (so.side == Side::Buy && lastTradePrice >= so.stopPrice) {
            triggered = true;
        } else if (so.side == Side::Sell && lastTradePrice <= so.stopPrice) {
            triggered = true;
        }

        if (triggered) {
            so.type = (so.type == OrderType::Stop) ? OrderType::Market : OrderType::Limit;
            book->match(so, trades);

            if (so.leavesQuantity > 0 && so.type == OrderType::Limit) {
                book->addOrder(so);
            }

            stops[i] = std::move(stops.back());
            stops.pop_back();
        } else {
            ++i;
        }
    }
}

void MatchingEngine::cancelOrder(OrderId id, SymbolId symbol) {
    OrderBook* book = getOrderBook(symbol);
    Order dummy;
    dummy.id = id;
    book->cancelOrder(dummy);

    auto it = stopOrders.find(symbol);
    if (it != stopOrders.end()) {
        auto& stops = it->second;
        for (size_t i = 0; i < stops.size(); ++i) {
            if (stops[i].id == id) {
                stops[i] = std::move(stops.back());
                stops.pop_back();
                break;
            }
        }
    }
}

} // namespace QuantSim
