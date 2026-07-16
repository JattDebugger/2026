"""Execution domain model for QuantX HFT Simulator."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

from pydantic import BaseModel, Field

from exchange.domain.models.enums import OrderSide


class Execution(BaseModel):
    """Immutable record of a single fill against an order.

    Attributes:
        execution_id: Unique execution identifier.
        order_id: Parent order identifier.
        symbol: Trading symbol.
        side: Execution side.
        price: Fill price.
        quantity: Filled quantity for this execution.
        fee: Exchange fee applied.
        account_id: Account that received the fill.
        timestamp: Execution time (UTC).
        trade_id: Associated trade identifier.
        liquidity_flag: 'maker' or 'taker'.
    """

    model_config = {"frozen": True}

    execution_id: str = Field(default_factory=lambda: str(uuid4()))
    order_id: str
    symbol: str
    side: OrderSide
    price: Decimal = Field(..., gt=0)
    quantity: Decimal = Field(..., gt=0)
    fee: Decimal = Field(default=Decimal("0"))
    account_id: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    trade_id: str
    liquidity_flag: str = Field(default="taker")

    @property
    def signed_quantity(self) -> Decimal:
        """Quantity signed by side (negative for sells)."""
        return -self.quantity if self.side == OrderSide.SELL else self.quantity

    @property
    def notional(self) -> Decimal:
        """Execution value."""
        return self.price * self.quantity

    def to_dict(self) -> dict[str, object]:
        """Serialize execution to dictionary."""
        return self.model_dump(mode="json")
