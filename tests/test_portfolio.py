"""Tests for the Portfolio aggregate model."""

from __future__ import annotations

from decimal import Decimal

from exchange.domain.models.account import Account
from exchange.domain.models.portfolio import Portfolio


def _account(account_id: str, sym: str, qty: Decimal, avg: Decimal) -> Account:
    acct = Account(account_id=account_id, cash_balance=Decimal("1_000_000"))
    pos = acct.get_position(sym)
    pos.apply_fill("BUY", qty, avg)
    # Mark to a market price so unrealized PnL is non-zero
    pos.update_market_price(avg + Decimal("1"))
    return acct


def test_add_account_and_equity() -> None:
    p = Portfolio(name="test")
    a = _account("a1", "AAPL", Decimal("10"), Decimal("100"))
    p.add_account(a)
    assert "a1" in p.accounts
    # equity = cash + position value
    assert p.total_equity == Decimal("1_000_000") + Decimal("10") * Decimal("101")


def test_aggregated_pnl() -> None:
    p = Portfolio()
    p.add_account(_account("a1", "AAPL", Decimal("10"), Decimal("100")))
    p.add_account(_account("a2", "AAPL", Decimal("5"), Decimal("100")))
    assert p.total_unrealized_pnl == Decimal("15")
    assert p.total_realized_pnl == Decimal("0")


def test_aggregate_positions_combines_symbols() -> None:
    p = Portfolio()
    p.add_account(_account("a1", "AAPL", Decimal("10"), Decimal("100")))
    p.add_account(_account("a2", "AAPL", Decimal("5"), Decimal("200")))
    agg = p.aggregate_positions
    assert "AAPL" in agg
    # weighted avg price: (10*100 + 5*200) / 15
    assert agg["AAPL"].quantity == Decimal("15")
    expected_avg = (Decimal("10") * Decimal("100") + Decimal("5") * Decimal("200")) / Decimal("15")
    assert abs(agg["AAPL"].avg_price - expected_avg) < Decimal("1e-9")


def test_to_dict() -> None:
    p = Portfolio(name="serialize")
    out = p.to_dict()
    assert out["name"] == "serialize"
    assert out["base_currency"] == "USD"
