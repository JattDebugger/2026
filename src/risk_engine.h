#pragma once
#include "types.h"
#include <unordered_map>
#include <limits>

namespace QuantSim {

class PositionManager {
public:
    void updatePosition(SymbolId symbol, Side side, Quantity quantity, Price price);
    [[nodiscard]] int64_t getPosition(SymbolId symbol) const;
    [[nodiscard]] double getRealizedPnl(SymbolId symbol) const;

private:
    struct PositionInfo {
        int64_t netQuantity = 0;
        double averagePrice = 0.0;
        double realizedPnl = 0.0;
    };
    std::unordered_map<SymbolId, PositionInfo> positions;
};

class PortfolioManager {
public:
    explicit PortfolioManager(double initialCapital) : cash(initialCapital) {}
    void onTrade(const Trade& trade, Side executionSide);
    [[nodiscard]] double getCash() const noexcept { return cash; }
    PositionManager& getPositionManager() noexcept { return posManager; }

private:
    double cash;
    PositionManager posManager;
};

class RiskEngine {
public:
    explicit RiskEngine(PortfolioManager* pm);
    bool checkOrder(const Order& order);
    void setMaxOrderSize(Quantity size) { maxOrderSize = size; }
    void setMaxPositionSize(SymbolId symbol, Quantity size) { maxPositionSize[symbol] = size; }

private:
    PortfolioManager* portfolio;
    Quantity maxOrderSize = std::numeric_limits<Quantity>::max();
    std::unordered_map<SymbolId, Quantity> maxPositionSize;
};

} // namespace QuantSim
