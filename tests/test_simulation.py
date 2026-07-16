"""Tests for the simulation engine."""

from __future__ import annotations

from config.config_loader import default_config
from simulation.simulation_engine import SimulationEngine, _build_strategy


def test_simulation_setup_and_run() -> None:
    cfg = default_config()
    sim = SimulationEngine(cfg)
    sim.setup()
    result = sim.run(ticks=500)
    assert result.orders_submitted >= 0
    assert result.report is not None
    assert result.report.total_pnl is not None


def test_simulation_benchmark() -> None:
    cfg = default_config()
    sim = SimulationEngine(cfg)
    sim.setup()
    stats = sim.benchmark(orders=5_000)
    assert stats["orders"] == 5_000
    assert stats["trades"] > 0
    assert stats["orders_per_sec"] > 0


def test_build_strategy_types() -> None:
    cfg_mm = default_config()
    cfg_mm.strategies = [
        type(cfg_mm.strategies[0])(
            name="mm",
            type="market_maker",
            symbol="AAPL",
            account_id="acc-1",
            params={"spread": 0.02, "order_size": 100},
        )
    ]
    strat = _build_strategy(cfg_mm.strategies[0], "AAPL", "acc-1")
    assert strat.symbol == "AAPL"

    # Unknown type raises
    from config.config_loader import StrategyConfig

    bad = StrategyConfig(name="x", type="does_not_exist", symbol="AAPL", account_id="acc-1")
    try:
        _build_strategy(bad, "AAPL", "acc-1")
        raise AssertionError("expected ValueError")
    except ValueError:
        pass
