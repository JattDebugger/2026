"""Risk engine for QuantX HFT Simulator.

Tracks inventory, PnL, exposure, margin, and leverage per account.
Enforces position limits, daily loss limits, and liquidation rules.
Emits risk alerts when thresholds are breached.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from enum import StrEnum

from exchange.domain.models.execution import Execution
from exchange.domain.models.order import Order
from exchange.domain.models.position import Position


class RiskAlertSeverity(StrEnum):
    """Severity levels for risk alerts."""

    INFO = "INFO"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"
    LIQUIDATION = "LIQUIDATION"


@dataclass
class RiskAlert:
    """A risk threshold breach notification."""

    account_id: str
    symbol: str | None
    severity: RiskAlertSeverity
    message: str
    timestamp: datetime = field(default_factory=lambda: datetime.now(UTC))
    metadata: dict[str, object] = field(default_factory=dict)


@dataclass
class RiskLimits:
    """Per-account risk limits."""

    account_id: str
    max_position: Decimal = Decimal("100000")
    max_gross_exposure: Decimal = Decimal("1_000_000")
    max_leverage: Decimal = Decimal("4")
    max_daily_loss: Decimal = Decimal("50000")
    max_order_size: Decimal = Decimal("50000")
    liquidation_threshold: Decimal = Decimal("0.8")  # 80% of margin used


class RiskEngine:
    """Stateful risk monitor and gatekeeper."""

    def __init__(
        self,
        on_alert: Callable[[RiskAlert], None] | None = None,
    ) -> None:
        self._limits: dict[str, RiskLimits] = {}
        self._positions: dict[str, dict[str, Position]] = {}
        self._realized_pnl: dict[str, Decimal] = {}
        self._daily_pnl: dict[str, Decimal] = {}
        self._initial_margin: dict[str, Decimal] = {}
        self._on_alert = on_alert
        self._lock = threading.RLock()

    # ------------------------------------------------------------------ #
    # Configuration
    # ------------------------------------------------------------------ #
    def set_limits(self, limits: RiskLimits) -> None:
        """Register risk limits for an account."""
        with self._lock:
            self._limits[limits.account_id] = limits
            self._positions.setdefault(limits.account_id, {})
            self._realized_pnl.setdefault(limits.account_id, Decimal("0"))
            self._daily_pnl.setdefault(limits.account_id, Decimal("0"))

    def register_account(self, account_id: str, initial_margin: Decimal) -> None:
        """Register an account with starting margin."""
        with self._lock:
            self._initial_margin[account_id] = initial_margin
            self._positions.setdefault(account_id, {})
            self._realized_pnl.setdefault(account_id, Decimal("0"))
            self._daily_pnl.setdefault(account_id, Decimal("0"))

    # ------------------------------------------------------------------ #
    # Pre-trade checks
    # ------------------------------------------------------------------ #
    def check_order(self, order: Order) -> list[str]:
        """Validate an order against risk limits. Returns error list."""
        errors: list[str] = []
        limits = self._limits.get(order.account_id)
        if limits is None:
            errors.append(f"No risk limits for account {order.account_id}")
            return errors

        if order.quantity > limits.max_order_size:
            errors.append(f"Order size {order.quantity} exceeds max {limits.max_order_size}")

        # Projected position check
        with self._lock:
            positions = self._positions.get(order.account_id, {})
            current = positions.get(order.symbol)
            current_qty = current.quantity if current else Decimal("0")
            signed = order.quantity if order.side.value == "BUY" else -order.quantity
            projected = current_qty + signed
            if abs(projected) > limits.max_position:
                errors.append(f"Projected position {projected} exceeds max {limits.max_position}")
        return errors

    # ------------------------------------------------------------------ #
    # Post-trade updates
    # ------------------------------------------------------------------ #
    def apply_execution(self, execution: Execution) -> None:
        """Update position and PnL state from an execution."""
        with self._lock:
            positions = self._positions.setdefault(execution.account_id, {})
            pos = positions.get(execution.symbol)
            prev_realized = pos.realized_pnl if pos else Decimal("0")
            if pos is None:
                pos = Position(symbol=execution.symbol)
                positions[execution.symbol] = pos
            pos.apply_fill(execution.side.value, execution.quantity, execution.price)
            # Accumulate only the delta in realized PnL for this fill
            delta = pos.realized_pnl - prev_realized
            self._daily_pnl[execution.account_id] = (
                self._daily_pnl.get(execution.account_id, Decimal("0")) + delta
            )
            self._check_limits(execution.account_id, execution.symbol)

    # ------------------------------------------------------------------ #
    # Metrics
    # ------------------------------------------------------------------ #
    def inventory(self, account_id: str, symbol: str | None = None) -> Decimal:
        """Net inventory for an account (optionally per symbol)."""
        with self._lock:
            positions = self._positions.get(account_id, {})
            if symbol:
                pos = positions.get(symbol)
                return pos.quantity if pos else Decimal("0")
            return sum((p.quantity for p in positions.values()), Decimal("0"))

    def unrealized_pnl(self, account_id: str) -> Decimal:
        """Total unrealized PnL for an account."""
        with self._lock:
            positions = self._positions.get(account_id, {})
            return sum((p.unrealized_pnl for p in positions.values()), Decimal("0"))

    def gross_exposure(self, account_id: str) -> Decimal:
        """Sum of absolute position market values."""
        with self._lock:
            positions = self._positions.get(account_id, {})
            return sum((abs(p.market_value) for p in positions.values()), Decimal("0"))

    def leverage(self, account_id: str) -> Decimal:
        """Gross exposure / initial margin."""
        margin = self._initial_margin.get(account_id, Decimal("0"))
        if margin == 0:
            return Decimal("0")
        return self.gross_exposure(account_id) / margin

    def margin_used_pct(self, account_id: str) -> Decimal:
        """Fraction of margin consumed by gross exposure."""
        margin = self._initial_margin.get(account_id, Decimal("0"))
        if margin == 0:
            return Decimal("0")
        return self.gross_exposure(account_id) / margin

    # ------------------------------------------------------------------ #
    # Limit enforcement
    # ------------------------------------------------------------------ #
    def _check_limits(self, account_id: str, symbol: str | None) -> None:
        limits = self._limits.get(account_id)
        if limits is None:
            return
        # Daily loss
        if self._daily_pnl.get(account_id, Decimal("0")) <= -limits.max_daily_loss:
            self._alert(
                account_id,
                symbol,
                RiskAlertSeverity.CRITICAL,
                f"Daily loss limit breached: {self._daily_pnl[account_id]}",
            )
        # Exposure
        if self.gross_exposure(account_id) > limits.max_gross_exposure:
            self._alert(
                account_id,
                symbol,
                RiskAlertSeverity.WARNING,
                f"Gross exposure {self.gross_exposure(account_id)} exceeds limit",
            )
        # Leverage
        if self.leverage(account_id) > limits.max_leverage:
            self._alert(
                account_id,
                symbol,
                RiskAlertSeverity.WARNING,
                f"Leverage {self.leverage(account_id)} exceeds limit",
            )
        # Liquidation
        if self.margin_used_pct(account_id) >= limits.liquidation_threshold:
            self._alert(
                account_id,
                symbol,
                RiskAlertSeverity.LIQUIDATION,
                f"Margin usage {self.margin_used_pct(account_id)} triggers liquidation",
            )

    def _alert(
        self,
        account_id: str,
        symbol: str | None,
        severity: RiskAlertSeverity,
        message: str,
    ) -> None:
        if self._on_alert:
            self._on_alert(
                RiskAlert(
                    account_id=account_id,
                    symbol=symbol,
                    severity=severity,
                    message=message,
                )
            )

    def check_liquidation(self, account_id: str) -> bool:
        """Return True if account should be liquidated."""
        limits = self._limits.get(account_id)
        if limits is None:
            return False
        return self.margin_used_pct(account_id) >= limits.liquidation_threshold
