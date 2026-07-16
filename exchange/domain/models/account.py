"""Account domain model for QuantX HFT Simulator."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

from pydantic import BaseModel, Field

from exchange.domain.models.position import Position


class Account(BaseModel):
    """Trading account with balances and positions.

    Attributes:
        account_id: Unique account identifier.
        name: Human-readable account name.
        cash_balance: Available cash (base currency).
        positions: Map of symbol to Position.
        created_at: Account creation timestamp (UTC).
        initial_balance: Starting cash balance.
    """

    model_config = {"frozen": False}

    account_id: str = Field(default_factory=lambda: str(uuid4()))
    name: str = Field(default="")
    cash_balance: Decimal = Field(default=Decimal("0"))
    positions: dict[str, Position] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    initial_balance: Decimal = Field(default=Decimal("0"))

    @property
    def equity(self) -> Decimal:
        """Total account equity (cash + position market value)."""
        total = self.cash_balance
        for pos in self.positions.values():
            total += pos.market_value
        return total

    @property
    def unrealized_pnl(self) -> Decimal:
        """Total unrealized PnL across positions."""
        return sum((p.unrealized_pnl for p in self.positions.values()), Decimal("0"))

    @property
    def realized_pnl(self) -> Decimal:
        """Total realized PnL across positions."""
        return sum((p.realized_pnl for p in self.positions.values()), Decimal("0"))

    def get_position(self, symbol: str) -> Position:
        """Return position for symbol, creating if absent."""
        if symbol not in self.positions:
            self.positions[symbol] = Position(symbol=symbol)
        return self.positions[symbol]

    def to_dict(self) -> dict[str, object]:
        """Serialize account to dictionary."""
        return self.model_dump(mode="json")
