#pragma once
#include "execution.h"
#include <vector>

namespace QuantSim {
class Strategy {
public:
    virtual ~Strategy() = default;
    virtual void onMarketUpdate(const MarketUpdate& update) = 0;
    virtual void onExecutionReport(const ExecutionReport& report) = 0;
    void setExecutionSimulator(ExecutionSimulator* exec) { execution = exec; }
protected:
    ExecutionSimulator* execution = nullptr;
};

class BacktestEngine {
public:
    BacktestEngine(ExecutionSimulator* exec, MarketDataEngine* md);
    void addStrategy(Strategy* strategy);
    void run(const std::vector<Order>& historicalOrders);
private:
    ExecutionSimulator* execution;
    MarketDataEngine* marketData;
    std::vector<Strategy*> strategies;
};

class ReplayEngine {
public:
    ReplayEngine(MatchingEngine* me);
    void replay(const std::vector<Order>& orders);
private:
    MatchingEngine* matchingEngine;
};
}
