#pragma once

#include "matching_engine.hpp"
#include "market_data_engine.hpp"
#include "portfolio_manager.hpp"
#include "risk_engine.hpp"
#include "strategy.hpp"
#include <vector>
#include <memory>

namespace quant {

class BacktestingEngine {
public:
    void add_strategy(std::shared_ptr<Strategy> strategy);

    // Simulates an order arriving at the exchange
    void send_order(Order order);

    // Feed historical trades/quotes to the simulation
    void feed_market_data(const TopOfBook& tob);
    void feed_market_data(const Trade& trade);

    PortfolioManager& get_portfolio() { return portfolio_; }

private:
    MatchingEngine engine_;
    MarketDataEngine md_engine_;
    RiskEngine risk_engine_;
    PortfolioManager portfolio_;
    std::vector<std::shared_ptr<Strategy>> strategies_;

    void process_fills(OrderId strategy_order_id);
};

} // namespace quant
