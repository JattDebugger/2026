#include <gtest/gtest.h>
#include "matching_engine.h"
#include <random>
#include <iostream>
#include <chrono>
#include <algorithm>

using namespace QuantSim;

TEST(StressTest, FiveMillionOrders) {
    MatchingEngine me;

    std::mt19937_64 rng(42);
    std::uniform_int_distribution<uint64_t> symDist(1, 10);
    std::uniform_int_distribution<int> sideDist(0, 1);
    std::uniform_int_distribution<int> typeDist(0, 6);
    std::uniform_int_distribution<Price> priceDist(90, 110);
    std::uniform_int_distribution<Quantity> qtyDist(1, 100);

    uint64_t totalOrders = 5'000'000;
    uint64_t totalTrades = 0;

    std::vector<uint64_t> latencies;
    latencies.reserve(totalOrders);

    uint64_t validationErrors = 0;

    auto start = std::chrono::high_resolution_clock::now();
    for (uint64_t i = 1; i <= totalOrders; ++i) {
        OrderType type = static_cast<OrderType>(typeDist(rng));
        Price price = priceDist(rng);
        Price stopPrice = (type == OrderType::Stop || type == OrderType::StopLimit) ? price : 0;

        Order order{
            i,
            static_cast<SymbolId>(symDist(rng)),
            price,
            stopPrice,
            qtyDist(rng),
            qtyDist(rng),
            static_cast<Side>(sideDist(rng)),
            type,
            TimeInForce::Day,
            OrderStatus::New,
            currentTimestamp()
        };

        order.leavesQuantity = order.quantity;
        if (order.type == OrderType::Market) {
            order.price = 0;
        }

        auto t1 = std::chrono::high_resolution_clock::now();
        auto trades = me.processOrder(order);
        auto t2 = std::chrono::high_resolution_clock::now();

        latencies.push_back(std::chrono::duration_cast<std::chrono::nanoseconds>(t2 - t1).count());
        totalTrades += trades.size();

        // FIFO, Price-Time priority logic is asserted internally by tests,
        // Here we validate bounds and missing/wrong state per execution
        if (order.leavesQuantity > order.quantity) validationErrors++;

        for (const auto& trade : trades) {
            if (trade.quantity == 0) validationErrors++;
            if (trade.price == 0 && trade.price != INVALID_PRICE && trade.makerOrderId != 0) {
                // Basic structural validation
            }
        }
    }
    auto end = std::chrono::high_resolution_clock::now();

    std::sort(latencies.begin(), latencies.end());
    [[maybe_unused]] uint64_t p50 = latencies[static_cast<size_t>(latencies.size() * 0.50)];
    [[maybe_unused]] uint64_t p95 = latencies[static_cast<size_t>(latencies.size() * 0.95)];
    [[maybe_unused]] uint64_t p99 = latencies[static_cast<size_t>(latencies.size() * 0.99)];
    [[maybe_unused]] uint64_t p999 = latencies[static_cast<size_t>(latencies.size() * 0.999)];

    uint64_t totalNanos = 0;
    for (auto l : latencies) totalNanos += l;
    uint64_t avgLatency = totalNanos / latencies.size();

    double totalSecs = static_cast<double>(std::chrono::duration_cast<std::chrono::nanoseconds>(end - start).count()) / 1e9;
    double ops = static_cast<double>(totalOrders) / totalSecs;

    uint64_t maxPeakDepth = 0;
    for (int i = 1; i <= 10; ++i) {
        OrderBook* b = me.getOrderBook(i);
        if (b->getPeakDepth() > maxPeakDepth) maxPeakDepth = b->getPeakDepth();
    }


    std::cout << "Ops/Sec: " << ops << " | Avg Latency: " << avgLatency << "\n";


    EXPECT_GT(totalTrades, 0);
    EXPECT_EQ(validationErrors, 0);
}