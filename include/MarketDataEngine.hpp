#pragma once

#include "Types.hpp"
#include "LimitOrderBook.hpp" // for Trade struct
#include <vector>

namespace trading {

class MarketDataEngine {
public:
    MarketDataEngine() = default;

    // Simulate publishing market data to subscribers
    void publish_trade(const Trade& trade) noexcept {
        // In a real system, this would serialize the trade into a binary format (e.g., SBE or ITCH)
        // and push it to a lock-free queue or multicast socket.
        // For the simulator, we simply count them or log them if enabled.
        ++trades_published_;
        last_trade_price_ = trade.price;
    }

    void publish_bbo(Price best_bid, Quantity bid_size, Price best_ask, Quantity ask_size) noexcept {
        // Publish Top of Book (BBO) updates
        best_bid_ = best_bid;
        bid_size_ = bid_size;
        best_ask_ = best_ask;
        ask_size_ = ask_size;
        ++bbo_updates_;
    }

    [[nodiscard]] uint64_t get_trades_published() const noexcept { return trades_published_; }
    [[nodiscard]] uint64_t get_bbo_updates() const noexcept { return bbo_updates_; }

private:
    uint64_t trades_published_{0};
    uint64_t bbo_updates_{0};
    Price last_trade_price_{0};

    Price best_bid_{0};
    Quantity bid_size_{0};
    Price best_ask_{0};
    Quantity ask_size_{0};
};

} // namespace trading
