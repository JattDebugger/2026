#include "risk_engine.h"
#include <cmath>

namespace QuantSim {

void PositionManager::updatePosition(SymbolId symbol, Side side, Quantity quantity, Price price) {
    auto& pos = positions[symbol];

    int64_t qtyChange = (side == Side::Buy) ? static_cast<int64_t>(quantity) : -static_cast<int64_t>(quantity);
    int64_t newNetQty = pos.netQuantity + qtyChange;

    if (pos.netQuantity == 0) {
        pos.averagePrice = static_cast<double>(price);
    } else if ((pos.netQuantity > 0 && qtyChange > 0) || (pos.netQuantity < 0 && qtyChange < 0)) {
        double totalCost = (static_cast<double>(std::abs(pos.netQuantity)) * pos.averagePrice) + (static_cast<double>(quantity) * static_cast<double>(price));
        pos.averagePrice = totalCost / static_cast<double>(std::abs(newNetQty));
    } else {
        Quantity closedQty = std::min(quantity, static_cast<Quantity>(std::abs(pos.netQuantity)));
        double pnlPerShare = (side == Side::Sell) ? (static_cast<double>(price) - pos.averagePrice) : (pos.averagePrice - static_cast<double>(price));
        pos.realizedPnl += static_cast<double>(closedQty) * pnlPerShare;

        if (std::abs(newNetQty) == 0) {
            pos.averagePrice = 0.0;
        } else if ((pos.netQuantity > 0 && newNetQty < 0) || (pos.netQuantity < 0 && newNetQty > 0)) {
            pos.averagePrice = static_cast<double>(price);
        }
    }

    pos.netQuantity = newNetQty;
}

int64_t PositionManager::getPosition(SymbolId symbol) const {
    auto it = positions.find(symbol);
    return it != positions.end() ? it->second.netQuantity : 0;
}

double PositionManager::getRealizedPnl(SymbolId symbol) const {
    auto it = positions.find(symbol);
    return it != positions.end() ? it->second.realizedPnl : 0.0;
}

void PortfolioManager::onTrade(const Trade& trade, Side executionSide) {
    double tradeValue = static_cast<double>(trade.quantity) * static_cast<double>(trade.price);
    if (executionSide == Side::Buy) {
        cash -= tradeValue;
    } else {
        cash += tradeValue;
    }
    posManager.updatePosition(trade.symbol, executionSide, trade.quantity, trade.price);
}

RiskEngine::RiskEngine(PortfolioManager* pm) : portfolio(pm) {}

bool RiskEngine::checkOrder(const Order& order) {
    if (order.quantity > maxOrderSize) return false;

    auto it = maxPositionSize.find(order.symbol);
    if (it != maxPositionSize.end()) {
        int64_t currentPos = portfolio->getPositionManager().getPosition(order.symbol);
        int64_t newPos = currentPos + ((order.side == Side::Buy) ? static_cast<int64_t>(order.quantity) : -static_cast<int64_t>(order.quantity));
        if (std::abs(newPos) > static_cast<int64_t>(it->second)) {
            return false;
        }
    }
    return true;
}

} // namespace QuantSim
