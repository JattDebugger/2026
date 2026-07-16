#pragma once
#include "types.h"
#include <vector>
#include <functional>
#include <unordered_map>

namespace QuantSim {
struct MarketUpdate {
    SymbolId symbol;
    Price bestBid;
    Price bestAsk;
    Price lastTradePrice;
    Quantity lastTradeQuantity;
    Timestamp timestamp;
};

class MarketDataEngine {
public:
    using MarketDataCallback = std::function<void(const MarketUpdate&)>;
    void subscribe(SymbolId symbol, MarketDataCallback cb);
    void publish(const MarketUpdate& update);

private:
    std::unordered_map<SymbolId, std::vector<MarketDataCallback>> subscribers;
};
}
