"""End-to-end integration test for the exchange + risk + analytics."""

from __future__ import annotations

from decimal import Decimal

from analytics.analytics_engine import AnalyticsEngine
from exchange.core.exchange import Exchange, SymbolConfig
from exchange.domain.models.enums import OrderSide
from exchange.domain.models.order import Order
from risk.risk_engine import RiskEngine, RiskLimits


def test_full_session_flow() -> None:
    # Wire exchange -> risk -> analytics
    risk = RiskEngine()
    risk.register_account("acc1", Decimal("1_000_000"))
    risk.set_limits(RiskLimits(account_id="acc1"))
    alerts = []

    def _on_trade(trade):
        # Build execution for the buy side and update risk
        from exchange.domain.models.execution import Execution

        ex = Execution(
            order_id=trade.buy_order_id,
            symbol=trade.symbol,
            side=OrderSide.BUY,
            price=trade.price,
            quantity=trade.quantity,
            account_id=trade.buy_account_id,
            trade_id=trade.trade_id,
        )
        risk.apply_execution(ex)

    def _on_alert(a):
        alerts.append(a)

    risk._on_alert = _on_alert

    ex = Exchange(on_trade=_on_trade)
    ex.add_symbol(SymbolConfig("AAPL", tick_size=Decimal("0.01"), fee_rate=Decimal("0.0005")))
    ex.open_market()

    # Seed sells
    for i in range(10):
        ex.submit_order(
            Order.create_limit(
                "AAPL",
                OrderSide.SELL,
                Decimal("100"),
                Decimal("100.00") + Decimal(str(i)) * Decimal("0.01"),
                "acc2",
            )
        )
    # Aggressive buy sweeps
    trades = ex.submit_order(Order.create_market("AAPL", OrderSide.BUY, Decimal("550"), "acc1"))
    assert len(trades) == 6  # 10*100=1000 available, 550 fills across 6 levels (100*5 + 50)
    assert risk.inventory("acc1", "AAPL") == Decimal("550")

    # Analytics
    eng = AnalyticsEngine()
    pnl_series = [risk.unrealized_pnl("acc1")]
    report = eng.full_report(pnl_series, trades, [250.0, 300.0, 275.0])
    assert report.trades == 6
    assert report.avg_latency_us > 0
