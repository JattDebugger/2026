#pragma once
#include "matching_engine.h"
#include "risk_engine.h"
#include "market_data.h"
#include <vector>
#include <functional>

namespace QuantSim {
struct ExecutionReport {
    OrderId orderId;
    SymbolId symbol;
    OrderStatus status;
    Quantity filledQuantity;
    Quantity leavesQuantity;
    Price lastFilledPrice;
    Timestamp timestamp;
};

class ExecutionSimulator {
public:
    ExecutionSimulator(MatchingEngine* me, RiskEngine* re, MarketDataEngine* md);

    using ExecutionCallback = std::function<void(const ExecutionReport&)>;
    void setCallback(ExecutionCallback cb) { callback = std::move(cb); }

    void sendOrder(Order& order);
    void cancelOrder(OrderId orderId, SymbolId symbol);

private:
    MatchingEngine* matchingEngine;
    RiskEngine* riskEngine;
    MarketDataEngine* marketDataEngine;
    ExecutionCallback callback;
};
}
