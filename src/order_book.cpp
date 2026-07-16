#include "order_book.h"
#include <algorithm>

namespace QuantSim {

OrderBook::OrderBook(SymbolId sym) : symbol(sym) {}

void OrderBook::addOrder(const Order& order) {
    if (order.side == Side::Buy) {
        auto it = bids.find(order.price);
        if (it == bids.end()) {
            it = bids.emplace(order.price, PriceLevel(order.price)).first;
        }
        it->second.addOrder(BookOrder(order.id, order.leavesQuantity, order.timestamp));
        if (bids.size() + asks.size() > peakDepth) peakDepth = bids.size() + asks.size();
    } else {
        auto it = asks.find(order.price);
        if (it == asks.end()) {
            it = asks.emplace(order.price, PriceLevel(order.price)).first;
        }
        it->second.addOrder(BookOrder(order.id, order.leavesQuantity, order.timestamp));
        if (bids.size() + asks.size() > peakDepth) peakDepth = bids.size() + asks.size();
    }
    orderMap[order.id] = {order.side, order.price};
}

void OrderBook::cancelOrder(const Order& order) {
    auto mapIt = orderMap.find(order.id);
    if (mapIt == orderMap.end()) return;

    Side side = mapIt->second.side;
    Price price = mapIt->second.price;
    orderMap.erase(mapIt);

    Quantity canceledQty = 0;
    if (side == Side::Buy) {
        auto it = bids.find(price);
        if (it != bids.end()) {
            if (it->second.cancelOrder(order.id, canceledQty)) {
                if (it->second.orders.empty()) bids.erase(it);
            }
        }
    } else {
        auto it = asks.find(price);
        if (it != asks.end()) {
            if (it->second.cancelOrder(order.id, canceledQty)) {
                if (it->second.orders.empty()) asks.erase(it);
            }
        }
    }
}

Price OrderBook::getBestBid() const noexcept {
    if (bids.empty()) return INVALID_PRICE;
    return bids.begin()->first;
}

Price OrderBook::getBestAsk() const noexcept {
    if (asks.empty()) return INVALID_PRICE;
    return asks.begin()->first;
}

void OrderBook::match(Order& incomingOrder, std::vector<Trade>& trades) {
    if (incomingOrder.leavesQuantity == 0) return;

    if (incomingOrder.type == OrderType::PostOnly) {
        if (incomingOrder.side == Side::Buy && incomingOrder.price >= getBestAsk() && getBestAsk() != INVALID_PRICE) {
            incomingOrder.status = OrderStatus::Rejected;
            incomingOrder.leavesQuantity = 0;
            return;
        }
        if (incomingOrder.side == Side::Sell && incomingOrder.price <= getBestBid() && getBestBid() != INVALID_PRICE) {
            incomingOrder.status = OrderStatus::Rejected;
            incomingOrder.leavesQuantity = 0;
            return;
        }
    }

    if (incomingOrder.type == OrderType::FOK || incomingOrder.tif == TimeInForce::FOK) {
        Quantity available = 0;
        if (incomingOrder.side == Side::Buy) {
            for (auto& [price, level] : asks) {
                if (incomingOrder.type != OrderType::Market && price > incomingOrder.price) break;
                available += level.totalQuantity;
                if (available >= incomingOrder.leavesQuantity) break;
            }
        } else {
            for (auto& [price, level] : bids) {
                if (incomingOrder.type != OrderType::Market && price < incomingOrder.price) break;
                available += level.totalQuantity;
                if (available >= incomingOrder.leavesQuantity) break;
            }
        }
        if (available < incomingOrder.leavesQuantity) {
            incomingOrder.status = OrderStatus::Canceled;
            incomingOrder.leavesQuantity = 0;
            return;
        }
    }

    matchLimitOrMarket(incomingOrder, trades);

    if (incomingOrder.leavesQuantity > 0 && (incomingOrder.type == OrderType::IOC || incomingOrder.tif == TimeInForce::IOC || incomingOrder.type == OrderType::Market)) {
        incomingOrder.status = (incomingOrder.leavesQuantity == incomingOrder.quantity) ? OrderStatus::Canceled : OrderStatus::PartiallyFilled;
        incomingOrder.leavesQuantity = 0;
    }
}

void OrderBook::matchLimitOrMarket(Order& incomingOrder, std::vector<Trade>& trades) {
    auto ts = currentTimestamp();

    if (incomingOrder.side == Side::Buy) {
        auto it = asks.begin();
        while (it != asks.end() && incomingOrder.leavesQuantity > 0) {
            // FIX: Ensure limit price check applies to IOC/FOK/Limit as well
            if (incomingOrder.type != OrderType::Market && it->first > incomingOrder.price) {
                break;
            }

            PriceLevel& level = it->second;
            while (!level.orders.empty() && incomingOrder.leavesQuantity > 0) {
                BookOrder& restingOrder = level.orders.front();
                Quantity tradedQty = std::min(incomingOrder.leavesQuantity, restingOrder.quantity);

                trades.emplace_back(Trade{
                    restingOrder.id,
                    incomingOrder.id,
                    symbol,
                    it->first,
                    tradedQty,
                    ts
                });

                incomingOrder.leavesQuantity -= tradedQty;
                restingOrder.quantity -= tradedQty;
                level.totalQuantity -= tradedQty;

                if (restingOrder.quantity == 0) {
                    orderMap.erase(restingOrder.id);
                    level.orders.erase(level.orders.begin());
                }
            }

            if (level.orders.empty()) {
                it = asks.erase(it);
            } else {
                ++it;
            }
        }
    } else {
        auto it = bids.begin();
        while (it != bids.end() && incomingOrder.leavesQuantity > 0) {
            // FIX: Ensure limit price check applies to IOC/FOK/Limit as well
            if (incomingOrder.type != OrderType::Market && it->first < incomingOrder.price) {
                break;
            }

            PriceLevel& level = it->second;
            while (!level.orders.empty() && incomingOrder.leavesQuantity > 0) {
                BookOrder& restingOrder = level.orders.front();
                Quantity tradedQty = std::min(incomingOrder.leavesQuantity, restingOrder.quantity);

                trades.emplace_back(Trade{
                    restingOrder.id,
                    incomingOrder.id,
                    symbol,
                    it->first,
                    tradedQty,
                    ts
                });

                incomingOrder.leavesQuantity -= tradedQty;
                restingOrder.quantity -= tradedQty;
                level.totalQuantity -= tradedQty;

                if (restingOrder.quantity == 0) {
                    orderMap.erase(restingOrder.id);
                    level.orders.erase(level.orders.begin());
                }
            }

            if (level.orders.empty()) {
                it = bids.erase(it);
            } else {
                ++it;
            }
        }
    }

    if (incomingOrder.leavesQuantity == 0) {
        incomingOrder.status = OrderStatus::Filled;
    } else if (incomingOrder.leavesQuantity < incomingOrder.quantity) {
        incomingOrder.status = OrderStatus::PartiallyFilled;
    }
}

} // namespace QuantSim
