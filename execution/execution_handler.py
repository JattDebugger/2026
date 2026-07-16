"""Execution handling for QuantX HFT Simulator.

Bridges the matching engine and downstream consumers (risk, market
data, analytics, accounts). Applies executions to positions/PnL and
emits standardized events for the rest of the system.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal

from exchange.domain.models.account import Account
from exchange.domain.models.enums import OrderSide
from exchange.domain.models.execution import Execution
from exchange.domain.models.trade import Trade


@dataclass
class ExecutionReport:
    """Confirmation of an execution sent back to the strategy."""

    order_id: str
    symbol: str
    side: OrderSide
    price: Decimal
    quantity: Decimal
    remaining: Decimal
    status: str
    fee: Decimal
    timestamp: object = None


class ExecutionHandler:
    """Applies trade fills to accounts and dispatches reports."""

    def __init__(
        self,
        accounts: dict[str, Account] | None = None,
        on_report: Callable[[ExecutionReport], None] | None = None,
        on_execution: Callable[[Execution], None] | None = None,
    ) -> None:
        self.accounts: dict[str, Account] = accounts or {}
        self._on_report = on_report
        self._on_execution = on_execution
        self._lock = threading.RLock()

    def apply_trade(self, trade: Trade) -> list[Execution]:
        """Convert a Trade into two Executions and update both accounts."""
        executions: list[Execution] = []
        with self._lock:
            buy_acct = self.accounts.get(trade.buy_account_id)
            sell_acct = self.accounts.get(trade.sell_account_id)

            buy_exec = Execution(
                order_id=trade.buy_order_id,
                symbol=trade.symbol,
                side=OrderSide.BUY,
                price=trade.price,
                quantity=trade.quantity,
                account_id=trade.buy_account_id,
                trade_id=trade.trade_id,
                liquidity_flag="taker",
            )
            sell_exec = Execution(
                order_id=trade.sell_order_id,
                symbol=trade.symbol,
                side=OrderSide.SELL,
                price=trade.price,
                quantity=trade.quantity,
                account_id=trade.sell_account_id,
                trade_id=trade.trade_id,
                liquidity_flag="maker",
            )
            executions = [buy_exec, sell_exec]

            if buy_acct is not None:
                pos = buy_acct.get_position(trade.symbol)
                pos.apply_fill("BUY", trade.quantity, trade.price)
            if sell_acct is not None:
                pos = sell_acct.get_position(trade.symbol)
                pos.apply_fill("SELL", trade.quantity, trade.price)

        for ex in executions:
            if self._on_execution:
                self._on_execution(ex)
        return executions

    def make_report(
        self,
        order_id: str,
        symbol: str,
        side: OrderSide,
        price: Decimal,
        qty: Decimal,
        remaining: Decimal,
        status: str,
        fee: Decimal,
    ) -> ExecutionReport:
        """Build an ExecutionReport for a strategy."""
        report = ExecutionReport(
            order_id=order_id,
            symbol=symbol,
            side=side,
            price=price,
            quantity=qty,
            remaining=remaining,
            status=status,
            fee=fee,
        )
        if self._on_report:
            self._on_report(report)
        return report
