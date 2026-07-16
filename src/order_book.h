#pragma once
#include "types.h"
#include <vector>
#include <map>
#include <unordered_map>

namespace QuantSim {

struct BookOrder {
    OrderId id;
    Quantity quantity;
    Timestamp timestamp;
    BookOrder(OrderId id_, Quantity qty_, Timestamp ts_)
        : id(id_), quantity(qty_), timestamp(ts_) {}
};

struct PriceLevel {
    Price price;
    Quantity totalQuantity;
    std::vector<BookOrder> orders;

    explicit PriceLevel(Price p) : price(p), totalQuantity(0) {}

    void addOrder(const BookOrder& order) {
        orders.push_back(order);
        totalQuantity += order.quantity;
    }

    bool cancelOrder(OrderId orderId, Quantity& outCanceledQty) {
        for (auto it = orders.begin(); it != orders.end(); ++it) {
            if (it->id == orderId) {
                outCanceledQty = it->quantity;
                totalQuantity -= outCanceledQty;
                orders.erase(it);
                return true;
            }
        }
        return false;
    }
};

class OrderBook {
public:
    explicit OrderBook(SymbolId symbol);

    [[nodiscard]] SymbolId getSymbol() const noexcept { return symbol; }
    void addOrder(const Order& order);
    void cancelOrder(const Order& order);
    void match(Order& incomingOrder, std::vector<Trade>& trades);

    [[nodiscard]] Price getBestBid() const noexcept;
    [[nodiscard]] Price getBestAsk() const noexcept;
    [[nodiscard]] uint64_t getPeakDepth() const noexcept { return peakDepth; }

private:
    void matchLimitOrMarket(Order& incomingOrder, std::vector<Trade>& trades);

    SymbolId symbol;
    std::map<Price, PriceLevel, std::greater<Price>> bids;
    std::map<Price, PriceLevel, std::less<Price>> asks;

    struct OrderLocation {
        Side side;
        Price price;
    };
    std::unordered_map<OrderId, OrderLocation> orderMap;
    uint64_t peakDepth = 0;
};

} // namespace QuantSim
