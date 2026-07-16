#pragma once

#include "Types.hpp"
#include <cstdint>

namespace trading {

class RiskEngine {
public:
    RiskEngine() = default;

    // In a real system, you would initialize this with limits per account/symbol
    void set_limits(Quantity max_order_size, Quantity max_position) {
        max_order_size_ = max_order_size;
        max_position_ = max_position;
    }

    [[nodiscard]] bool check_pre_trade_risk(Side side, Quantity quantity) const noexcept {
        if (quantity == 0 || quantity > max_order_size_) {
            return false;
        }

        // Simplified position check for demonstration
        if (side == Side::Buy) {
            if (current_position_ + quantity > max_position_) return false;
        } else {
            // Assuming short selling is allowed up to -max_position_
            if (current_position_ - static_cast<int64_t>(quantity) < -static_cast<int64_t>(max_position_)) return false;
        }

        return true;
    }

    void update_position(Side side, Quantity filled_quantity) noexcept {
        if (side == Side::Buy) {
            current_position_ += filled_quantity;
        } else {
            current_position_ -= filled_quantity;
        }
    }

private:
    Quantity max_order_size_{10'000'000};
    Quantity max_position_{100'000'000};
    int64_t current_position_{0};
};

} // namespace trading
