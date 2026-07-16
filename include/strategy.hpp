#pragma once

#include "market_data_engine.hpp"
#include "matching_engine.hpp"
#include "portfolio_manager.hpp"

namespace quant {

class Strategy {
public:
    virtual ~Strategy() = default;

    // Callbacks from market and engine
    virtual void on_market_data_tob(const TopOfBook& tob) = 0;
    virtual void on_trade(const Trade& trade) = 0;
    virtual void on_fill(const Fill& fill) = 0;

    // A real strategy would also have ways to send orders to the Matching Engine
};

} // namespace quant
