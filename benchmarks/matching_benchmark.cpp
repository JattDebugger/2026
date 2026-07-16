#include <benchmark/benchmark.h>
#include "matching_engine.hpp"
#include <random>

using namespace quant;

static void BM_MatchingEngineLimitOrders(benchmark::State& state) {
    MatchingEngine engine;

    std::mt19937_64 rng(42);
    std::uniform_int_distribution<uint64_t> price_dist(90, 110);
    std::uniform_int_distribution<uint64_t> qty_dist(1, 100);
    std::uniform_int_distribution<int> side_dist(0, 1);

    uint64_t order_id = 1;

    for (auto _ : state) {
        Side side = side_dist(rng) == 0 ? Side::Buy : Side::Sell;
        Price price{static_cast<int64_t>(price_dist(rng))};
        Quantity qty{qty_dist(rng)};

        Order order(OrderId(order_id++), SymbolId(1), price, qty, side, OrderType::Limit);
        engine.process_order(order);
    }
}
BENCHMARK(BM_MatchingEngineLimitOrders);

BENCHMARK_MAIN();
