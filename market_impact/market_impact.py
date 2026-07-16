"""Market impact models for QuantX HFT Simulator.

Implements slippage, temporary and permanent price impact, liquidity
consumption curves, and the Almgren-Chriss optimal execution framework.
Used by the execution/analytics layers to estimate and model the cost of
trading.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal


@dataclass
class ImpactParams:
    """Parameters for market impact models."""

    permanent_impact: Decimal = Decimal("0.1")  # per unit volume (eta)
    temporary_impact: Decimal = Decimal("0.2")  # per unit rate (gamma)
    volatility: Decimal = Decimal("0.02")
    risk_aversion: Decimal = Decimal("1.0")
    adv: Decimal = Decimal("1_000_000")  # average daily volume


class MarketImpact:
    """Static and dynamic market impact estimators."""

    @staticmethod
    def slippage(
        arrival_price: Decimal,
        exec_price: Decimal,
        quantity: Decimal,
    ) -> Decimal:
        """Slippage in currency terms (signed by trade direction)."""
        return (exec_price - arrival_price) * quantity

    @staticmethod
    def temporary_impact(
        params: ImpactParams,
        quantity: Decimal,
        time_horizon: Decimal,
    ) -> Decimal:
        """Temporary impact from execution rate (Almgren-Chriss gamma)."""
        if time_horizon <= 0:
            return Decimal("0")
        rate = quantity / time_horizon
        return params.temporary_impact * rate

    @staticmethod
    def permanent_impact(
        params: ImpactParams,
        quantity: Decimal,
        adv: Decimal,
    ) -> Decimal:
        """Permanent impact from participated volume (Almgren-Chriss eta)."""
        if adv <= 0:
            return Decimal("0")
        participation = quantity / adv
        return params.permanent_impact * participation

    @staticmethod
    def liquidity_consumption_curve(
        depth_levels: list[tuple[Decimal, Decimal]],
        order_quantity: Decimal,
    ) -> Decimal:
        """Average execution price walking the book for a market order.

        Args:
            depth_levels: List of (price, cumulative_volume) ascending for buys.
            order_quantity: Quantity to execute.

        Returns:
            Volume-weighted average price paid.
        """
        remaining = order_quantity
        total_cost = Decimal("0")
        for price, cum_vol in depth_levels:
            avail = cum_vol if remaining == order_quantity else cum_vol
            take = min(remaining, avail)
            total_cost += price * take
            remaining -= take
            if remaining <= 0:
                break
        if order_quantity == 0:
            return Decimal("0")
        return total_cost / order_quantity


class AlmgrenChriss:
    """Almgren-Chriss optimal execution schedule.

    Computes the optimal trading trajectory that balances execution
    cost (permanent + temporary impact) against timing risk (volatility
    exposure). For a parent order Q over horizon T, the optimal share
    position over time follows an exponential decay.
    """

    def __init__(self, params: ImpactParams) -> None:
        self.params = params

    def optimal_schedule(
        self, quantity: Decimal, horizon: Decimal, n_steps: int = 10
    ) -> list[Decimal]:
        """Return schedule of remaining inventory at each step (descending).

        Steps: n_steps+1 points including t=0 (full) and t=T (zero).
        """
        if horizon <= 0 or n_steps <= 0 or quantity <= 0:
            return [Decimal("0")]
        gamma = self.params.temporary_impact
        # Characteristic decay rate (simplified closed form)
        # kappa = sqrt(risk_aversion * volatility^2 / gamma)
        var = self.params.volatility**2
        kappa = (self.params.risk_aversion * var / gamma).sqrt()
        schedule: list[Decimal] = []
        dt = horizon / Decimal(str(n_steps))
        for i in range(n_steps + 1):
            t = Decimal(str(i)) * dt
            # Remaining inventory: Q * (sinh(k*(T-t)) / sinh(k*T))
            if kappa == 0:
                remaining = quantity * (Decimal("1") - t / horizon)
            else:
                num = _sinh(kappa * (horizon - t))
                den = _sinh(kappa * horizon)
                remaining = quantity * (num / den) if den != 0 else Decimal("0")
            schedule.append(max(Decimal("0"), remaining))
        return schedule

    def expected_cost(self, quantity: Decimal, horizon: Decimal) -> Decimal:
        """Expected implementation shortfall for the optimal schedule."""
        eta = self.params.permanent_impact
        # Permanent cost: 0.5 * eta * Q^2 / ADV (simplified)
        perm = eta * (quantity**2) / (2 * self.params.adv)
        # Temporary cost component (rough bound)
        temp = self.params.temporary_impact * (quantity**2) / (2 * max(horizon, Decimal("1")))
        return perm + temp


def _sinh(x: Decimal) -> Decimal:
    """Hyperbolic sine via series (avoids numpy dependency here)."""
    # Use a small series expansion; adequate for small kappa*T
    x2 = x * x
    result = x + x * x2 / Decimal("6") + x * x2 * x2 / Decimal("120")
    return result
