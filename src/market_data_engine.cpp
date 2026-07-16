#include "market_data_engine.hpp"

namespace quant {

void MarketDataEngine::subscribe_tob(TopOfBookCallback callback) {
    if (callback) {
        tob_callbacks_.push_back(std::move(callback));
    }
}

void MarketDataEngine::subscribe_trades(TradeCallback callback) {
    if (callback) {
        trade_callbacks_.push_back(std::move(callback));
    }
}

void MarketDataEngine::publish_tob(const TopOfBook& tob) {
    for (auto& cb : tob_callbacks_) {
        cb(tob);
    }
}

void MarketDataEngine::publish_trade(const Trade& trade) {
    for (auto& cb : trade_callbacks_) {
        cb(trade);
    }
}

} // namespace quant
