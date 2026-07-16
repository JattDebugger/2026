"""Tests for the WebSocket streaming layer (BroadcastHub)."""

from __future__ import annotations

import asyncio

from websocket.ws_api import (
    BroadcastHub,
    StreamChannel,
    WebSocketServer,
    WsMessage,
)


async def test_publish_drain_dispatches() -> None:
    hub = BroadcastHub()
    received: list = []

    async def sink(msg: WsMessage) -> None:
        received.append(msg)

    hub.subscribe(StreamChannel.QUOTES, sink)
    await hub.publish(StreamChannel.QUOTES, {"p": 1})
    await hub.drain()
    assert len(received) == 1
    assert received[0].channel == "quotes"
    assert received[0].payload == {"p": 1}


async def test_all_channel_receives_subscriber() -> None:
    hub = BroadcastHub()
    received: list = []

    async def sink(msg: WsMessage) -> None:
        received.append(msg)

    # Subscribing to quotes also subscribes to ALL.
    hub.subscribe(StreamChannel.TRADES, sink)
    await hub.publish(StreamChannel.ALL, {"global": True})
    await hub.drain()
    assert len(received) == 1
    assert received[0].channel == "all"


async def test_unsubscribe_stops_messages() -> None:
    hub = BroadcastHub()
    received: list = []

    async def sink(msg: WsMessage) -> None:
        received.append(msg)

    hub.subscribe(StreamChannel.LATENCY, sink)
    hub.unsubscribe(StreamChannel.LATENCY, sink)
    await hub.publish(StreamChannel.LATENCY, {"x": 1})
    await hub.drain()
    assert received == []


async def test_subscriber_exception_is_dropped() -> None:
    hub = BroadcastHub()
    received: list = []

    async def bad(msg: WsMessage) -> None:
        raise RuntimeError("boom")

    async def good(msg: WsMessage) -> None:
        received.append(msg)

    hub.subscribe(StreamChannel.PNL, bad)
    hub.subscribe(StreamChannel.PNL, good)
    await hub.publish(StreamChannel.PNL, {"v": 1})
    await hub.drain()
    assert len(received) == 1
    # bad sink removed after raising
    assert bad not in hub._subscribers[StreamChannel.PNL]


async def test_server_push_creates_tasks() -> None:
    server = WebSocketServer()
    sent: list = []

    async def send_fn(data: bytes) -> None:
        sent.append(data)

    sink = await server.handle_client(send_fn, StreamChannel.QUOTES)
    # handle_client returns a registered subscriber sink
    assert callable(sink)
    server.push_quote({"bid": 1})
    # Allow the asyncio task to run
    await asyncio.sleep(0)
    await hub_drain(server.hub)
    assert len(sent) == 1


async def hub_drain(hub) -> None:
    for _ in range(5):
        if hub._queue.empty():
            break
        await hub.drain()


async def test_ws_message_envelope() -> None:
    msg = WsMessage(channel="quotes", payload={"a": 1})
    assert msg.channel == "quotes"
    assert msg.payload == {"a": 1}


async def test_all_unsubscribe_removes_both() -> None:
    hub = BroadcastHub()
    received: list = []

    async def sink(msg: WsMessage) -> None:
        received.append(msg)

    hub.subscribe(StreamChannel.BOOK, sink)
    assert sink in hub._subscribers[StreamChannel.ALL]
    hub.unsubscribe(StreamChannel.BOOK, sink)
    assert sink not in hub._subscribers[StreamChannel.BOOK]
    assert sink not in hub._subscribers[StreamChannel.ALL]


async def test_server_push_all_channels() -> None:
    server = WebSocketServer()
    sent: list = []

    async def send_fn(data: bytes) -> None:
        sent.append(data)

    await server.handle_client(send_fn, StreamChannel.ALL)
    server.push_quote({"bid": 1})
    server.push_trade({"p": 2})
    server.push_book({"b": 3})
    server.push_pnl({"p": 4})
    server.push_latency({"l": 5})
    await asyncio.sleep(0)
    await hub_drain(server.hub)
    # each push publishes one message
    assert len(sent) == 5
