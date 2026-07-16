#include "backtesting_engine.hpp"

namespace quant {

void BacktestingEngine::add_strategy(std::shared_ptr<Strategy> strategy) {
    strategies_.push_back(strategy);

    // Subscribe to market data
    md_engine_.subscribe_tob([this](const TopOfBook& tob) {
        for (auto& s : strategies_) {
            s->on_market_data_tob(tob);
        }
    });

    md_engine_.subscribe_trades([this](const Trade& trade) {
        for (auto& s : strategies_) {
            s->on_trade(trade);
        }
    });
}

void BacktestingEngine::send_order(Order order) {
    auto book_ptr = engine_.get_order_book(order.symbol);
    std::optional<Price> ref_price = std::nullopt;

    if (book_ptr) {
        auto best_bid = book_ptr->get_best_bid();
        auto best_ask = book_ptr->get_best_ask();
        if (best_bid.has_value() && best_ask.has_value()) {
            ref_price = Price{(best_bid->value + best_ask->value) / 2};
        } else if (best_bid.has_value()) {
            ref_price = best_bid;
        } else if (best_ask.has_value()) {
            ref_price = best_ask;
        }
    }

    if (risk_engine_.validate_order(order, ref_price)) {
        engine_.process_order(order);
        process_fills(order.id);
    }
}

void BacktestingEngine::feed_market_data(const TopOfBook& tob) {
    md_engine_.publish_tob(tob);
}

void BacktestingEngine::feed_market_data(const Trade& trade) {
    md_engine_.publish_trade(trade);
}

void BacktestingEngine::process_fills(OrderId strategy_order_id) {
    for (const auto& fill : engine_.get_fills()) {
        // Since matching generates fills for both sides of the trade,
        // only process fills belonging to the order we just sent from the strategy.
        if (fill.order_id == strategy_order_id) {
            // Update risk engine positions
            risk_engine_.update_position(fill.symbol, fill.side, fill.quantity);

            // Update portfolio
            portfolio_.on_fill(fill.symbol, fill.side, fill.price, fill.quantity);

            // Notify strategies
            for (auto& s : strategies_) {
                s->on_fill(fill);
            }
        }
    }
    engine_.clear_fills();
}

} // namespace quant
