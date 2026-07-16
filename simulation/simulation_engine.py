"""Simulation engine for QuantX HFT Simulator.

Orchestrates the full stack: Exchange + matching engines, strategy
agents, market data generator, risk engine, execution handler, and
analytics. Drives tick-by-tick simulation and produces a performance
report at the end.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from decimal import Decimal
from typing import cast

from analytics.analytics_engine import AnalyticsEngine, PerformanceReport
from config.config_loader import SimulationConfig, StrategyConfig
from exchange.core.exchange import Exchange, SymbolConfig
from exchange.domain.models.account import Account
from exchange.domain.models.enums import OrderSide
from exchange.domain.models.order import Order
from exchange.domain.models.trade import Trade
from execution.execution_handler import ExecutionHandler
from marketdata.market_data_generator import MarketDataGenerator
from risk.risk_engine import RiskAlert, RiskEngine, RiskLimits
from strategies.base_strategy import BaseStrategy, StrategyContext


def _build_strategy(cfg: StrategyConfig, symbol: str, account_id: str) -> BaseStrategy:
    from strategies.arbitrage import ArbitrageStrategy
    from strategies.market_maker import (
        AdaptiveSpreadMarketMaker,
        InventoryMarketMaker,
        MarketMaker,
    )
    from strategies.mean_reversion import MeanReversionStrategy
    from strategies.momentum import MomentumStrategy
    from strategies.random_trader import RandomTrader
    from strategies.vwap_twap import TWAPStrategy, VWAPStrategy

    mapping = {
        "random": RandomTrader,
        "momentum": MomentumStrategy,
        "mean_reversion": MeanReversionStrategy,
        "vwap": VWAPStrategy,
        "twap": TWAPStrategy,
        "market_maker": MarketMaker,
        "inventory_market_maker": InventoryMarketMaker,
        "adaptive_spread_market_maker": AdaptiveSpreadMarketMaker,
        "arbitrage": ArbitrageStrategy,
    }
    cls = mapping.get(cfg.type)
    if cls is None:
        raise ValueError(f"Unknown strategy type: {cfg.type}")
    return cast(BaseStrategy, cls(symbol, account_id, **cfg.params))


@dataclass
class SimulationResult:
    """Outcome of a simulation run."""

    trades: int = 0
    orders_submitted: int = 0
    report: PerformanceReport | None = None
    errors: list[str] = field(default_factory=list)


class SimulationEngine:
    """End-to-end discrete-event simulation driver."""

    def __init__(self, config: SimulationConfig | None = None) -> None:
        self.config = config or SimulationConfig()
        self.exchange = Exchange()
        self.risk = RiskEngine()
        self.accounts: dict[str, Account] = {}
        self.market_data: dict[str, MarketDataGenerator] = {}
        self.strategies: list[BaseStrategy] = []
        self.execution = ExecutionHandler(self.accounts)
        self.analytics = AnalyticsEngine()
        self._lock = threading.RLock()
        self._wire()

    def _wire(self) -> None:
        # Exchange -> trade dispatch
        def _on_trade(trade: Trade) -> None:
            executions = self.execution.apply_trade(trade)
            for exec_rec in executions:
                self.risk.apply_execution(exec_rec)
            md = self.market_data.get(trade.symbol)
            if md:
                md.on_trade(trade)

        self.exchange._on_trade = _on_trade

        # Risk alerts
        def _on_alert(alert: RiskAlert) -> None:
            pass  # hook for logging/monitoring

        self.risk._on_alert = _on_alert

    def setup(self) -> None:
        """Register assets, accounts, risk limits, and strategies."""
        for asset in self.config.assets:
            self.exchange.add_symbol(
                SymbolConfig(
                    symbol=asset.symbol,
                    tick_size=asset.tick_size,
                    fee_rate=asset.fee_rate,
                    min_order_size=asset.min_order_size,
                    price_precision=asset.price_precision,
                    maker_rebate=asset.maker_rebate,
                    circuit_breaker_pct=asset.circuit_breaker_pct,
                )
            )
            self.market_data[asset.symbol] = MarketDataGenerator(asset.symbol)

        for rc in self.config.risk:
            self.accounts.setdefault(
                rc.account_id, Account(account_id=rc.account_id, cash_balance=Decimal("1_000_000"))
            )
            self.risk.register_account(rc.account_id, Decimal("1_000_000"))
            self.risk.set_limits(
                RiskLimits(
                    account_id=rc.account_id,
                    max_position=rc.max_position,
                    max_gross_exposure=rc.max_gross_exposure,
                    max_leverage=rc.max_leverage,
                    max_daily_loss=rc.max_daily_loss,
                    max_order_size=rc.max_order_size,
                    liquidation_threshold=rc.liquidation_threshold,
                )
            )

        for sc in self.config.strategies:
            if not sc.enabled:
                continue
            self.accounts.setdefault(
                sc.account_id, Account(account_id=sc.account_id, cash_balance=Decimal("1_000_000"))
            )
            self.strategies.append(_build_strategy(sc, sc.symbol, sc.account_id))

        self.exchange.open_market()

    def _context(self, symbol: str, strategy: BaseStrategy) -> StrategyContext:
        eng = self.exchange.get_engine(symbol)
        md = self.market_data.get(symbol)
        book = eng.book if eng else None
        acct = self.accounts.get(strategy.account_id)
        inv = Decimal("0")
        if acct and symbol in acct.positions:
            inv = acct.positions[symbol].quantity
        return StrategyContext(
            symbol=symbol,
            best_bid=book.best_bid_price if book else None,
            best_ask=book.best_ask_price if book else None,
            mid_price=book.mid_price if book else None,
            spread=book.spread if book else None,
            last_price=book.mid_price if book else None,
            inventory=inv,
            cash=acct.cash_balance if acct else Decimal("0"),
            market_data=md,
            risk_state=None,
        )

    def run(
        self, ticks: int = 1000, on_tick: Callable[[int], None] | None = None
    ) -> SimulationResult:
        """Run the simulation for a fixed number of ticks."""
        result = SimulationResult()
        for t in range(ticks):
            with self._lock:
                for strat in self.strategies:
                    ctx = self._context(strat.symbol, strat)
                    orders = strat.on_tick(ctx)
                    for order in orders:
                        # Risk pre-check
                        errors = self.risk.check_order(order)
                        if errors:
                            result.errors.extend(errors)
                            continue
                        trades = self.exchange.submit_order(order)
                        result.orders_submitted += 1
                        result.trades += len(trades)
            if on_tick:
                on_tick(t)

        # Build report
        pnl_by_account: dict[str, Decimal] = {}
        for acc_id, acct in self.accounts.items():
            pnl_by_account[acc_id] = acct.unrealized_pnl + acct.realized_pnl
        total_pnl = sum(pnl_by_account.values(), Decimal("0"))
        result.report = self.analytics.full_report(
            pnl_series=[total_pnl],
            trades=[],
            latencies_us=[250.0],
        )
        return result

    def benchmark(self, orders: int = 100_000) -> dict[str, object]:
        """Micro-benchmark: submit market orders against a seeded book."""
        symbol = self.config.assets[0].symbol if self.config.assets else "AAPL"
        eng = self.exchange.get_engine(symbol)
        if eng is None:
            self.exchange.add_symbol(SymbolConfig(symbol))
            eng = self.exchange.get_engine(symbol)
        assert eng is not None
        # Seed resting liquidity
        for i in range(1000):
            eng.submit(
                Order.create_limit(
                    symbol,
                    OrderSide.SELL,
                    Decimal("10"),
                    Decimal("100.00") + Decimal(str(i)) * Decimal("0.01"),
                    f"seed-{i}",
                )
            )
        import time

        start = time.perf_counter()
        count = 0
        for i in range(orders):
            trades = eng.submit(Order.create_market(symbol, OrderSide.BUY, Decimal("1"), f"b{i}"))
            count += len(trades)
        elapsed = time.perf_counter() - start
        return {
            "orders": orders,
            "trades": count,
            "elapsed_sec": elapsed,
            "orders_per_sec": orders / elapsed if elapsed else 0,
        }
