"""REST API for QuantX HFT Simulator (FastAPI).

Exposes endpoints for order submission/cancellation, book queries,
trade tape, PnL, positions, and analytics. Designed as a thin adapter
over the Exchange and AnalyticsEngine so the simulation can be driven
and inspected over HTTP.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from exchange.domain.models.enums import OrderSide, OrderType, TimeInForce
from exchange.domain.models.order import Order

# FastAPI is optional at import time for headless environments.
try:
    from fastapi import FastAPI, HTTPException
    from pydantic import BaseModel

    _FASTAPI_AVAILABLE = True
except Exception:  # pragma: no cover
    _FASTAPI_AVAILABLE = False


if _FASTAPI_AVAILABLE:

    class OrderRequest(BaseModel):
        """HTTP request body for submitting an order."""

        symbol: str
        side: str
        order_type: str = "LIMIT"
        quantity: str
        price: str | None = None
        stop_price: str | None = None
        time_in_force: str = "GTC"
        account_id: str
        client_order_id: str | None = None

    class CancelRequest(BaseModel):
        """HTTP request body for cancellation."""

        order_id: str


@dataclass
class RestApiDeps:
    """Dependencies injected into the REST API."""

    submit_order: Callable[[Order], list[Any]]
    cancel_order: Callable[[str], Any | None]
    get_book: Callable[[str], dict[str, Any]]
    get_trades: Callable[[str, int | None], list[Any]]
    get_pnl: Callable[[str], Decimal]
    get_positions: Callable[[str], dict[str, Any]]
    get_analytics: Callable[[], dict[str, Any]]


class RestApi:
    """FastAPI application factory."""

    def __init__(self, deps: RestApiDeps, title: str = "QuantX HFT REST API") -> None:
        self.deps = deps
        self.app: Any | None = None
        if _FASTAPI_AVAILABLE:
            self._build(title)

    def _build(self, title: str) -> None:
        app = FastAPI(title=title)

        @app.post("/orders")
        def post_order(req: OrderRequest) -> dict[str, Any]:
            try:
                side = OrderSide(req.side.upper())
                otype = OrderType(req.order_type.upper())
                tif = TimeInForce(req.time_in_force.upper())
            except (KeyError, ValueError) as e:
                raise HTTPException(status_code=400, detail=f"Invalid enum: {e}") from e
            order = Order(
                symbol=req.symbol,
                side=side,
                order_type=otype,
                quantity=Decimal(req.quantity),
                price=Decimal(req.price) if req.price else None,
                stop_price=Decimal(req.stop_price) if req.stop_price else None,
                time_in_force=tif,
                account_id=req.account_id,
                client_order_id=req.client_order_id,
            )
            trades = self.deps.submit_order(order)
            return {"order_id": order.order_id, "trades": len(trades)}

        @app.delete("/cancel")
        def delete_order(req: CancelRequest) -> dict[str, Any]:
            removed = self.deps.cancel_order(req.order_id)
            if removed is None:
                raise HTTPException(status_code=404, detail="Order not found")
            return {"cancelled": req.order_id}

        @app.get("/book/{symbol}")
        def get_book(symbol: str, levels: int = 10) -> dict[str, Any]:
            snapshot = self.deps.get_book(symbol)
            if snapshot is None:
                raise HTTPException(status_code=404, detail="Unknown symbol")
            return snapshot

        @app.get("/trades/{symbol}")
        def get_trades(symbol: str, limit: int = 100) -> list[Any]:
            return self.deps.get_trades(symbol, limit)

        @app.get("/pnl/{account_id}")
        def get_pnl(account_id: str) -> dict[str, Any]:
            return {"account_id": account_id, "pnl": str(self.deps.get_pnl(account_id))}

        @app.get("/positions/{account_id}")
        def get_positions(account_id: str) -> dict[str, Any]:
            return {"account_id": account_id, "positions": self.deps.get_positions(account_id)}

        @app.get("/analytics")
        def get_analytics() -> dict[str, Any]:
            return self.deps.get_analytics()

        self.app = app

    def run(self, host: str = "127.0.0.1", port: int = 8000) -> None:
        """Launch the REST server via uvicorn."""
        if self.app is None:
            raise RuntimeError("FastAPI is not available in this environment")
        import uvicorn

        uvicorn.run(self.app, host=host, port=port)
