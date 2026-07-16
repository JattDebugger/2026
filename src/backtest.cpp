#include "backtest.h"

namespace QuantSim {

BacktestEngine::BacktestEngine(ExecutionSimulator* exec, MarketDataEngine* md)
    : execution(exec), marketData(md) {

    execution->setCallback([this](const ExecutionReport& report) {
        for (auto* strat : strategies) {
            strat->onExecutionReport(report);
        }
    });
}

void BacktestEngine::addStrategy(Strategy* strategy) {
    strategy->setExecutionSimulator(execution);
    strategies.push_back(strategy);
}

void BacktestEngine::run(const std::vector<Order>& historicalOrders) {
    for (auto order : historicalOrders) {
        execution->sendOrder(order);
    }
}

ReplayEngine::ReplayEngine(MatchingEngine* me) : matchingEngine(me) {}

void ReplayEngine::replay(const std::vector<Order>& orders) {
    for (auto order : orders) {
        matchingEngine->processOrder(order);
    }
}

} // namespace QuantSim
