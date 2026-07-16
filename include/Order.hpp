#pragma once

#include "Types.hpp"
#include <cstdint>
#include <ostream>

namespace trading {

struct Order {
    OrderId id{INVALID_ORDER_ID};
    Price price{0};
    Quantity quantity{0};
    Quantity open_quantity{0};
    Quantity filled_quantity{0};
    Timestamp timestamp{0};
    Side side{Side::Buy};
    OrderType type{OrderType::Limit};
    OrderStatus status{OrderStatus::New};

    // Pointers for intrusive linked list in the order book (to avoid allocations)
    Order* prev{nullptr};
    Order* next{nullptr};

    [[nodiscard]] constexpr bool is_active() const noexcept {
        return status == OrderStatus::New || status == OrderStatus::PartiallyFilled;
    }
};

// Ensure it fits well in cache lines.
static_assert(sizeof(Order) <= 64, "Order struct should fit in a single 64-byte cache line.");

} // namespace trading
