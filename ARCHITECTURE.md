# Architecture Diagram
```mermaid
graph TD
    B[BacktestEngine] -->|Sends Orders| E[ExecutionSimulator]
    E -->|Checks Limits| R[RiskEngine]
    E -->|Routes Order| M[MatchingEngine]
    M -->|Updates| O[OrderBook]
    M -->|Generates| T[Trades]
    T -->|Updates| P[PortfolioManager]
    T -->|Publishes| MD[MarketDataEngine]
    MD -->|OnMarketUpdate| S[Strategy]
    E -->|OnExecutionReport| S
```
