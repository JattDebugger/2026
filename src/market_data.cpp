#include "market_data.h"

namespace QuantSim {

void MarketDataEngine::subscribe(SymbolId symbol, MarketDataCallback cb) {
    subscribers[symbol].push_back(std::move(cb));
}

void MarketDataEngine::publish(const MarketUpdate& update) {
    auto it = subscribers.find(update.symbol);
    if (it != subscribers.end()) {
        for (const auto& cb : it->second) {
            cb(update);
        }
    }
}

} // namespace QuantSim
