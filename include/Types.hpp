#pragma once

#include <cstdint>
#include <string_view>
#include <limits>

namespace trading {

using Price = uint64_t;
using Quantity = uint32_t;
using OrderId = uint64_t;
using Timestamp = uint64_t;

constexpr Price INVALID_PRICE = std::numeric_limits<Price>::max();
constexpr OrderId INVALID_ORDER_ID = 0;

enum class Side : uint8_t {
    Buy = 0,
    Sell = 1
};

enum class OrderType : uint8_t {
    Limit = 0,
    Market = 1,
    IOC = 2,     // Immediate or Cancel
    FOK = 3,     // Fill or Kill
    PostOnly = 4
};

enum class OrderStatus : uint8_t {
    New = 0,
    PartiallyFilled = 1,
    Filled = 2,
    Canceled = 3,
    Rejected = 4
};

} // namespace trading
