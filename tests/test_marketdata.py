"""Tests for the market data generator (L1/L2/tape/OHLCV/VWAP/TWAP)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from exchange.domain.models.enums import TradeSide
from exchange.domain.models.trade import Trade
from marketdata.market_data_generator import (
    MarketDataGenerator,
    OHLCVBar,
    QuoteL1,
    QuoteL2,
)


def _trade(price: Decimal, qty: Decimal, ts=None) -> Trade:
    return Trade(
        symbol="AAPL",
        price=price,
        quantity=qty,
        aggressor_side=TradeSide.BUY,
        buy_order_id="b",
        sell_order_id="s",
        buy_account_id="acc",
        sell_account_id="acc",
        timestamp=ts or datetime.now(UTC),
    )


def test_l1_none_before_quote() -> None:
    md = MarketDataGenerator("AAPL")
    assert md.get_l1() is None


def test_on_quote_and_l1() -> None:
    md = MarketDataGenerator("AAPL")
    md.on_quote(Decimal("100"), Decimal("101"), Decimal("10"), Decimal("5"))
    l1 = md.get_l1()
    assert isinstance(l1, QuoteL1)
    assert l1.bid == Decimal("100")
    assert l1.ask == Decimal("101")
    assert l1.spread == Decimal("1")
    assert l1.mid == Decimal("100.5")


def test_l2_none_before_snapshot() -> None:
    md = MarketDataGenerator("AAPL")
    assert md.get_l2() is None


def test_set_book_snapshot_and_l2() -> None:
    md = MarketDataGenerator("AAPL")
    snap = {
        "bids": [(Decimal("100"), Decimal("5"), 1)],
        "asks": [(Decimal("101"), Decimal("5"), 1)],
    }
    md.set_book_snapshot(snap)
    l2 = md.get_l2(5)
    assert isinstance(l2, QuoteL2)
    assert len(l2.bids) == 1
    assert l2.bids[0][0] == Decimal("100")
    # Levels slicing honoured
    assert len(md.get_l2(0).bids) == 0


def test_on_trade_tape_and_vwap() -> None:
    md = MarketDataGenerator("AAPL")
    md.on_trade(_trade(Decimal("100"), Decimal("10")))
    md.on_trade(_trade(Decimal("110"), Decimal("10")))
    tape = md.trade_tape()
    assert len(tape) == 2
    vwap = md.vwap(window_minutes=60)
    assert vwap is not None
    assert abs(vwap - Decimal("105")) < Decimal("1e-9")


def test_vwap_empty_window() -> None:
    md = MarketDataGenerator("AAPL")
    assert md.vwap() is None


def test_twap() -> None:
    md = MarketDataGenerator("AAPL")
    md.on_trade(_trade(Decimal("100"), Decimal("1")))
    md.on_trade(_trade(Decimal("200"), Decimal("1")))
    twap = md.twap(window_minutes=60)
    assert twap is not None
    assert abs(twap - Decimal("150")) < Decimal("1e-9")


def test_vwap_window_expiry() -> None:
    md = MarketDataGenerator("AAPL")
    old = datetime.now(UTC) - timedelta(minutes=10)
    md.on_trade(_trade(Decimal("100"), Decimal("5"), ts=old))
    md.on_trade(_trade(Decimal("200"), Decimal("5")))
    # Only the recent trade is within the 1-minute window
    vwap = md.vwap(window_minutes=1)
    assert abs(vwap - Decimal("200")) < Decimal("1e-9")


def test_build_ohlcv_empty() -> None:
    md = MarketDataGenerator("AAPL")
    now = datetime.now(UTC)
    assert md.build_ohlcv(now, now + timedelta(minutes=1)) is None


def test_build_ohlcv() -> None:
    md = MarketDataGenerator("AAPL")
    start = datetime.now(UTC)
    end = start + timedelta(minutes=1)
    md.on_trade(_trade(Decimal("100"), Decimal("2"), ts=start + timedelta(seconds=5)))
    md.on_trade(_trade(Decimal("120"), Decimal("2"), ts=start + timedelta(seconds=10)))
    md.on_trade(_trade(Decimal("90"), Decimal("2"), ts=start + timedelta(seconds=20)))
    md.on_trade(_trade(Decimal("110"), Decimal("2"), ts=start + timedelta(seconds=30)))
    bar = md.build_ohlcv(start, end)
    assert isinstance(bar, OHLCVBar)
    assert bar.open == Decimal("100")
    assert bar.high == Decimal("120")
    assert bar.low == Decimal("90")
    assert bar.close == Decimal("110")
    assert bar.volume == Decimal("8")
    assert bar.trade_count == 4


def test_snapshot_serialization() -> None:
    md = MarketDataGenerator("AAPL")
    md.on_quote(Decimal("100"), Decimal("101"), Decimal("10"), Decimal("5"))
    snap = md.snapshot()
    assert snap["symbol"] == "AAPL"
    assert snap["tape_size"] == 0
