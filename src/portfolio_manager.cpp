#include "portfolio_manager.hpp"

namespace quant {

const Position PortfolioManager::empty_position_{0, 0.0, 0.0};

void PortfolioManager::on_fill(SymbolId symbol, Side side, Price price, Quantity qty) {
    Position& pos = positions_[symbol];

    double fill_qty = static_cast<double>(qty.value);
    double fill_price = static_cast<double>(price.value);

    if (side == Side::Buy) {
        if (pos.quantity < 0) {
            // Closing short position
            double closed_qty = std::min(static_cast<double>(-pos.quantity), fill_qty);
            pos.realized_pnl += closed_qty * (pos.average_price - fill_price);

            if (fill_qty > closed_qty) {
                // Flipped to long
                pos.quantity = static_cast<int64_t>(fill_qty - closed_qty);
                pos.average_price = fill_price;
            } else {
                pos.quantity += static_cast<int64_t>(fill_qty);
                if (pos.quantity == 0) pos.average_price = 0.0;
            }
        } else {
            // Opening/adding to long position
            double new_qty = static_cast<double>(pos.quantity) + fill_qty;
            pos.average_price = ((static_cast<double>(pos.quantity) * pos.average_price) + (fill_qty * fill_price)) / new_qty;
            pos.quantity += static_cast<int64_t>(fill_qty);
        }
    } else { // Sell
        if (pos.quantity > 0) {
            // Closing long position
            double closed_qty = std::min(static_cast<double>(pos.quantity), fill_qty);
            pos.realized_pnl += closed_qty * (fill_price - pos.average_price);

            if (fill_qty > closed_qty) {
                // Flipped to short
                pos.quantity = -static_cast<int64_t>(fill_qty - closed_qty);
                pos.average_price = fill_price;
            } else {
                pos.quantity -= static_cast<int64_t>(fill_qty);
                if (pos.quantity == 0) pos.average_price = 0.0;
            }
        } else {
            // Opening/adding to short position
            double new_qty = static_cast<double>(-pos.quantity) + fill_qty;
            pos.average_price = ((static_cast<double>(-pos.quantity) * pos.average_price) + (fill_qty * fill_price)) / new_qty;
            pos.quantity -= static_cast<int64_t>(fill_qty);
        }
    }
}

const Position& PortfolioManager::get_position(SymbolId symbol) const {
    if (auto it = positions_.find(symbol); it != positions_.end()) {
        return it->second;
    }
    return empty_position_;
}

double PortfolioManager::get_total_realized_pnl() const noexcept {
    double total = 0.0;
    for (const auto& [_, pos] : positions_) {
        total += pos.realized_pnl;
    }
    return total;
}

} // namespace quant
