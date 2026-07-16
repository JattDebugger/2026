#pragma once

#include <cstdint>
#include <string_view>
#include <limits>
#include <format>
#include <compare>

namespace quant {

// Strong types for compile-time safety
struct Price {
    int64_t value; // Represented as integer (e.g., ticks or fixed point)

    constexpr auto operator<=>(const Price&) const = default;
    constexpr bool operator==(const Price&) const = default;

    constexpr Price() : value(0) {}
    constexpr explicit Price(int64_t v) : value(v) {}

    static constexpr Price max() { return Price(std::numeric_limits<int64_t>::max()); }
    static constexpr Price min() { return Price(std::numeric_limits<int64_t>::min()); }
};

struct Quantity {
    uint64_t value;

    constexpr auto operator<=>(const Quantity&) const = default;
    constexpr bool operator==(const Quantity&) const = default;

    constexpr Quantity() : value(0) {}
    constexpr explicit Quantity(uint64_t v) : value(v) {}
};

struct OrderId {
    uint64_t value;

    constexpr auto operator<=>(const OrderId&) const = default;
    constexpr bool operator==(const OrderId&) const = default;

    constexpr OrderId() : value(0) {}
    constexpr explicit OrderId(uint64_t v) : value(v) {}
};

struct SymbolId {
    uint32_t value;

    constexpr auto operator<=>(const SymbolId&) const = default;
    constexpr bool operator==(const SymbolId&) const = default;

    constexpr SymbolId() : value(0) {}
    constexpr explicit SymbolId(uint32_t v) : value(v) {}
};

enum class Side : uint8_t {
    Buy = 0,
    Sell = 1
};

enum class OrderType : uint8_t {
    Market,
    Limit,
    Stop,
    StopLimit,
    IOC,
    FOK,
    PostOnly
};

} // namespace quant

// Provide std::hash for custom types to use in std::unordered_map
template<>
struct std::hash<quant::OrderId> {
    std::size_t operator()(const quant::OrderId& id) const noexcept {
        return std::hash<uint64_t>{}(id.value);
    }
};

template<>
struct std::hash<quant::SymbolId> {
    std::size_t operator()(const quant::SymbolId& id) const noexcept {
        return std::hash<uint32_t>{}(id.value);
    }
};
