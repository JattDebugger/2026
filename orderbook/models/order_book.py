"""Limit Order Book (LOB) implementation.

Uses sortedcontainers for O(log n) price-level access. Bids are stored
in descending price order; asks in ascending price order. Each price
level maintains a FIFO queue of orders (price-time priority).
"""

from __future__ import annotations

from decimal import Decimal

from sortedcontainers import SortedDict

from exchange.domain.models.enums import OrderSide
from exchange.domain.models.order import Order
from orderbook.models.price_level import PriceLevel


class LimitOrderBook:
    """A limit order book for a single instrument.

    Complexity targets (with sortedcontainers):
        - best_bid / best_ask: O(1)
        - add_order: O(log n) for level lookup + O(1) append
        - cancel_order: O(log n) for level lookup + O(k) removal
        - modify_order: O(log n) cancel + O(log n) add
        - depth / snapshot: O(m) where m = number of levels
    """

    def __init__(self, symbol: str) -> None:
        self.symbol: str = symbol
        # Bids: highest price first -> store negative prices in SortedDict
        self._bids: SortedDict[Decimal, PriceLevel] = SortedDict(lambda k: -k)
        # Asks: lowest price first
        self._asks: SortedDict[Decimal, PriceLevel] = SortedDict()
        self._order_index: dict[str, tuple[OrderSide, Decimal]] = {}

    # ------------------------------------------------------------------ #
    # Best price accessors (O(1))
    # ------------------------------------------------------------------ #
    @property
    def best_bid(self) -> PriceLevel | None:
        """Highest bid price level, or None if empty."""
        if not self._bids:
            return None
        return self._bids.peekitem(0)[1]  # type: ignore[no-any-return]

    @property
    def best_ask(self) -> PriceLevel | None:
        """Lowest ask price level, or None if empty."""
        if not self._asks:
            return None
        return self._asks.peekitem(0)[1]  # type: ignore[no-any-return]

    @property
    def best_bid_price(self) -> Decimal | None:
        """Highest bid price."""
        lvl = self.best_bid
        return lvl.price if lvl else None

    @property
    def best_ask_price(self) -> Decimal | None:
        """Lowest ask price."""
        lvl = self.best_ask
        return lvl.price if lvl else None

    @property
    def spread(self) -> Decimal | None:
        """Difference between best ask and best bid."""
        bb, ba = self.best_bid_price, self.best_ask_price
        if bb is None or ba is None:
            return None
        return ba - bb

    @property
    def mid_price(self) -> Decimal | None:
        """Midpoint of best bid and best ask."""
        bb, ba = self.best_bid_price, self.best_ask_price
        if bb is None or ba is None:
            return None
        return (bb + ba) / 2

    @property
    def is_crossed(self) -> bool:
        """Whether the book is crossed (bid >= ask)."""
        bb, ba = self.best_bid_price, self.best_ask_price
        if bb is None or ba is None:
            return False
        return bb >= ba

    # ------------------------------------------------------------------ #
    # Order operations
    # ------------------------------------------------------------------ #
    def add_order(self, order: Order) -> None:
        """Insert an order into the book (no matching here)."""
        book = self._bids if order.side == OrderSide.BUY else self._asks
        price = order.price
        if price is None:
            # Only priced (limit) orders rest in the book.
            return
        if price not in book:
            book[price] = PriceLevel(price, order.side)
        book[price].add_order(order)
        self._order_index[order.order_id] = (order.side, price)

    def cancel_order(self, order_id: str) -> Order | None:
        """Remove an order from the book by ID."""
        ref = self._order_index.pop(order_id, None)
        if ref is None:
            return None
        side, price = ref
        book = self._bids if side == OrderSide.BUY else self._asks
        level = book.get(price)
        if level is None:
            return None
        removed = level.remove_order(order_id)
        if level.is_empty:
            del book[price]
        return removed  # type: ignore[no-any-return]

    def modify_order(self, order: Order) -> None:
        """Replace an order in place (cancel + add)."""
        self.cancel_order(order.order_id)
        self.add_order(order)

    # ------------------------------------------------------------------ #
    # Aggregate queries
    # ------------------------------------------------------------------ #
    def depth(self, levels: int = 10) -> dict[str, list[tuple[Decimal, Decimal, int]]]:
        """Return top-N bid and ask levels as (price, volume, count)."""
        bids: list[tuple[Decimal, Decimal, int]] = []
        asks: list[tuple[Decimal, Decimal, int]] = []
        for i, (_, lvl) in enumerate(self._bids.items()):
            if i >= levels:
                break
            bids.append((lvl.price, lvl.volume, lvl.order_count))
        for i, (_, lvl) in enumerate(self._asks.items()):
            if i >= levels:
                break
            asks.append((lvl.price, lvl.volume, lvl.order_count))
        return {"bids": bids, "asks": asks}

    def total_volume(self, side: OrderSide) -> Decimal:
        """Total resting volume on one side."""
        book = self._bids if side == OrderSide.BUY else self._asks
        return sum((lvl.volume for lvl in book.values()), Decimal("0"))

    def snapshot(self) -> dict[str, object]:
        """Full book snapshot for market data."""
        return {
            "symbol": self.symbol,
            "bids": [(lvl.price, lvl.volume) for lvl in self._bids.values()],
            "asks": [(lvl.price, lvl.volume) for lvl in self._asks.values()],
            "best_bid": self.best_bid_price,
            "best_ask": self.best_ask_price,
            "spread": self.spread,
            "mid": self.mid_price,
        }

    def clear(self) -> None:
        """Remove all orders and levels."""
        self._bids.clear()
        self._asks.clear()
        self._order_index.clear()

    def __repr__(self) -> str:
        return (
            f"LimitOrderBook(symbol={self.symbol}, bids={len(self._bids)}, asks={len(self._asks)})"
        )
