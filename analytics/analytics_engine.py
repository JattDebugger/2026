"""Analytics engine for QuantX HFT Simulator.

Computes trading performance and risk metrics: Sharpe, Sortino, Calmar,
drawdown, profit factor, win rate, expectancy, execution quality
(implementation shortfall), and latency/inventory/exposure/turnover
metrics. Pure functions over sequences of returns, PnL, and trade data.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

from exchange.domain.models.trade import Trade


def _to_float(x: Decimal) -> float:
    return float(x)


@dataclass
class PerformanceReport:
    """Aggregated performance metrics."""

    total_pnl: Decimal = Decimal("0")
    sharpe: float = 0.0
    sortino: float = 0.0
    calmar: float = 0.0
    max_drawdown: float = 0.0
    max_drawdown_pct: float = 0.0
    profit_factor: float = 0.0
    win_rate: float = 0.0
    expectancy: Decimal = Decimal("0")
    trades: int = 0
    turnover: Decimal = Decimal("0")
    avg_latency_us: float = 0.0


class AnalyticsEngine:
    """Stateless metrics calculator (Decimal in, float/Decimal out)."""

    @staticmethod
    def returns_from_pnl(pnl_series: Sequence[Decimal]) -> list[float]:
        """Convert cumulative PnL to period returns."""
        rets: list[float] = []
        prev = Decimal("0")
        for v in pnl_series:
            rets.append(_to_float(v - prev))
            prev = v
        return rets

    @staticmethod
    def sharpe_ratio(returns: Sequence[float], risk_free: float = 0.0) -> float:
        """Annualized Sharpe ratio (per-period; scale externally)."""
        if len(returns) < 2:
            return 0.0
        mean = sum(returns) / len(returns)
        var = sum((r - mean) ** 2 for r in returns) / (len(returns) - 1)
        std = var**0.5
        if std == 0:
            return 0.0
        return float((mean - risk_free) / std)

    @staticmethod
    def sortino_ratio(returns: Sequence[float], risk_free: float = 0.0) -> float:
        """Downside-risk-adjusted return."""
        if len(returns) < 2:
            return 0.0
        mean = sum(returns) / len(returns)
        downs = [min(0.0, r - risk_free) for r in returns]
        downside_var = sum(d**2 for d in downs) / len(returns)
        downside_std = downside_var**0.5
        if downside_std == 0:
            return 0.0
        return float((mean - risk_free) / downside_std)

    @staticmethod
    def max_drawdown(equity_curve: Sequence[float]) -> tuple[float, float]:
        """Return (max_dd, max_dd_pct) from an equity curve."""
        peak = float("-inf")
        max_dd = 0.0
        max_dd_pct = 0.0
        for v in equity_curve:
            if v > peak:
                peak = v
            if peak > 0:
                dd = peak - v
                dd_pct = dd / peak
                if dd > max_dd:
                    max_dd = dd
                if dd_pct > max_dd_pct:
                    max_dd_pct = dd_pct
        return (max_dd, max_dd_pct)

    @staticmethod
    def calmar_ratio(annual_return: float, max_dd_pct: float) -> float:
        """Calmar = annual return / max drawdown (as fraction)."""
        if max_dd_pct == 0:
            return 0.0
        return annual_return / max_dd_pct

    @staticmethod
    def profit_factor(pnls: Sequence[Decimal]) -> float:
        """Gross profit / gross loss."""
        gross_profit = sum((_to_float(p) for p in pnls if p > 0), 0.0)
        gross_loss = sum((_to_float(-p) for p in pnls if p < 0), 0.0)
        if gross_loss == 0:
            return float("inf") if gross_profit > 0 else 0.0
        return gross_profit / gross_loss

    @staticmethod
    def win_rate(pnls: Sequence[Decimal]) -> float:
        """Fraction of positive PnL entries."""
        if not pnls:
            return 0.0
        wins = sum((1 for p in pnls if p > 0), 0)
        return wins / len(pnls)

    @staticmethod
    def expectancy(pnls: Sequence[Decimal]) -> Decimal:
        """Average PnL per trade."""
        if not pnls:
            return Decimal("0")
        return sum(pnls, Decimal("0")) / Decimal(str(len(pnls)))

    @staticmethod
    def implementation_shortfall(
        arrival_price: Decimal,
        avg_fill_price: Decimal,
        quantity: Decimal,
        side: str,
    ) -> Decimal:
        """Cost of execution vs arrival (signed: positive = cost)."""
        direction = Decimal("1") if side == "BUY" else Decimal("-1")
        return direction * (avg_fill_price - arrival_price) * quantity

    @staticmethod
    def turnover(trades: Sequence[Trade]) -> Decimal:
        """Total notional traded."""
        return sum((t.notional for t in trades), Decimal("0"))

    @staticmethod
    def latency_stats(latencies_us: Sequence[float]) -> dict[str, float]:
        """Return latency percentiles and mean."""
        if not latencies_us:
            return {"mean": 0.0, "p50": 0.0, "p95": 0.0, "p99": 0.0, "max": 0.0}
        s = sorted(latencies_us)
        n = len(s)

        def pct(p: float) -> float:
            idx = min(n - 1, int(p * n))
            return s[idx]

        return {
            "mean": sum(s) / n,
            "p50": pct(0.5),
            "p95": pct(0.95),
            "p99": pct(0.99),
            "max": s[-1],
        }

    @staticmethod
    def inventory_turnover(positions: Sequence[Decimal], traded_volume: Decimal) -> Decimal:
        """Traded volume / average absolute inventory."""
        if not positions:
            return Decimal("0")
        avg_inv = sum((abs(p) for p in positions), Decimal("0")) / Decimal(str(len(positions)))
        if avg_inv == 0:
            return Decimal("0")
        return traded_volume / avg_inv

    def full_report(
        self,
        pnl_series: Sequence[Decimal],
        trades: Sequence[Trade],
        latencies_us: Sequence[float],
    ) -> PerformanceReport:
        """Assemble a complete performance report."""
        equity = [_to_float(p) for p in pnl_series]
        rets = self.returns_from_pnl(pnl_series)
        dd, dd_pct = self.max_drawdown(equity)
        annual_ret = rets[0] if rets else 0.0  # placeholder; scale externally
        return PerformanceReport(
            total_pnl=sum(pnl_series, Decimal("0")),
            sharpe=self.sharpe_ratio(rets),
            sortino=self.sortino_ratio(rets),
            calmar=self.calmar_ratio(annual_ret, dd_pct),
            max_drawdown=dd,
            max_drawdown_pct=dd_pct,
            profit_factor=self.profit_factor(pnl_series),
            win_rate=self.win_rate(pnl_series),
            expectancy=self.expectancy(pnl_series),
            trades=len(trades),
            turnover=self.turnover(trades),
            avg_latency_us=self.latency_stats(latencies_us).get("mean", 0.0),
        )
