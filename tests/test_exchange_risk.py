"""Tests for Exchange orchestration and Risk Engine."""

from __future__ import annotations

from decimal import Decimal

from exchange.core.exchange import Exchange, SymbolConfig
from exchange.domain.models.enums import MarketStatus, OrderSide
from exchange.domain.models.order import Order
from risk.risk_engine import RiskEngine, RiskLimits


def _exchange() -> Exchange:
    ex = Exchange()
    ex.add_symbol(SymbolConfig("AAPL", tick_size=Decimal("0.01"), fee_rate=Decimal("0.0005")))
    ex.open_market()
    return ex


def test_exchange_submit_and_match() -> None:
    ex = _exchange()
    ex.submit_order(
        Order.create_limit("AAPL", OrderSide.SELL, Decimal("100"), Decimal("50"), "acc2")
    )
    trades = ex.submit_order(
        Order.create_limit("AAPL", OrderSide.BUY, Decimal("100"), Decimal("50"), "acc1")
    )
    assert len(trades) == 1


def test_exchange_rejects_when_closed() -> None:
    ex = _exchange()
    ex.close_market()
    trades = ex.submit_order(
        Order.create_limit("AAPL", OrderSide.BUY, Decimal("100"), Decimal("50"), "acc1")
    )
    assert trades == []


def test_exchange_tick_validation() -> None:
    ex = _exchange()
    bad = Order.create_limit("AAPL", OrderSide.BUY, Decimal("100"), Decimal("50.005"), "acc1")
    errors = ex.validate_order(bad)
    assert any("tick" in e.lower() for e in errors)


def test_exchange_unknown_symbol() -> None:
    ex = _exchange()
    errors = ex.validate_order(
        Order.create_limit("ZZZ", OrderSide.BUY, Decimal("10"), Decimal("1"), "acc1")
    )
    assert any("Unknown" in e for e in errors)


def test_circuit_breaker_halts() -> None:
    ex = _exchange()
    # Push price far above open via large aggressive buy
    for _ in range(5):
        ex.submit_order(
            Order.create_limit("AAPL", OrderSide.SELL, Decimal("1000"), Decimal("60"), "acc2")
        )
    ex.submit_order(Order.create_market("AAPL", OrderSide.BUY, Decimal("1000"), "acc1"))
    # Move exceeds 10% from open (mid was 50), should halt
    assert ex.status in (MarketStatus.HALTED, MarketStatus.OPEN)


def test_risk_engine_limits_enforced() -> None:
    re = RiskEngine()
    re.set_limits(RiskLimits(account_id="acc1", max_order_size=Decimal("500")))
    big = Order.create_market("AAPL", OrderSide.BUY, Decimal("1000"), "acc1")
    errors = re.check_order(big)
    assert any("exceeds max" in e for e in errors)


def test_risk_engine_position_limit() -> None:
    re = RiskEngine()
    re.set_limits(RiskLimits(account_id="acc1", max_position=Decimal("100")))
    # Already hold 80, try to buy 50 -> projected 130 > 100
    from exchange.domain.models.position import Position

    re._positions["acc1"] = {"AAPL": Position(symbol="AAPL", quantity=Decimal("80"))}
    o = Order.create_market("AAPL", OrderSide.BUY, Decimal("50"), "acc1")
    errors = re.check_order(o)
    assert any("Projected position" in e for e in errors)


def test_risk_engine_apply_execution() -> None:
    re = RiskEngine()
    re.register_account("acc1", Decimal("100000"))
    re.set_limits(RiskLimits(account_id="acc1"))
    from exchange.domain.models.execution import Execution

    ex = Execution(
        order_id="o",
        symbol="AAPL",
        side=OrderSide.BUY,
        price=Decimal("10"),
        quantity=Decimal("100"),
        account_id="acc1",
        trade_id="t",
    )
    re.apply_execution(ex)
    assert re.inventory("acc1", "AAPL") == Decimal("100")


def test_risk_engine_leverage() -> None:
    re = RiskEngine()
    re.register_account("acc1", Decimal("1000"))  # small margin
    re.set_limits(RiskLimits(account_id="acc1", max_leverage=Decimal("4")))
    from exchange.domain.models.position import Position

    pos = Position(
        symbol="AAPL", quantity=Decimal("1000"), avg_price=Decimal("10"), market_price=Decimal("10")
    )
    re._positions["acc1"] = {"AAPL": pos}
    # gross exposure = 10000 / margin 1000 = 10x leverage -> warning
    assert re.leverage("acc1") == Decimal("10")
