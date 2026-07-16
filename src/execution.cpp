#include "execution.h"

namespace QuantSim {

ExecutionSimulator::ExecutionSimulator(MatchingEngine* me, RiskEngine* re, MarketDataEngine* md)
    : matchingEngine(me), riskEngine(re), marketDataEngine(md) {}

void ExecutionSimulator::sendOrder(Order& order) {
    if (!riskEngine->checkOrder(order)) {
        order.status = OrderStatus::Rejected;
        if (callback) {
            callback({order.id, order.symbol, order.status, 0, order.quantity, 0, currentTimestamp()});
        }
        return;
    }

    auto trades = matchingEngine->processOrder(order);

    for (const auto& trade : trades) {
        if (callback) {
            callback({
                (trade.makerOrderId == order.id || trade.takerOrderId == order.id) ? order.id : (trade.makerOrderId != 0 ? trade.makerOrderId : trade.takerOrderId),
                trade.symbol,
                order.status,
                trade.quantity,
                order.leavesQuantity,
                trade.price,
                trade.timestamp
            });
        }
    }

    if (trades.empty() && callback) {
        callback({order.id, order.symbol, order.status, 0, order.leavesQuantity, 0, currentTimestamp()});
    }

    if (marketDataEngine && matchingEngine) {
        auto* book = matchingEngine->getOrderBook(order.symbol);
        MarketUpdate update{
            order.symbol,
            book->getBestBid(),
            book->getBestAsk(),
            trades.empty() ? 0 : trades.back().price,
            trades.empty() ? 0 : trades.back().quantity,
            currentTimestamp()
        };
        marketDataEngine->publish(update);
    }
}

void ExecutionSimulator::cancelOrder(OrderId orderId, SymbolId symbol) {
    matchingEngine->cancelOrder(orderId, symbol);
    if (callback) {
        callback({orderId, symbol, OrderStatus::Canceled, 0, 0, 0, currentTimestamp()});
    }

    if (marketDataEngine && matchingEngine) {
        auto* book = matchingEngine->getOrderBook(symbol);
        MarketUpdate update{
            symbol,
            book->getBestBid(),
            book->getBestAsk(),
            0,
            0,
            currentTimestamp()
        };
        marketDataEngine->publish(update);
    }
}

} // namespace QuantSim
