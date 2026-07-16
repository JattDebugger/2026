#pragma once
#include <cstdint>
#include <chrono>

namespace QuantSim {

using OrderId = uint64_t;
using SymbolId = uint32_t;
using Price = uint64_t;
using Quantity = uint64_t;
using Timestamp = uint64_t;

constexpr Price INVALID_PRICE = 0xFFFFFFFFFFFFFFFF;

enum class Side : uint8_t { Buy, Sell };

enum class OrderType : uint8_t {
    Market, Limit, Stop, StopLimit, IOC, FOK, PostOnly
};

enum class TimeInForce : uint8_t { Day, GTC, IOC, FOK };

enum class OrderStatus : uint8_t { New, PartiallyFilled, Filled, Canceled, Rejected };

struct Order {
    OrderId id;
    SymbolId symbol;
    Price price;
    Price stopPrice;
    Quantity quantity;
    Quantity leavesQuantity;
    Side side;
    OrderType type;
    TimeInForce tif;
    OrderStatus status;
    Timestamp timestamp;

    [[nodiscard]] constexpr bool isActive() const noexcept {
        return status == OrderStatus::New || status == OrderStatus::PartiallyFilled;
    }
};

struct Trade {
    OrderId makerOrderId;
    OrderId takerOrderId;
    SymbolId symbol;
    Price price;
    Quantity quantity;
    Timestamp timestamp;
};

inline Timestamp currentTimestamp() noexcept {
    return static_cast<Timestamp>(std::chrono::duration_cast<std::chrono::nanoseconds>(
        std::chrono::high_resolution_clock::now().time_since_epoch()
    ).count());
}

} // namespace QuantSim
