"""Historical replay engine for QuantX HFT Simulator.

Loads and replays historical limit order book data from multiple
sources (LOBSTER / NASDAQ, Binance, Coinbase) tick-by-tick. Normalizes
heterogeneous formats into a common event stream consumed by the
matching engine and market data layer.
"""

from __future__ import annotations

import csv
import json
from abc import ABC, abstractmethod
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum

from exchange.domain.models.enums import OrderSide
from exchange.domain.models.market_event import MarketEvent, MarketEventType


class ReplaySource(StrEnum):
    """Supported historical data sources."""

    LOBSTER = "LOBSTER"
    NASDAQ = "NASDAQ"
    BINANCE = "BINANCE"
    COINBASE = "COINBASE"


@dataclass
class ReplayEvent:
    """Normalized replay event."""

    timestamp: float
    event_type: MarketEventType
    symbol: str
    side: OrderSide | None = None
    price: Decimal | None = None
    quantity: Decimal | None = None
    order_id: str | None = None
    trade_id: str | None = None


class ReplayParser(ABC):
    """Abstract parser for a data source."""

    @abstractmethod
    def parse(self, path: str) -> Iterator[ReplayEvent]:
        """Yield normalized events from a file."""
        raise NotImplementedError


class LobsterParser(ReplayParser):
    """Parser for LOBSTER / NASDAQ ITCH-style message files.

    LOBSTER message format (space-separated):
    time, type, order_id, size, price, direction(1=buy,-1=sell)
    """

    def __init__(self, symbol: str = "AAPL") -> None:
        self.symbol = symbol

    def parse(self, path: str) -> Iterator[ReplayEvent]:
        with open(path) as fh:
            reader = csv.reader(fh, delimiter=" ")
            for row in reader:
                if len(row) < 6:
                    continue
                ts = float(row[0])
                msg_type = int(row[1])
                order_id = row[2]
                size = Decimal(row[3])
                price = Decimal(row[4]) / Decimal("10000")  # LOBSTER prices in 1e-4
                direction = OrderSide.BUY if row[5] == "1" else OrderSide.SELL
                etype = self._map_type(msg_type)
                yield ReplayEvent(
                    timestamp=ts,
                    event_type=etype,
                    symbol=self.symbol,
                    side=direction,
                    price=price,
                    quantity=size,
                    order_id=order_id,
                )

    @staticmethod
    def _map_type(t: int) -> MarketEventType:
        mapping = {
            1: MarketEventType.ORDER_SUBMITTED,
            2: MarketEventType.ORDER_CANCELLED,
            3: MarketEventType.ORDER_FILLED,
            4: MarketEventType.ORDER_FILLED,
            5: MarketEventType.ORDER_SUBMITTED,
            7: MarketEventType.TRADE,
        }
        return mapping.get(t, MarketEventType.ORDER_SUBMITTED)


class BinanceParser(ReplayParser):
    """Parser for Binance aggregate trade / depth JSONL dumps."""

    def __init__(self, symbol: str = "BTCUSDT") -> None:
        self.symbol = symbol

    def parse(self, path: str) -> Iterator[ReplayEvent]:
        with open(path) as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                rec = json.loads(line)
                # Aggregate trade format
                ts = rec.get("T", rec.get("E", 0)) / 1000.0
                price = Decimal(str(rec["p"]))
                qty = Decimal(str(rec["q"]))
                side = OrderSide.SELL if rec.get("m", False) else OrderSide.BUY
                yield ReplayEvent(
                    timestamp=ts,
                    event_type=MarketEventType.TRADE,
                    symbol=self.symbol,
                    side=side,
                    price=price,
                    quantity=qty,
                    trade_id=str(rec.get("a", "")),
                )


class CoinbaseParser(ReplayParser):
    """Parser for Coinbase Pro match / level2 JSONL exports."""

    def __init__(self, symbol: str = "BTC-USD") -> None:
        self.symbol = symbol

    def parse(self, path: str) -> Iterator[ReplayEvent]:
        with open(path) as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                rec = json.loads(line)
                if rec.get("type") != "match":
                    continue
                ts = float(rec.get("time", 0))
                price = Decimal(str(rec["price"]))
                qty = Decimal(str(rec["size"]))
                side = OrderSide.BUY if rec.get("side") == "buy" else OrderSide.SELL
                yield ReplayEvent(
                    timestamp=ts,
                    event_type=MarketEventType.TRADE,
                    symbol=self.symbol,
                    side=side,
                    price=price,
                    quantity=qty,
                    trade_id=str(rec.get("trade_id", "")),
                )


_PARSERS: dict[ReplaySource, type[LobsterParser] | type[BinanceParser] | type[CoinbaseParser]] = {
    ReplaySource.LOBSTER: LobsterParser,
    ReplaySource.NASDAQ: LobsterParser,
    ReplaySource.BINANCE: BinanceParser,
    ReplaySource.COINBASE: CoinbaseParser,
}


class ReplayEngine:
    """Replays normalized events into a consumer callback (tick-by-tick)."""

    def __init__(
        self,
        source: ReplaySource,
        on_event: Callable[[ReplayEvent], None],
        symbol: str = "AAPL",
    ) -> None:
        parser_cls = _PARSERS.get(source, LobsterParser)
        self.parser = parser_cls(symbol)
        self.on_event = on_event

    def load(self, path: str) -> int:
        """Load and dispatch all events from a file. Returns event count."""
        count = 0
        for event in self.parser.parse(path):
            self.on_event(event)
            count += 1
        return count

    def stream(self, path: str) -> Iterator[ReplayEvent]:
        """Yield events one at a time for incremental replay."""
        yield from self.parser.parse(path)

    @staticmethod
    def to_market_event(ev: ReplayEvent) -> MarketEvent:
        """Convert a ReplayEvent to a MarketEvent for the exchange feed."""
        return MarketEvent(
            event_type=ev.event_type,
            symbol=ev.symbol,
            side=ev.side,
            price=ev.price,
            quantity=ev.quantity,
            order_id=ev.order_id,
            trade_id=ev.trade_id,
        )
