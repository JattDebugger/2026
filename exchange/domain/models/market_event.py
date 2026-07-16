"""Market event domain model for QuantX HFT Simulator."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from enum import StrEnum
from uuid import uuid4

from pydantic import BaseModel, Field

from exchange.domain.models.enums import MarketStatus, OrderSide


class MarketEventType(StrEnum):
    """Types of market events emitted by the exchange."""

    ORDER_SUBMITTED = "ORDER_SUBMITTED"
    ORDER_ACCEPTED = "ORDER_ACCEPTED"
    ORDER_REJECTED = "ORDER_REJECTED"
    ORDER_CANCELLED = "ORDER_CANCELLED"
    ORDER_FILLED = "ORDER_FILLED"
    ORDER_PARTIALLY_FILLED = "ORDER_PARTIALLY_FILLED"
    TRADE = "TRADE"
    QUOTE = "QUOTE"
    SNAPSHOT = "SNAPSHOT"
    MARKET_OPEN = "MARKET_OPEN"
    MARKET_CLOSE = "MARKET_CLOSE"
    AUCTION_OPEN = "AUCTION_OPEN"
    AUCTION_CLOSE = "AUCTION_CLOSE"
    TRADING_HALT = "TRADING_HALT"
    CIRCUIT_BREAKER_TRIGGERED = "CIRCUIT_BREAKER_TRIGGERED"
    STATUS_CHANGE = "STATUS_CHANGE"


class MarketEvent(BaseModel):
    """Immutable market data event for streaming/replay.

    Attributes:
        event_id: Unique event identifier.
        event_type: Category of event.
        symbol: Trading symbol (or None for global events).
        timestamp: Event time (UTC).
        sequence: Monotonic sequence number.
        order_id: Related order ID (optional).
        trade_id: Related trade ID (optional).
        price: Event price (optional).
        quantity: Event quantity (optional).
        side: Aggressor/order side (optional).
        bid: Best bid (optional).
        ask: Best ask (optional).
        bid_size: Best bid size (optional).
        ask_size: Best ask size (optional).
        status: Market status (optional).
        metadata: Arbitrary additional fields.
    """

    model_config = {"frozen": True}

    event_id: str = Field(default_factory=lambda: str(uuid4()))
    event_type: MarketEventType
    symbol: str | None = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    sequence: int = Field(default=0)
    order_id: str | None = None
    trade_id: str | None = None
    price: Decimal | None = None
    quantity: Decimal | None = None
    side: OrderSide | None = None
    bid: Decimal | None = None
    ask: Decimal | None = None
    bid_size: Decimal | None = None
    ask_size: Decimal | None = None
    status: MarketStatus | None = None
    metadata: dict[str, object] = Field(default_factory=dict)

    def to_dict(self) -> dict[str, object]:
        """Serialize market event to dictionary."""
        return self.model_dump(mode="json")
