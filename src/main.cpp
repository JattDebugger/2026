#include "matching_engine.h"
#include "risk_engine.h"
#include "market_data.h"
#include "execution.h"
#include "backtest.h"
#include "infrastructure.h"
#include <iostream>

using namespace QuantSim;

class SimplePrintStrategy : public Strategy {
public:
    void onMarketUpdate(const MarketUpdate& update) override {
        std::cout << "Market Update - Symbol: " << update.symbol
                  << " | Bid: " << update.bestBid
                  << " | Ask: " << update.bestAsk << "\n";
    }

    void onExecutionReport(const ExecutionReport& report) override {
        std::cout << "Execution Report - Order: " << report.orderId
                  << " | Status: " << static_cast<int>(report.status)
                  << " | Filled: " << report.filledQuantity
                  << " @ " << report.lastFilledPrice << "\n";
    }
};

int main() {
    std::cout << "Initializing QuantSim Simulator...\n";

    MatchingEngine matchingEngine;
    MarketDataEngine marketDataEngine;
    PortfolioManager portfolioManager(1'000'000.0);
    RiskEngine riskEngine(&portfolioManager);

    ExecutionSimulator executionSimulator(&matchingEngine, &riskEngine, &marketDataEngine);
    BacktestEngine backtest(&executionSimulator, &marketDataEngine);

    SimplePrintStrategy strat;
    backtest.addStrategy(&strat);

    marketDataEngine.subscribe(1, [&strat](const MarketUpdate& update){
        strat.onMarketUpdate(update);
    });

    std::vector<Order> orders = {
        {1, 1, 100, 0, 10, 10, Side::Buy, OrderType::Limit, TimeInForce::Day, OrderStatus::New, currentTimestamp()},
        {2, 1, 105, 0, 5, 5, Side::Sell, OrderType::Limit, TimeInForce::Day, OrderStatus::New, currentTimestamp()},
        {3, 1, 0, 0, 15, 15, Side::Sell, OrderType::Market, TimeInForce::Day, OrderStatus::New, currentTimestamp()}
    };

    std::cout << "Running Backtest...\n";
    backtest.run(orders);

    std::cout << "Backtest complete.\n";
    return 0;
}
