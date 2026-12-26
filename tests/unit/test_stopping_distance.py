"""Unit tests for physics-informed stopping sight distance calculations."""

from __future__ import annotations

from pathlib import Path
import sys

import pytest

ROOT_DIR = Path(__file__).resolve().parents[2]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from netra.safety.models import StoppingMarginState
from netra.safety.stopping_distance import (
    calculate_stopping_distance,
    kmh_to_mps,
    mps_to_kmh,
)


def test_unit_conversion_roundtrip() -> None:
    assert mps_to_kmh(10.0) == pytest.approx(36.0)
    assert kmh_to_mps(72.0) == pytest.approx(20.0)


def test_zero_speed_gives_zero_stopping_distance() -> None:
    res = calculate_stopping_distance(
        speed_mps=0.0,
        reaction_time_s=1.5,
        friction_coefficient=0.5,
        available_sight_distance_m=50.0,
    )
    assert res.reaction_distance_m == 0.0
    assert res.braking_distance_m == 0.0
    assert res.stopping_distance_m == 0.0
    assert res.stopping_margin_m == pytest.approx(50.0)
    assert res.state == StoppingMarginState.MARGIN_ADEQUATE


def test_known_value_calculation() -> None:
    # v = 20 m/s (72 km/h), t = 1.5 s, a = 5.0 m/s^2 -> SSD = 30 + 400/10 = 70 m
    res = calculate_stopping_distance(
        speed_mps=20.0,
        reaction_time_s=1.5,
        friction_coefficient=0.5,
        available_sight_distance_m=60.0,
        braking_deceleration_mps2=5.0,
    )
    assert res.reaction_distance_m == pytest.approx(30.0)
    assert res.braking_distance_m == pytest.approx(40.0)
    assert res.stopping_distance_m == pytest.approx(70.0)
    assert res.stopping_margin_m == pytest.approx(-10.0)
    assert res.state == StoppingMarginState.STOPPING_DISTANCE_EXCEEDS_SIGHT


def test_stopping_distance_monotonic_with_speed() -> None:
    speeds = [5.0, 10.0, 15.0, 20.0, 25.0]
    ssds = [
        calculate_stopping_distance(v, 1.5, 0.5, 200.0).stopping_distance_m
        for v in speeds
    ]
    assert all(ssds[i] < ssds[i + 1] for i in range(len(ssds) - 1))


def test_stopping_distance_increases_with_reaction_time() -> None:
    low_rt = calculate_stopping_distance(15.0, 1.0, 0.5, 100.0).stopping_distance_m
    high_rt = calculate_stopping_distance(15.0, 2.5, 0.5, 100.0).stopping_distance_m
    assert low_rt is not None and high_rt is not None
    assert high_rt > low_rt


def test_stopping_distance_increases_as_deceleration_decreases() -> None:
    high_f = calculate_stopping_distance(15.0, 1.5, 0.7, 100.0).stopping_distance_m
    low_f = calculate_stopping_distance(15.0, 1.5, 0.3, 100.0).stopping_distance_m
    assert high_f is not None and low_f is not None
    assert low_f > high_f


def test_low_margin_state() -> None:
    res = calculate_stopping_distance(
        speed_mps=10.0,
        reaction_time_s=1.0,
        friction_coefficient=0.5,
        available_sight_distance_m=25.0,
        low_margin_threshold_m=10.0,
        braking_deceleration_mps2=5.0,
    )
    # SSD = 10 + 100/10 = 20 m -> margin = 5 m < 10 m
    assert res.stopping_margin_m == pytest.approx(5.0)
    assert res.state == StoppingMarginState.MARGIN_LOW


def test_unavailable_speed_returns_unavailable_state() -> None:
    res = calculate_stopping_distance(
        speed_mps=None,
        reaction_time_s=1.5,
        friction_coefficient=0.5,
        available_sight_distance_m=50.0,
    )
    assert res.state == StoppingMarginState.UNAVAILABLE
    assert res.stopping_distance_m is None


def test_invalid_negative_inputs_raise() -> None:
    with pytest.raises(ValueError):
        calculate_stopping_distance(-5.0, 1.5, 0.5, 50.0)
    with pytest.raises(ValueError):
        calculate_stopping_distance(10.0, -1.0, 0.5, 50.0)
    with pytest.raises(ValueError):
        calculate_stopping_distance(10.0, 1.5, -0.4, 50.0)
    with pytest.raises(ValueError):
        calculate_stopping_distance(10.0, 1.5, 0.5, 0.0)
