"""Price level implementation for limit order book.

A price level aggregates all orders at a single price point using a
FIFO queue. Operations on a price level are O(1) amortized.
"""

from __future__ import annotations

from collections import deque
from decimal import Decimal

from exchange.domain.models.enums import OrderSide
from exchange.domain.models.order import Order


class PriceLevel:
    """A single price level in the order book.

    Orders are stored in a FIFO deque to enforce price-time priority.
    The level maintains aggregate volume for fast depth queries.
    """

    __slots__ = ("price", "side", "_orders", "_volume", "_order_map")

    def __init__(self, price: Decimal, side: OrderSide) -> None:
        self.price: Decimal = price
        self.side: OrderSide = side
        self._orders: deque[Order] = deque()
        self._volume: Decimal = Decimal("0")
        self._order_map: dict[str, Order] = {}

    @property
    def volume(self) -> Decimal:
        """Total quantity resting at this price level."""
        return self._volume

    @property
    def order_count(self) -> int:
        """Number of orders at this level."""
        return len(self._orders)

    @property
    def is_empty(self) -> bool:
        """Whether the level has no resting orders."""
        return len(self._orders) == 0

    @property
    def front_order(self) -> Order | None:
        """Order at the front of the queue (oldest)."""
        return self._orders[0] if self._orders else None

    def add_order(self, order: Order) -> None:
        """Append an order to the back of the queue."""
        if order.order_id in self._order_map:
            return
        self._orders.append(order)
        self._order_map[order.order_id] = order
        self._volume += order.remaining_quantity

    def remove_order(self, order_id: str) -> Order | None:
        """Remove an order by ID. O(n) in worst case but rare."""
        order = self._order_map.pop(order_id, None)
        if order is None:
            return None
        self._volume -= order.remaining_quantity
        # Rebuild deque without the removed order (rare operation)
        self._orders = deque(o for o in self._orders if o.order_id != order_id)
        return order

    def partial_fill(self, order_id: str, fill_qty: Decimal) -> None:
        """Reduce an order's remaining quantity after a fill.

        Updates both the level volume and the resting order object so
        that subsequent matches compute the correct remaining quantity.
        """
        order = self._order_map.get(order_id)
        if order is None:
            return
        updated = order.model_copy(update={"filled_quantity": order.filled_quantity + fill_qty})
        self._order_map[order_id] = updated
        self._orders = deque(o if o.order_id != order_id else updated for o in self._orders)
        self._volume -= fill_qty

    def pop_front(self) -> Order | None:
        """Remove and return the oldest order."""
        if not self._orders:
            return None
        order = self._orders.popleft()
        self._order_map.pop(order.order_id, None)
        self._volume -= order.remaining_quantity
        return order

    def __repr__(self) -> str:
        return f"PriceLevel(price={self.price}, vol={self._volume}, n={len(self._orders)})"
