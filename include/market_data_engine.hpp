#pragma once

#include "types.hpp"
#include <vector>
#include <functional>

namespace quant {

struct TopOfBook {
    SymbolId symbol;
    std::optional<Price> best_bid;
    std::optional<Price> best_ask;
    uint64_t timestamp;
};

struct Trade {
    SymbolId symbol;
    Price price;
    Quantity quantity;
    uint64_t timestamp;
};

class MarketDataEngine {
public:
    using TopOfBookCallback = std::function<void(const TopOfBook&)>;
    using TradeCallback = std::function<void(const Trade&)>;

    void subscribe_tob(TopOfBookCallback callback);
    void subscribe_trades(TradeCallback callback);

    void publish_tob(const TopOfBook& tob);
    void publish_trade(const Trade& trade);

private:
    std::vector<TopOfBookCallback> tob_callbacks_;
    std::vector<TradeCallback> trade_callbacks_;
};

} // namespace quant
