"""Latency simulation for QuantX HFT Simulator.

Models network delay, exchange delay, matching delay, packet loss, and
random jitter using configurable probability distributions. Designed to
wrap order submission and market data delivery to emulate realistic
latency profiles between strategy, gateway, and matching engine.
"""

from __future__ import annotations

import random
from collections.abc import Callable
from dataclasses import dataclass


@dataclass
class LatencyProfile:
    """Configurable latency parameters (all in microseconds)."""

    network_mean_us: float = 250.0
    network_jitter_us: float = 50.0
    exchange_mean_us: float = 100.0
    exchange_jitter_us: float = 25.0
    matching_mean_us: float = 25.0
    matching_jitter_us: float = 10.0
    packet_loss_prob: float = 0.0
    min_latency_us: float = 1.0
    max_latency_us: float = 10_000.0
    seed: int | None = None


class LatencyModel:
    """Samples latency from a profile and decides packet loss.

    Uses a Gaussian around each stage mean with clamped jitter. The
    total one-way latency is the sum of network + exchange + matching.
    """

    def __init__(self, profile: LatencyProfile) -> None:
        self.profile = profile
        if profile.seed is not None:
            self._rng = random.Random(profile.seed)
        else:
            self._rng = random.Random()

    def _sample(self, mean: float, jitter: float) -> float:
        """Gaussian sample clamped to [min, max] profile bounds."""
        val = self._rng.gauss(mean, jitter)
        return max(self.profile.min_latency_us, min(self.profile.max_latency_us, val))

    def one_way_latency_us(self) -> float:
        """Total one-way latency across all stages (microseconds)."""
        net = self._sample(self.profile.network_mean_us, self.profile.network_jitter_us)
        exc = self._sample(self.profile.exchange_mean_us, self.profile.exchange_jitter_us)
        mat = self._sample(self.profile.matching_mean_us, self.profile.matching_jitter_us)
        return net + exc + mat

    def round_trip_us(self) -> float:
        """Round-trip latency (2x one-way)."""
        return 2.0 * self.one_way_latency_us()

    def is_lost(self) -> bool:
        """Whether a packet is dropped (for resend/timeout logic)."""
        return self._rng.random() < self.profile.packet_loss_prob

    def jitter_us(self) -> float:
        """Standalone jitter sample for visualization."""
        return abs(self._rng.gauss(0, self.profile.network_jitter_us))


class LatencySimulator:
    """Applies a latency model to order/market-data delivery.

    Wraps a submit callback; the wrapped call returns the same result
    but is deferred by the sampled latency (in a real async loop). For
    synchronous simulation we expose the sampled delay so the caller can
    decide whether to defer via a scheduler.
    """

    def __init__(self, model: LatencyModel) -> None:
        self.model = model

    def wrap_submit(
        self, submit_fn: Callable[..., object], *args: object, **kwargs: object
    ) -> tuple[bool, float]:
        """Return (should_deliver, delay_us) for a submit attempt."""
        if self.model.is_lost():
            return (False, 0.0)
        return (True, self.model.one_way_latency_us())

    def wrap_market_data(self) -> tuple[bool, float]:
        """Return (should_deliver, delay_us) for a market data push."""
        if self.model.is_lost():
            return (False, 0.0)
        return (True, self.model.one_way_latency_us())
