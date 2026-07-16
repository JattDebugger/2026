#pragma once

#include "order.hpp"
#include <unordered_map>

namespace quant {

struct RiskLimits {
    Quantity max_order_quantity{10000};
    Price max_price_deviation{1000}; // e.g. ticks from reference price
    Quantity max_position{100000};
};

class RiskEngine {
public:
    explicit RiskEngine(RiskLimits limits = RiskLimits{});

    // Validates an incoming order before it hits the matching engine
    bool validate_order(const Order& order, std::optional<Price> reference_price) const;

    // Update position for limits tracking (called on fill)
    void update_position(SymbolId symbol, Side side, Quantity executed_qty);

private:
    RiskLimits limits_;

    // Net position per symbol (positive for long, negative for short)
    std::unordered_map<SymbolId, int64_t> positions_;
};

} // namespace quant
