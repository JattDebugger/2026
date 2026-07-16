#pragma once

#include "types.hpp"
#include <unordered_map>

namespace quant {

struct Position {
    int64_t quantity{0};
    double average_price{0.0};
    double realized_pnl{0.0};
};

class PortfolioManager {
public:
    void on_fill(SymbolId symbol, Side side, Price price, Quantity qty);

    [[nodiscard]] const Position& get_position(SymbolId symbol) const;
    [[nodiscard]] double get_total_realized_pnl() const noexcept;

private:
    std::unordered_map<SymbolId, Position> positions_;

    // Provide a default empty position for untracked symbols
    static const Position empty_position_;
};

} // namespace quant
