#include <benchmark/benchmark.h>
#include "matching_engine.h"
#include <random>

using namespace QuantSim;

static void BM_MatchingEngineThroughput(benchmark::State& state) {
    MatchingEngine me;

    std::mt19937_64 rng(42);
    std::uniform_int_distribution<int> sideDist(0, 1);
    std::uniform_int_distribution<Price> priceDist(90, 110);
    std::uniform_int_distribution<Quantity> qtyDist(1, 100);

    std::vector<Order> preGeneratedOrders;
    preGeneratedOrders.reserve(state.range(0));

    for (int i = 0; i < state.range(0); ++i) {
        Order order{
            static_cast<OrderId>(i+1),
            1, // Symbol 1
            priceDist(rng),
            0,
            qtyDist(rng),
            0,
            static_cast<Side>(sideDist(rng)),
            OrderType::Limit,
            TimeInForce::Day,
            OrderStatus::New,
            currentTimestamp()
        };
        order.leavesQuantity = order.quantity;
        preGeneratedOrders.push_back(order);
    }

    for (auto _ : state) {
        state.PauseTiming();
        MatchingEngine testMe; // Fresh engine per iteration
        std::vector<Trade> outTrades;
        outTrades.reserve(10);
        state.ResumeTiming();

        for (auto& order : preGeneratedOrders) {
            Order o = order;
            benchmark::DoNotOptimize(testMe.processOrder(o));
        }
    }

    state.SetItemsProcessed(state.iterations() * state.range(0));
}

BENCHMARK(BM_MatchingEngineThroughput)->Arg(100000)->Unit(benchmark::kMillisecond);
BENCHMARK_MAIN();
