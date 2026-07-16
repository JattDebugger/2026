"""Order domain model for QuantX HFT Simulator."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

from pydantic import BaseModel, Field, field_validator, model_validator

from exchange.domain.models.enums import (
    OrderSide,
    OrderStatus,
    OrderType,
    TimeInForce,
)


class Order(BaseModel):
    """Immutable order representation.

    Attributes:
        order_id: Unique identifier for the order.
        symbol: Trading symbol (e.g., 'AAPL', 'BTC-USD').
        side: Whether buy or sell.
        order_type: Type of order (LIMIT, MARKET, etc.).
        quantity: Total order quantity in base units.
        price: Limit price (required for LIMIT, STOP_LIMIT).
        stop_price: Trigger price for STOP/STOP_LIMIT orders.
        time_in_force: Order lifetime policy.
        status: Current order status.
        filled_quantity: Cumulative filled quantity.
        avg_fill_price: Volume-weighted average fill price.
        created_at: Order submission timestamp (UTC).
        updated_at: Last modification timestamp (UTC).
        account_id: Owning account identifier.
        client_order_id: Optional client-assigned identifier.
    """

    model_config = {"frozen": True}

    order_id: str = Field(default_factory=lambda: str(uuid4()))
    symbol: str = Field(..., min_length=1)
    side: OrderSide
    order_type: OrderType
    quantity: Decimal = Field(..., gt=0)
    price: Decimal | None = None
    stop_price: Decimal | None = None
    time_in_force: TimeInForce = TimeInForce.GTC
    status: OrderStatus = OrderStatus.NEW
    filled_quantity: Decimal = Field(default=Decimal("0"))
    avg_fill_price: Decimal | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    account_id: str
    client_order_id: str | None = None

    @field_validator("symbol")
    @classmethod
    def _validate_symbol(cls, v: str) -> str:
        return v.upper().strip()

    @field_validator("price", "stop_price")
    @classmethod
    def _validate_price(cls, v: Decimal | None) -> Decimal | None:
        if v is not None and v <= 0:
            raise ValueError("Price must be positive")
        return v

    @model_validator(mode="after")
    def _validate_order_consistency(self) -> Order:
        """Validate order invariants based on type."""
        if self.order_type in (OrderType.LIMIT, OrderType.STOP_LIMIT) and self.price is None:
            raise ValueError(f"{self.order_type.value} orders require a price")
        if self.order_type in (OrderType.STOP, OrderType.STOP_LIMIT) and self.stop_price is None:
            raise ValueError(f"{self.order_type.value} orders require a stop_price")
        if self.order_type == OrderType.MARKET and self.price is not None:
            raise ValueError("MARKET orders should not specify a price")
        return self

    @property
    def remaining_quantity(self) -> Decimal:
        """Quantity still unfilled."""
        return self.quantity - self.filled_quantity

    @property
    def is_active(self) -> bool:
        """Whether the order can still be matched."""
        return self.status in (OrderStatus.NEW, OrderStatus.PARTIALLY_FILLED)

    @property
    def is_complete(self) -> bool:
        """Whether the order is fully filled or terminal."""
        return self.status in (
            OrderStatus.FILLED,
            OrderStatus.CANCELLED,
            OrderStatus.REJECTED,
            OrderStatus.EXPIRED,
        )

    def effective_price(self) -> Decimal | None:
        """Price used for matching (limit price if present, else None)."""
        return self.price

    @classmethod
    def create_limit(
        cls,
        symbol: str,
        side: OrderSide,
        quantity: Decimal,
        price: Decimal,
        account_id: str,
        time_in_force: TimeInForce = TimeInForce.GTC,
        client_order_id: str | None = None,
        order_id: str | None = None,
    ) -> Order:
        """Factory for a standard limit order.

        Pass ``order_id`` to reuse a caller-supplied identifier and skip the
        default ``uuid4`` generation (useful for replay/test/benchmark paths
        where a stable, unique id is already available).
        """
        return cls(
            symbol=symbol,
            side=side,
            order_type=OrderType.LIMIT,
            quantity=quantity,
            price=price,
            time_in_force=time_in_force,
            account_id=account_id,
            client_order_id=client_order_id,
            **({"order_id": order_id} if order_id is not None else {}),
        )

    @classmethod
    def create_market(
        cls,
        symbol: str,
        side: OrderSide,
        quantity: Decimal,
        account_id: str,
        client_order_id: str | None = None,
        order_id: str | None = None,
    ) -> Order:
        """Factory for a market order."""
        return cls(
            symbol=symbol,
            side=side,
            order_type=OrderType.MARKET,
            quantity=quantity,
            account_id=account_id,
            client_order_id=client_order_id,
            **({"order_id": order_id} if order_id is not None else {}),
        )

    @classmethod
    def create_ioc(
        cls,
        symbol: str,
        side: OrderSide,
        quantity: Decimal,
        price: Decimal | None,
        account_id: str,
        client_order_id: str | None = None,
        order_id: str | None = None,
    ) -> Order:
        """Factory for Immediate-Or-Cancel order."""
        return cls(
            symbol=symbol,
            side=side,
            order_type=OrderType.IOC,
            quantity=quantity,
            price=price,
            time_in_force=TimeInForce.IOC,
            account_id=account_id,
            client_order_id=client_order_id,
            **({"order_id": order_id} if order_id is not None else {}),
        )

    @classmethod
    def create_fok(
        cls,
        symbol: str,
        side: OrderSide,
        quantity: Decimal,
        price: Decimal | None,
        account_id: str,
        client_order_id: str | None = None,
        order_id: str | None = None,
    ) -> Order:
        """Factory for Fill-Or-Kill order."""
        return cls(
            symbol=symbol,
            side=side,
            order_type=OrderType.FOK,
            quantity=quantity,
            price=price,
            time_in_force=TimeInForce.FOK,
            account_id=account_id,
            client_order_id=client_order_id,
            **({"order_id": order_id} if order_id is not None else {}),
        )

    @classmethod
    def create_stop(
        cls,
        symbol: str,
        side: OrderSide,
        quantity: Decimal,
        stop_price: Decimal,
        account_id: str,
        client_order_id: str | None = None,
        order_id: str | None = None,
    ) -> Order:
        """Factory for stop order."""
        return cls(
            symbol=symbol,
            side=side,
            order_type=OrderType.STOP,
            quantity=quantity,
            stop_price=stop_price,
            account_id=account_id,
            client_order_id=client_order_id,
            **({"order_id": order_id} if order_id is not None else {}),
        )

    @classmethod
    def create_stop_limit(
        cls,
        symbol: str,
        side: OrderSide,
        quantity: Decimal,
        stop_price: Decimal,
        price: Decimal,
        account_id: str,
        client_order_id: str | None = None,
        order_id: str | None = None,
    ) -> Order:
        """Factory for stop-limit order."""
        return cls(
            symbol=symbol,
            side=side,
            order_type=OrderType.STOP_LIMIT,
            quantity=quantity,
            stop_price=stop_price,
            price=price,
            account_id=account_id,
            client_order_id=client_order_id,
            **({"order_id": order_id} if order_id is not None else {}),
        )

    def to_dict(self) -> dict[str, object]:
        """Serialize order to dictionary representation."""
        return self.model_dump(mode="json")
