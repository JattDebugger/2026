"""Position domain model for QuantX HFT Simulator."""

from __future__ import annotations

from decimal import Decimal

from pydantic import BaseModel, Field


class Position(BaseModel):
    """Single-symbol position with cost tracking.

    Attributes:
        symbol: Trading symbol.
        quantity: Net position quantity (signed).
        avg_price: Volume-weighted average entry price.
        realized_pnl: Cumulative realized PnL.
        market_price: Last mark price (for unrealized PnL).
    """

    model_config = {"frozen": False}

    symbol: str
    quantity: Decimal = Field(default=Decimal("0"))
    avg_price: Decimal = Field(default=Decimal("0"))
    realized_pnl: Decimal = Field(default=Decimal("0"))
    market_price: Decimal = Field(default=Decimal("0"))

    @property
    def market_value(self) -> Decimal:
        """Current market value of the position."""
        return self.quantity * self.market_price

    @property
    def unrealized_pnl(self) -> Decimal:
        """Unrealized PnL at current market price."""
        if self.quantity == 0:
            return Decimal("0")
        return (self.market_price - self.avg_price) * self.quantity

    @property
    def is_long(self) -> bool:
        """Whether position is net long."""
        return self.quantity > 0

    @property
    def is_short(self) -> bool:
        """Whether position is net short."""
        return self.quantity < 0

    @property
    def is_flat(self) -> bool:
        """Whether position is flat (zero)."""
        return self.quantity == 0

    def apply_fill(self, side: str, fill_qty: Decimal, fill_price: Decimal) -> None:
        """Update position with a new execution.

        Args:
            side: 'BUY' or 'SELL'.
            fill_qty: Filled quantity (positive).
            fill_price: Fill price.
        """
        signed = fill_qty if side == "BUY" else -fill_qty

        if self.quantity == 0 or (self.quantity > 0) == (signed > 0):
            # Increasing or opening position
            new_qty = self.quantity + signed
            if self.quantity == 0:
                self.avg_price = fill_price
            else:
                total_cost = self.avg_price * abs(self.quantity) + fill_price * abs(signed)
                self.avg_price = total_cost / abs(new_qty)
            self.quantity = new_qty
        else:
            # Reducing or flipping
            closing_qty = min(abs(signed), abs(self.quantity))
            direction = 1 if self.quantity > 0 else -1
            pnl_per_unit = (fill_price - self.avg_price) * direction
            self.realized_pnl += pnl_per_unit * closing_qty

            remaining = abs(signed) - closing_qty
            if remaining > 0:
                # Flip
                self.quantity = (signed > 0 and Decimal("1") or Decimal("-1")) * Decimal(
                    str(remaining)
                )
                self.avg_price = fill_price
            else:
                self.quantity += signed
                if self.quantity == 0:
                    self.avg_price = Decimal("0")

    def update_market_price(self, price: Decimal) -> None:
        """Update mark price for unrealized PnL."""
        self.market_price = price

    def to_dict(self) -> dict[str, object]:
        """Serialize position to dictionary."""
        return self.model_dump(mode="json")
