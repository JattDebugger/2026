"""Portfolio domain model for QuantX HFT Simulator."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

from pydantic import BaseModel, Field

from exchange.domain.models.account import Account
from exchange.domain.models.position import Position


class Portfolio(BaseModel):
    """Aggregated view across multiple accounts.

    Attributes:
        portfolio_id: Unique portfolio identifier.
        name: Portfolio name.
        accounts: Map of account_id to Account.
        base_currency: Base currency for valuation.
        created_at: Portfolio creation time (UTC).
    """

    model_config = {"frozen": False}

    portfolio_id: str = Field(default_factory=lambda: str(uuid4()))
    name: str = Field(default="")
    accounts: dict[str, Account] = Field(default_factory=dict)
    base_currency: str = Field(default="USD")
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @property
    def total_equity(self) -> Decimal:
        """Sum of equity across all accounts."""
        return sum((a.equity for a in self.accounts.values()), Decimal("0"))

    @property
    def total_unrealized_pnl(self) -> Decimal:
        """Sum of unrealized PnL across all accounts."""
        return sum((a.unrealized_pnl for a in self.accounts.values()), Decimal("0"))

    @property
    def total_realized_pnl(self) -> Decimal:
        """Sum of realized PnL across all accounts."""
        return sum((a.realized_pnl for a in self.accounts.values()), Decimal("0"))

    @property
    def aggregate_positions(self) -> dict[str, Position]:
        """Combined positions across all accounts by symbol."""
        agg: dict[str, Position] = {}
        for acct in self.accounts.values():
            for sym, pos in acct.positions.items():
                if sym not in agg:
                    agg[sym] = Position(symbol=sym)
                agg[sym].quantity += pos.quantity
                # Weighted average price
                if agg[sym].quantity != 0:
                    agg[sym].avg_price = (
                        agg[sym].avg_price * (agg[sym].quantity - pos.quantity)
                        + pos.avg_price * pos.quantity
                    ) / agg[sym].quantity
                agg[sym].realized_pnl += pos.realized_pnl
                agg[sym].market_price = pos.market_price
        return agg

    def add_account(self, account: Account) -> None:
        """Register an account in the portfolio."""
        self.accounts[account.account_id] = account

    def to_dict(self) -> dict[str, object]:
        """Serialize portfolio to dictionary."""
        return self.model_dump(mode="json")
