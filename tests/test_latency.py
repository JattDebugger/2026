"""Tests for latency simulation models."""

from __future__ import annotations

from latency.latency_models import LatencyModel, LatencyProfile, LatencySimulator


def test_profile_defaults() -> None:
    p = LatencyProfile()
    assert p.network_mean_us == 250.0
    assert p.min_latency_us < p.max_latency_us


def test_model_deterministic_with_seed() -> None:
    a = LatencyModel(LatencyProfile(seed=123))
    b = LatencyModel(LatencyProfile(seed=123))
    assert a.one_way_latency_us() == b.one_way_latency_us()
    # bounded by profile
    v = a.one_way_latency_us()
    assert a.profile.min_latency_us <= v <= a.profile.max_latency_us


def test_model_random_without_seed() -> None:
    m = LatencyModel(LatencyProfile())  # seed=None -> system RNG
    v = m.one_way_latency_us()
    assert m.profile.min_latency_us <= v <= m.profile.max_latency_us


def test_round_trip() -> None:
    m = LatencyModel(LatencyProfile(seed=1))
    rt = m.round_trip_us()
    # round-trip is 2x a one-way sample, bounded by 2x profile bounds
    assert rt >= 2.0 * m.profile.min_latency_us
    assert rt <= 2.0 * m.profile.max_latency_us


def test_packet_loss() -> None:
    lost = LatencyModel(LatencyProfile(seed=1, packet_loss_prob=1.0))
    assert lost.is_lost() is True
    safe = LatencyModel(LatencyProfile(seed=1, packet_loss_prob=0.0))
    assert safe.is_lost() is False


def test_jitter_sample() -> None:
    m = LatencyModel(LatencyProfile(seed=5))
    j = m.jitter_us()
    assert j >= 0.0


def test_simulator_wraps() -> None:
    m = LatencyModel(LatencyProfile(seed=2, packet_loss_prob=0.0))
    sim = LatencySimulator(m)
    deliver, delay = sim.wrap_submit(lambda: 1)
    assert deliver is True
    assert delay >= 0.0
    d2, delay2 = sim.wrap_market_data()
    assert d2 is True
    assert delay2 >= 0.0


def test_simulator_packet_lost() -> None:
    m = LatencyModel(LatencyProfile(seed=2, packet_loss_prob=1.0))
    sim = LatencySimulator(m)
    deliver, delay = sim.wrap_submit(lambda: 1)
    assert deliver is False
    assert delay == 0.0
    d2, delay2 = sim.wrap_market_data()
    assert d2 is False
