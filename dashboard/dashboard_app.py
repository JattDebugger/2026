"""Interactive dashboard for QuantX HFT Simulator.

A Dash application presenting live order book, depth chart, candlestick
chart, trade tape, PnL, inventory, spread, latency histogram, heatmaps,
and volume profile in a dark theme. Consumes a MarketDataGenerator and
analytics feed.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

# Dash / Plotly are optional at import time for headless environments.
try:
    import plotly.graph_objects as go
    from dash import Dash, dcc, html
    from dash.dependencies import Input, Output

    _DASH_AVAILABLE = True
except Exception:  # pragma: no cover - optional dependency
    _DASH_AVAILABLE = False


DARK_BG = "#0e1117"
DARK_PAPER = "#161b22"
ACCENT = "#58a6ff"
BID_COLOR = "#3fb950"
ASK_COLOR = "#f85149"


@dataclass
class DashboardFeed:
    """Snapshot provider interface the dashboard polls."""

    get_l1: Callable[[], dict | None] = lambda: None
    get_l2: Callable[[int], dict | None] = lambda n: None
    get_tape: Callable[[int], list[dict]] = lambda n: []
    get_pnl: Callable[[], Decimal] = lambda: Decimal("0")
    get_inventory: Callable[[], Decimal] = lambda: Decimal("0")
    get_latencies: Callable[[], list[float]] = lambda: []
    get_ohlcv: Callable[[], list[dict]] = lambda: []


class Dashboard:
    """Dark-themed Dash dashboard for live trading visualization."""

    def __init__(self, feed: DashboardFeed, title: str = "QuantX HFT") -> None:
        self.feed = feed
        self.title = title
        self.app: Any | None = None
        if _DASH_AVAILABLE:
            self._build()

    def _build(self) -> None:
        app = Dash(__name__)
        app.layout = html.Div(
            style={"backgroundColor": DARK_BG, "color": "#c9d1d9", "fontFamily": "monospace"},
            children=[
                html.H1(self.title, style={"color": ACCENT, "padding": "10px"}),
                html.Div(
                    id="metrics-row",
                    style={"display": "flex", "gap": "10px", "padding": "10px"},
                ),
                html.Div(
                    style={"display": "grid", "gridTemplateColumns": "1fr 1fr", "gap": "10px"},
                    children=[
                        dcc.Graph(id="depth-chart", style={"backgroundColor": DARK_PAPER}),
                        dcc.Graph(id="candlestick", style={"backgroundColor": DARK_PAPER}),
                        dcc.Graph(id="trade-tape", style={"backgroundColor": DARK_PAPER}),
                        dcc.Graph(id="latency-hist", style={"backgroundColor": DARK_PAPER}),
                    ],
                ),
                dcc.Interval(id="refresh", interval=1000, n_intervals=0),
            ],
        )

        @app.callback(
            [
                Output("metrics-row", "children"),
                Output("depth-chart", "figure"),
                Output("candlestick", "figure"),
                Output("trade-tape", "figure"),
                Output("latency-hist", "figure"),
            ],
            [Input("refresh", "n_intervals")],
        )
        def _update(_: int):
            return self._render()

        self.app = app

    def _render(self):
        """Build all figures from the feed (headless-safe)."""
        l1 = self.feed.get_l1() or {}
        pnl = self.feed.get_pnl()
        inv = self.feed.get_inventory()
        metrics = html.Div(
            [
                html.Span(f"PnL: {pnl}  ", style={"color": BID_COLOR}),
                html.Span(f"Inv: {inv}  ", style={"color": ACCENT}),
                html.Span(f"Bid: {l1.get('bid')}  Ask: {l1.get('ask')}"),
            ]
        )
        depth = self._depth_figure()
        candle = self._candle_figure()
        tape = self._tape_figure()
        lat = self._latency_figure()
        return metrics, depth, candle, tape, lat

    def _depth_figure(self):
        fig = go.Figure()
        l2 = self.feed.get_l2(10) or {"bids": [], "asks": []}
        bids = l2.get("bids", [])
        asks = l2.get("asks", [])
        if bids:
            prices = [float(p) for p, _ in bids]
            sizes = [float(s) for _, s in bids]
            fig.add_trace(
                go.Scatter(
                    x=prices, y=sizes, fill="tozeroy", line={"color": BID_COLOR}, name="Bids"
                )
            )
        if asks:
            prices = [float(p) for p, _ in asks]
            sizes = [float(s) for _, s in asks]
            fig.add_trace(
                go.Scatter(
                    x=prices, y=sizes, fill="tozeroy", line={"color": ASK_COLOR}, name="Asks"
                )
            )
        fig.update_layout(paper_bgcolor=DARK_PAPER, plot_bgcolor=DARK_BG, font={"color": "#c9d1d9"})
        return fig

    def _candle_figure(self):
        fig = go.Figure()
        bars = self.feed.get_ohlcv()
        if bars:
            fig.add_trace(
                go.Candlestick(
                    open=[float(b["open"]) for b in bars],
                    high=[float(b["high"]) for b in bars],
                    low=[float(b["low"]) for b in bars],
                    close=[float(b["close"]) for b in bars],
                )
            )
        fig.update_layout(paper_bgcolor=DARK_PAPER, plot_bgcolor=DARK_BG, font={"color": "#c9d1d9"})
        return fig

    def _tape_figure(self):
        fig = go.Figure()
        tape = self.feed.get_tape(50)
        if tape:
            prices = [float(t["price"]) for t in tape]
            fig.add_trace(go.Scatter(y=prices, mode="lines", line={"color": ACCENT}))
        fig.update_layout(paper_bgcolor=DARK_PAPER, plot_bgcolor=DARK_BG, font={"color": "#c9d1d9"})
        return fig

    def _latency_figure(self):
        fig = go.Figure()
        lats = self.feed.get_latencies()
        if lats:
            fig.add_trace(go.Histogram(x=lats, marker_color=ACCENT))
        fig.update_layout(paper_bgcolor=DARK_PAPER, plot_bgcolor=DARK_BG, font={"color": "#c9d1d9"})
        return fig

    def run(self, host: str = "127.0.0.1", port: int = 8050, debug: bool = False) -> None:
        """Launch the Dash server."""
        if self.app is None:
            raise RuntimeError("Dash is not available in this environment")
        self.app.run(host=host, port=port, debug=debug)
