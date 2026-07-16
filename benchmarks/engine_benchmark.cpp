#include <benchmark/benchmark.h>
#include "MatchingEngine.hpp"
#include <random>

using namespace trading;

static void BM_OrderInsert(benchmark::State& state) {
    MatchingEngine engine;
    std::vector<Trade> trades;
    trades.reserve(100);

    OrderId id = 1;
    for (auto _ : state) {
        trades.clear();
        engine.process_order(id, Side::Buy, OrderType::Limit, 10, 100, id, trades);
        id++;
    }
}
BENCHMARK(BM_OrderInsert);

static void BM_OrderMatch(benchmark::State& state) {
    MatchingEngine engine;
    std::vector<Trade> trades;
    trades.reserve(100);

    OrderId id = 1;

    // Pre-populate some liquidity
    for (int i = 0; i < 1000; ++i) {
        engine.process_order(id, Side::Sell, OrderType::Limit, 100, 100, id, trades);
        id++;
    }

    for (auto _ : state) {
        trades.clear();
        engine.process_order(id, Side::Buy, OrderType::Market, 10, 0, id, trades);
        id++;

        state.PauseTiming();
        // Keep the book from emptying completely to maintain steady state
        if (id % 100 == 0) {
            engine.process_order(id, Side::Sell, OrderType::Limit, 1000, 100, id, trades);
            id++;
        }
        state.ResumeTiming();
    }
}
BENCHMARK(BM_OrderMatch);

static void BM_OrderCancel(benchmark::State& state) {
    MatchingEngine engine;
    std::vector<Trade> trades;
    trades.reserve(100);

    OrderId id = 1;
    for (auto _ : state) {
        state.PauseTiming();
        engine.process_order(id, Side::Buy, OrderType::Limit, 10, 100, id, trades);
        state.ResumeTiming();

        engine.cancel_order(id);

        state.PauseTiming();
        id++;
        state.ResumeTiming();
    }
}
BENCHMARK(BM_OrderCancel);

static void BM_SustainedThroughput(benchmark::State& state) {
    MatchingEngine engine;
    std::vector<Trade> trades;
    trades.reserve(100);

    std::mt19937 rng(42);
    std::uniform_int_distribution<int> side_dist(0, 1);
    std::uniform_int_distribution<Price> price_dist(95, 105);

    OrderId id = 1;

    for (auto _ : state) {
        trades.clear();
        Side side = static_cast<Side>(side_dist(rng));
        Price price = price_dist(rng);

        engine.process_order(id, side, OrderType::Limit, 10, price, id, trades);
        id++;
    }

    state.SetItemsProcessed(state.iterations());
}
BENCHMARK(BM_SustainedThroughput);
