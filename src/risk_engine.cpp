#include "risk_engine.hpp"
#include <cmath>
#include <cstdlib>

namespace quant {

RiskEngine::RiskEngine(RiskLimits limits) : limits_(limits) {}

bool RiskEngine::validate_order(const Order& order, std::optional<Price> reference_price) const {
    // 1. Fat finger check (Quantity)
    if (order.quantity.value > limits_.max_order_quantity.value) {
        return false;
    }

    // 2. Price deviation check
    if (order.type == OrderType::Limit && reference_price.has_value()) {
        int64_t diff = std::abs(order.price.value - reference_price.value().value);
        if (diff > limits_.max_price_deviation.value) {
            return false;
        }
    }

    // 3. Position limit check
    int64_t current_pos = 0;
    if (auto it = positions_.find(order.symbol); it != positions_.end()) {
        current_pos = it->second;
    }

    int64_t new_pos = current_pos + (order.side == Side::Buy ? order.quantity.value : -static_cast<int64_t>(order.quantity.value));

    if (std::abs(new_pos) > static_cast<int64_t>(limits_.max_position.value)) {
        return false;
    }

    return true;
}

void RiskEngine::update_position(SymbolId symbol, Side side, Quantity executed_qty) {
    if (side == Side::Buy) {
        positions_[symbol] += executed_qty.value;
    } else {
        positions_[symbol] -= executed_qty.value;
    }
}

} // namespace quant
