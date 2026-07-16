"""Tests for the REST API adapter (FastAPI)."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient

from api.rest_api import RestApi, RestApiDeps


def test_deps_dataclass_constructable() -> None:
    deps = RestApiDeps(
        submit_order=lambda o: [],
        cancel_order=lambda i: None,
        get_book=lambda s: None,
        get_trades=lambda s, n: [],
        get_pnl=lambda a: Decimal("0"),
        get_positions=lambda a: {},
        get_analytics=lambda: {},
    )
    assert deps.submit_order is not None


def _make_deps() -> RestApiDeps:
    """Build an in-memory RestApiDeps for the test client."""
    state: dict[str, Any] = {
        "orders": [],
        "cancelled": [],
        "book": {"symbol": "AAPL", "bids": [], "asks": []},
    }

    def submit_order(order):
        state["orders"].append(order)
        return []

    def cancel_order(order_id):
        if order_id == "missing":
            return None
        state["cancelled"].append(order_id)
        return object()

    def get_book(symbol):
        if symbol != "AAPL":
            return None
        return state["book"]

    def get_trades(symbol, limit=None):
        return [{"symbol": symbol, "price": "100", "quantity": "1"}]

    def get_pnl(account_id):
        return Decimal("123.45")

    def get_positions(account_id):
        return {"AAPL": {"quantity": "10"}}

    def get_analytics():
        return {"sharpe": 1.5}

    return RestApiDeps(
        submit_order=submit_order,
        cancel_order=cancel_order,
        get_book=get_book,
        get_trades=get_trades,
        get_pnl=get_pnl,
        get_positions=get_positions,
        get_analytics=get_analytics,
    )


@pytest.fixture
def client() -> TestClient:
    api = RestApi(_make_deps())
    assert api.app is not None
    return TestClient(api.app)


def test_post_limit_order(client) -> None:
    resp = client.post(
        "/orders",
        json={
            "symbol": "AAPL",
            "side": "BUY",
            "order_type": "LIMIT",
            "quantity": "10",
            "price": "100.5",
            "account_id": "acc-1",
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert "order_id" in body
    assert body["trades"] == 0


def test_post_market_order(client) -> None:
    resp = client.post(
        "/orders",
        json={
            "symbol": "AAPL",
            "side": "SELL",
            "order_type": "MARKET",
            "quantity": "5",
            "account_id": "acc-1",
        },
    )
    assert resp.status_code == 200
    assert resp.json()["trades"] == 0


def test_post_order_invalid_enum(client) -> None:
    resp = client.post(
        "/orders",
        json={
            "symbol": "AAPL",
            "side": "SIDEWAYS",
            "order_type": "LIMIT",
            "quantity": "10",
            "price": "100.5",
            "account_id": "acc-1",
        },
    )
    assert resp.status_code == 400


def test_cancel_existing(client) -> None:
    resp = client.request("DELETE", "/cancel", json={"order_id": "x1"})
    assert resp.status_code == 200
    assert resp.json()["cancelled"] == "x1"


def test_cancel_missing(client) -> None:
    resp = client.request("DELETE", "/cancel", json={"order_id": "missing"})
    assert resp.status_code == 404


def test_get_book(client) -> None:
    resp = client.get("/book/AAPL")
    assert resp.status_code == 200
    assert resp.json()["symbol"] == "AAPL"


def test_get_book_unknown(client) -> None:
    resp = client.get("/book/UNKNOWN")
    assert resp.status_code == 404


def test_get_trades(client) -> None:
    resp = client.get("/trades/AAPL?limit=5")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)
    assert resp.json()[0]["symbol"] == "AAPL"


def test_get_pnl(client) -> None:
    resp = client.get("/pnl/acc-1")
    assert resp.status_code == 200
    assert resp.json()["account_id"] == "acc-1"
    assert resp.json()["pnl"] == "123.45"


def test_get_positions(client) -> None:
    resp = client.get("/positions/acc-1")
    assert resp.status_code == 200
    assert "AAPL" in resp.json()["positions"]


def test_get_analytics(client) -> None:
    resp = client.get("/analytics")
    assert resp.status_code == 200
    assert resp.json()["sharpe"] == 1.5
