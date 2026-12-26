"""Unit tests for model-based advisory speed inversion."""

from __future__ import annotations

from pathlib import Path
import sys

import pytest

ROOT_DIR = Path(__file__).resolve().parents[2]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from netra.safety.advisory_speed import calculate_advisory_speed
from netra.safety.stopping_distance import calculate_stopping_distance


def test_advisory_speed_inversion_roundtrip() -> None:
    sight_m = 65.0
    margin_m = 5.0
    reaction_s = 1.5
    friction = 0.45

    adv = calculate_advisory_speed(
        available_sight_distance_m=sight_m,
        reaction_time_s=reaction_s,
        friction_coefficient=friction,
        extra_safety_margin_m=margin_m,
    )
    assert adv.available is True
    assert adv.advisory_speed_mps is not None
    assert adv.advisory_speed_kmh is not None

    ssd_res = calculate_stopping_distance(
        speed_mps=adv.advisory_speed_mps,
        reaction_time_s=reaction_s,
        friction_coefficient=friction,
        available_sight_distance_m=sight_m,
    )
    assert ssd_res.stopping_distance_m == pytest.approx(sight_m - margin_m, rel=1e-6)


def test_advisory_speed_increases_with_sight_distance() -> None:
    sights = [30.0, 50.0, 80.0, 120.0]
    speeds = [
        calculate_advisory_speed(s, 1.5, 0.5, 5.0).advisory_speed_mps
        for s in sights
    ]
    assert all(s is not None for s in speeds)
    assert all(speeds[i] < speeds[i + 1] for i in range(len(speeds) - 1))


def test_advisory_speed_zero_when_margin_exhausts_sight() -> None:
    adv = calculate_advisory_speed(
        available_sight_distance_m=20.0,
        reaction_time_s=1.5,
        friction_coefficient=0.5,
        extra_safety_margin_m=25.0,
    )
    assert adv.available is True
    assert adv.advisory_speed_mps == pytest.approx(0.0)
    assert adv.advisory_speed_kmh == pytest.approx(0.0)


def test_advisory_speed_rejects_invalid_inputs() -> None:
    assert calculate_advisory_speed(0.0, 1.5, 0.5).available is False
    assert calculate_advisory_speed(50.0, -0.5, 0.5).available is False
    assert calculate_advisory_speed(50.0, 1.5, 0.0).available is False
    assert calculate_advisory_speed(50.0, 1.5, 0.5, extra_safety_margin_m=-2.0).available is False
