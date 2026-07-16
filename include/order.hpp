#pragma once

#include "types.hpp"

namespace quant {

struct Order {
    OrderId id;
    SymbolId symbol;
    Price price;
    Quantity quantity;
    Quantity executed_quantity;
    Side side;
    OrderType type;

    // Additional state
    Price stop_price{0};
    uint64_t timestamp;

    constexpr Order() = default;

    constexpr Order(OrderId id_, SymbolId symbol_, Price price_, Quantity quantity_, Side side_, OrderType type_, uint64_t timestamp_ = 0)
        : id(id_), symbol(symbol_), price(price_), quantity(quantity_), executed_quantity(0),
          side(side_), type(type_), timestamp(timestamp_) {}

    [[nodiscard]] constexpr Quantity remaining() const noexcept {
        return Quantity{quantity.value - executed_quantity.value};
    }

    [[nodiscard]] constexpr bool is_filled() const noexcept {
        return executed_quantity.value == quantity.value;
    }
};

} // namespace quant
