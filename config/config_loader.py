"""Configuration system for QuantX HFT Simulator.

Loads and validates YAML configuration covering assets, fees, exchange
settings, strategies, risk limits, latency profiles, and dashboard
options. Uses Pydantic for schema validation and defaults.
"""

from __future__ import annotations

from decimal import Decimal

from latency.latency_models import LatencyProfile
from pydantic import BaseModel, Field


class AssetConfig(BaseModel):
    """Per-asset configuration."""

    symbol: str
    tick_size: Decimal = Decimal("0.01")
    fee_rate: Decimal = Decimal("0.0005")
    min_order_size: Decimal = Decimal("1")
    price_precision: int = 2
    maker_rebate: Decimal = Decimal("0.0002")
    circuit_breaker_pct: Decimal = Decimal("0.10")


class ExchangeConfig(BaseModel):
    """Exchange-wide configuration."""

    name: str = "QuantX"
    status: str = "PRE_OPEN"
    halt_on_circuit_breaker: bool = True
    auction_open: bool = True
    auction_close: bool = True


class StrategyConfig(BaseModel):
    """Strategy registration config."""

    name: str
    type: str
    symbol: str
    account_id: str
    params: dict[str, object] = Field(default_factory=dict)
    enabled: bool = True


class RiskConfig(BaseModel):
    """Risk configuration."""

    account_id: str
    max_position: Decimal = Decimal("100000")
    max_gross_exposure: Decimal = Decimal("1000000")
    max_leverage: Decimal = Decimal("4")
    max_daily_loss: Decimal = Decimal("50000")
    max_order_size: Decimal = Decimal("50000")
    liquidation_threshold: Decimal = Decimal("0.8")


class LatencyConfig(BaseModel):
    """Latency profile config."""

    network_mean_us: float = 250.0
    network_jitter_us: float = 50.0
    exchange_mean_us: float = 100.0
    exchange_jitter_us: float = 25.0
    matching_mean_us: float = 25.0
    matching_jitter_us: float = 10.0
    packet_loss_prob: float = 0.0
    seed: int | None = None

    def to_profile(self) -> LatencyProfile:
        return LatencyProfile(
            network_mean_us=self.network_mean_us,
            network_jitter_us=self.network_jitter_us,
            exchange_mean_us=self.exchange_mean_us,
            exchange_jitter_us=self.exchange_jitter_us,
            matching_mean_us=self.matching_mean_us,
            matching_jitter_us=self.matching_jitter_us,
            packet_loss_prob=self.packet_loss_prob,
            seed=self.seed,
        )


class DashboardConfig(BaseModel):
    """Dashboard configuration."""

    enabled: bool = True
    host: str = "127.0.0.1"
    port: int = 8050
    theme: str = "dark"
    refresh_ms: int = 1000


class SimulationConfig(BaseModel):
    """Top-level simulation configuration."""

    assets: list[AssetConfig] = Field(default_factory=list)
    exchange: ExchangeConfig = Field(default_factory=ExchangeConfig)
    strategies: list[StrategyConfig] = Field(default_factory=list)
    risk: list[RiskConfig] = Field(default_factory=list)
    latency: LatencyConfig = Field(default_factory=LatencyConfig)
    dashboard: DashboardConfig = Field(default_factory=DashboardConfig)
    seed: int = 42


def load_config(path: str) -> SimulationConfig:
    """Load and validate a YAML configuration file."""
    import yaml

    with open(path) as fh:
        raw = yaml.safe_load(fh)
    return SimulationConfig(**raw)


def default_config() -> SimulationConfig:
    """Return a built-in default configuration."""
    return SimulationConfig(
        assets=[
            AssetConfig(symbol="AAPL", tick_size=Decimal("0.01")),
            AssetConfig(symbol="BTC-USD", tick_size=Decimal("0.1")),
        ],
        strategies=[
            StrategyConfig(name="mm1", type="market_maker", symbol="AAPL", account_id="acc-1"),
            StrategyConfig(name="rand1", type="random", symbol="AAPL", account_id="acc-2"),
        ],
        risk=[
            RiskConfig(account_id="acc-1"),
            RiskConfig(account_id="acc-2"),
        ],
    )


def write_default_config(path: str) -> None:
    """Write the default configuration to a YAML file."""
    import yaml

    cfg = default_config()
    with open(path, "w") as fh:
        yaml.safe_dump(cfg.model_dump(mode="json"), fh, sort_keys=False)
