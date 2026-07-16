"""WebSocket API for QuantX HFT Simulator.

Provides real-time streaming of quotes, trades, order book deltas, PnL,
and latency to connected clients. Uses a publish/subscribe model where
the exchange and analytics layers push events into a broadcast hub.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

try:
    import orjson as _json

    def _dumps(obj: Any) -> bytes:
        return _json.dumps(obj)

except Exception:  # pragma: no cover
    import json as _json_std

    def _dumps(obj: Any) -> bytes:
        return _json_std.dumps(obj, default=str).encode("utf-8")


class StreamChannel(StrEnum):
    """Available WebSocket channels."""

    QUOTES = "quotes"
    TRADES = "trades"
    BOOK = "book"
    PNL = "pnl"
    LATENCY = "latency"
    ALL = "all"


@dataclass
class WsMessage:
    """Envelope for a streamed message."""

    channel: str
    payload: dict[str, Any]
    timestamp: float = 0.0


class BroadcastHub:
    """Fan-out hub for streaming updates to subscribers."""

    def __init__(self) -> None:
        self._subscribers: dict[StreamChannel, set[Any]] = {ch: set[Any]() for ch in StreamChannel}
        self._queue: asyncio.Queue[WsMessage] = asyncio.Queue()

    def subscribe(self, channel: StreamChannel, sink: Any) -> None:
        self._subscribers[channel].add(sink)
        if channel != StreamChannel.ALL:
            self._subscribers[StreamChannel.ALL].add(sink)

    def unsubscribe(self, channel: StreamChannel, sink: Any) -> None:
        self._subscribers[channel].discard(sink)
        if channel != StreamChannel.ALL:
            self._subscribers[StreamChannel.ALL].discard(sink)

    async def publish(self, channel: StreamChannel, payload: dict[str, Any]) -> None:
        msg = WsMessage(channel=channel.value, payload=payload)
        await self._queue.put(msg)

    async def drain(self) -> None:
        """Dispatch queued messages to all relevant subscribers.

        A subscriber registered on ``StreamChannel.ALL`` receives every
        message regardless of the message's own channel.
        """
        while not self._queue.empty():
            msg = await self._queue.get()
            ch = StreamChannel(msg.channel)
            sinks = set(self._subscribers.get(ch, set()))
            if ch != StreamChannel.ALL:
                sinks |= self._subscribers[StreamChannel.ALL]
            for sink in list(sinks):
                try:
                    await sink(msg)
                except Exception:
                    self._subscribers[ch].discard(sink)
                    self._subscribers[StreamChannel.ALL].discard(sink)


class WebSocketServer:
    """Thin WebSocket server adapter over a BroadcastHub.

    In production this wraps a framework (FastAPI/Uvicorn websockets or
    standalone). Here we expose the hub and a simple handler contract so
    it can be wired to any ASGI WebSocket endpoint.
    """

    def __init__(self, hub: BroadcastHub | None = None) -> None:
        self.hub = hub or BroadcastHub()
        self._on_connect: Callable[..., None] | None = None
        self._on_disconnect: Callable[..., None] | None = None

    async def handle_client(self, send_fn: Callable[[bytes], Any], channel: StreamChannel) -> Any:
        """Register a client send coroutine as a subscriber."""

        async def _sink(msg: WsMessage) -> None:
            await send_fn(_dumps({"channel": msg.channel, "data": msg.payload}))

        self.hub.subscribe(channel, _sink)
        if self._on_connect:
            self._on_connect()
        return _sink

    def push_quote(self, payload: dict[str, Any]) -> None:
        asyncio.create_task(self.hub.publish(StreamChannel.QUOTES, payload))

    def push_trade(self, payload: dict[str, Any]) -> None:
        asyncio.create_task(self.hub.publish(StreamChannel.TRADES, payload))

    def push_book(self, payload: dict[str, Any]) -> None:
        asyncio.create_task(self.hub.publish(StreamChannel.BOOK, payload))

    def push_pnl(self, payload: dict[str, Any]) -> None:
        asyncio.create_task(self.hub.publish(StreamChannel.PNL, payload))

    def push_latency(self, payload: dict[str, Any]) -> None:
        asyncio.create_task(self.hub.publish(StreamChannel.LATENCY, payload))
