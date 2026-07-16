"""Trade domain model for QuantX HFT Simulator."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

from pydantic import BaseModel, Field

from exchange.domain.models.enums import TradeSide


class Trade(BaseModel):
    """Immutable record of a matched transaction between two orders.

    Attributes:
        trade_id: Unique trade identifier.
        symbol: Trading symbol.
        price: Execution price.
        quantity: Executed quantity.
        aggressor_side: Side that initiated the match (BUY/SELL).
        buy_order_id: Order ID of the buy side.
        sell_order_id: Order ID of the sell side.
        buy_account_id: Account ID of the buy side.
        sell_account_id: Account ID of the sell side.
        timestamp: Execution time (UTC).
        sequence: Monotonic exchange sequence number.
    """

    model_config = {"frozen": True}

    trade_id: str = Field(default_factory=lambda: str(uuid4()))
    symbol: str
    price: Decimal = Field(..., gt=0)
    quantity: Decimal = Field(..., gt=0)
    aggressor_side: TradeSide
    buy_order_id: str
    sell_order_id: str
    buy_account_id: str
    sell_account_id: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    sequence: int = Field(default=0)

    @property
    def notional(self) -> Decimal:
        """Trade value (price * quantity)."""
        return self.price * self.quantity

    def to_dict(self) -> dict[str, object]:
        """Serialize trade to dictionary."""
        return self.model_dump(mode="json")
