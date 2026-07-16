"""Tests for the Dash dashboard (headless rendering)."""

from __future__ import annotations

from decimal import Decimal

import pytest

pytest.importorskip("dash")

from dashboard.dashboard_app import DARK_BG, Dashboard, DashboardFeed


def _feed_with_data() -> DashboardFeed:
    return DashboardFeed(
        get_l1=lambda: {"bid": Decimal("100"), "ask": Decimal("101")},
        get_pnl=lambda: Decimal("5"),
        get_inventory=lambda: Decimal("3"),
        get_l2=lambda n: {
            "bids": [(Decimal("100"), Decimal("5"))],
            "asks": [(Decimal("101"), Decimal("5"))],
        },
        get_tape=lambda n: [{"price": 100.5}],
        get_latencies=lambda: [1.0, 2.0, 3.0],
        get_ohlcv=lambda: [
            {"open": 1, "high": 2, "low": 0.5, "close": 1.5},
        ],
    )


def _feed_empty() -> DashboardFeed:
    return DashboardFeed()


def test_dashboard_builds_app() -> None:
    dash = Dashboard(_feed_empty())
    assert dash.app is not None


def test_render_empty_feed() -> None:
    dash = Dashboard(_feed_empty())
    metrics, depth, candle, tape, lat = dash._render()
    assert metrics is not None
    assert depth is not None
    assert candle is not None
    assert tape is not None
    assert lat is not None


def test_render_with_data() -> None:
    dash = Dashboard(_feed_with_data())
    metrics, depth, candle, tape, lat = dash._render()
    assert metrics is not None
    # depth chart should have bid/ask traces populated
    assert len(depth.data) == 2
    # candlestick trace present
    assert len(candle.data) == 1
    # latency histogram present
    assert len(lat.data) == 1


def test_constants_defined() -> None:
    assert DARK_BG.startswith("#")
