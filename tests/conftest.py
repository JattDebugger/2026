"""Shared pytest fixtures for QuantX HFT Simulator tests."""

from __future__ import annotations

from decimal import Decimal

import pytest

from exchange.core.exchange import Exchange, SymbolConfig
from exchange.domain.models.enums import OrderSide
from exchange.domain.models.order import Order
from orderbook.models.order_book import LimitOrderBook


@pytest.fixture
def symbol() -> str:
    return "AAPL"


@pytest.fixture
def lob(symbol: str) -> LimitOrderBook:
    return LimitOrderBook(symbol)


@pytest.fixture
def exchange(symbol: str) -> Exchange:
    ex = Exchange()
    ex.add_symbol(
        SymbolConfig(
            symbol=symbol,
            tick_size=Decimal("0.01"),
            fee_rate=Decimal("0.0005"),
        )
    )
    ex.open_market()
    return ex


@pytest.fixture
def buy_limit():
    def _make(
        price: Decimal = Decimal("100.00"),
        qty: Decimal = Decimal("100"),
        account: str = "acc-1",
    ) -> Order:
        return Order.create_limit(
            symbol="AAPL",
            side=OrderSide.BUY,
            quantity=qty,
            price=price,
            account_id=account,
        )

    return _make


@pytest.fixture
def sell_limit():
    def _make(
        price: Decimal = Decimal("101.00"),
        qty: Decimal = Decimal("100"),
        account: str = "acc-2",
    ) -> Order:
        return Order.create_limit(
            symbol="AAPL",
            side=OrderSide.SELL,
            quantity=qty,
            price=price,
            account_id=account,
        )

    return _make
