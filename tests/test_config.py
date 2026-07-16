"""Tests for the configuration system."""

from __future__ import annotations

from decimal import Decimal

from latency.latency_models import LatencyProfile

from config.config_loader import (
    AssetConfig,
    LatencyConfig,
    SimulationConfig,
    default_config,
    load_config,
    write_default_config,
)


def test_default_config_builds() -> None:
    cfg = default_config()
    assert len(cfg.assets) == 2
    assert cfg.assets[0].symbol == "AAPL"
    assert len(cfg.risk) == 2
    assert cfg.latency.network_mean_us > 0


def test_asset_config_defaults() -> None:
    a = AssetConfig(symbol="BTC-USD")
    assert a.tick_size == Decimal("0.01")
    assert a.fee_rate == Decimal("0.0005")


def test_latency_config_to_profile() -> None:
    lc = LatencyConfig(network_mean_us=200.0, packet_loss_prob=0.01, seed=7)
    profile = lc.to_profile()
    assert isinstance(profile, LatencyProfile)
    assert profile.network_mean_us == 200.0
    assert profile.packet_loss_prob == 0.01
    assert profile.seed == 7


def test_simulation_config_roundtrip(tmp_path) -> None:
    cfg = default_config()
    path = tmp_path / "cfg.yaml"
    write_default_config(str(path))
    loaded = load_config(str(path))
    assert isinstance(loaded, SimulationConfig)
    assert len(loaded.assets) == len(cfg.assets)
    # Decimal fields survive YAML round-trip
    assert loaded.assets[0].tick_size == Decimal("0.01")
