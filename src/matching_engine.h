#pragma once
#include "order_book.h"
#include <unordered_map>
#include <vector>

namespace QuantSim {
class MatchingEngine {
public:
    MatchingEngine();
    std::vector<Trade> processOrder(Order& order);
    void cancelOrder(OrderId id, SymbolId symbol);
    OrderBook* getOrderBook(SymbolId symbol);

private:
    void triggerStopOrders(SymbolId symbol, Price lastTradePrice, std::vector<Trade>& trades);
    std::unordered_map<SymbolId, OrderBook> orderBooks;
    std::unordered_map<SymbolId, std::vector<Order>> stopOrders;
};
}
