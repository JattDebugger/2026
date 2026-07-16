"""Tests for the historical replay engine."""

from __future__ import annotations

from decimal import Decimal

from replay.replay_engine import (
    BinanceParser,
    CoinbaseParser,
    LobsterParser,
    ReplayEngine,
    ReplaySource,
)


def test_lobster_parse(tmp_path) -> None:
    path = tmp_path / "lob.txt"
    path.write_text(
        "0.01 1 o1 100 1000000 1\n" "0.02 2 o1 100 1000000 1\n" "0.03 5 o2 50 1000100 -1\n"
    )
    parser = LobsterParser("AAPL")
    events = list(parser.parse(str(path)))
    assert len(events) == 3
    assert events[0].price == Decimal("100.0000")
    assert events[0].side.value == "BUY"
    assert events[2].side.value == "SELL"


def test_lobster_empty_lines(tmp_path) -> None:
    path = tmp_path / "lob.txt"
    path.write_text("\n\n0.01 1 o1 100 1000000 1\n\n")
    parser = LobsterParser("AAPL")
    events = list(parser.parse(str(path)))
    assert len(events) == 1


def test_binance_parse(tmp_path) -> None:
    path = tmp_path / "bn.jsonl"
    path.write_text(
        '{"E": 1600000000000, "p": "100.5", "q": "2.5", "m": false, "a": 123}\n'
        '{"E": 1600000001000, "p": "100.7", "q": "1.0", "m": true, "a": 124}\n'
    )
    parser = BinanceParser("BTCUSDT")
    events = list(parser.parse(str(path)))
    assert len(events) == 2
    assert events[0].price == Decimal("100.5")
    assert events[0].quantity == Decimal("2.5")


def test_coinbase_parse(tmp_path) -> None:
    path = tmp_path / "cb.jsonl"
    path.write_text(
        '{"type": "match", "time": 1600000000.0, "price": "100.25", "size": "3.0", "side": "buy", "trade_id": 55}\n'
        '{"type": "received", "time": 1600000001.0}\n'
        '{"type": "match", "time": 1600000002.0, "price": "100.30", "size": "1.5", "side": "sell", "trade_id": 56}\n'
    )
    parser = CoinbaseParser("BTC-USD")
    events = list(parser.parse(str(path)))
    # Only 'match' type events are parsed
    assert len(events) == 2
    assert events[0].price == Decimal("100.25")
    assert events[1].side.value == "SELL"


def test_replay_engine_load() -> None:
    count = 0

    def _on(ev) -> None:
        nonlocal count
        count += 1

    eng = ReplayEngine(ReplaySource.LOBSTER, _on, symbol="AAPL")
    import tempfile

    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
        f.write("0.01 1 o1 100 1000000 1\n0.02 1 o1 100 1000000 1\n")
        fname = f.name
    n = eng.load(fname)
    assert n == 2
    assert count == 2
