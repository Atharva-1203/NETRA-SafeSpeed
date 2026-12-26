"""Unit tests for temporal conflict prediction."""

from __future__ import annotations

from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parents[2]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from netra.safety.conflict_predictor import VehicleApproachInput, predict_conflict
from netra.safety.models import ConflictCategory, RoadContext, StoppingMarginState


def _context() -> RoadContext:
    return RoadContext(
        scenario_id="test_conflict",
        available_sight_distance_m=60.0,
        hazard_zone_start_m=80.0,
        hazard_zone_end_m=120.0,
        conflict_point_m=100.0,
        friction_coefficient=0.5,
        reaction_time_s=1.5,
    )


def test_overlapping_eta_triggers_potential_conflict() -> None:
    veh_a = VehicleApproachInput("a1", position_m=40.0, speed_mps=10.0, direction=1)
    veh_b = VehicleApproachInput("b1", position_m=160.0, speed_mps=10.0, direction=-1)
    res = predict_conflict(veh_a, veh_b, _context())
    assert res.category == ConflictCategory.POTENTIAL_CONFLICT
    assert res.overlap_window_s is not None


def test_overlapping_eta_with_low_margin_triggers_high_concern() -> None:
    veh_a = VehicleApproachInput("a1", position_m=40.0, speed_mps=10.0, direction=1)
    veh_b = VehicleApproachInput("b1", position_m=160.0, speed_mps=10.0, direction=-1)
    res = predict_conflict(
        veh_a,
        veh_b,
        _context(),
        stopping_margin_state=StoppingMarginState.STOPPING_DISTANCE_EXCEEDS_SIGHT,
    )
    assert res.category == ConflictCategory.HIGH_CONCERN


def test_separated_eta_returns_no_conflict_observed() -> None:
    # veh_a ETA = 2.0 s, veh_b ETA = 18.0 s -> well separated
    veh_a = VehicleApproachInput("a1", position_m=80.0, speed_mps=10.0, direction=1, speed_uncertainty_mps=0.5)
    veh_b = VehicleApproachInput("b1", position_m=280.0, speed_mps=10.0, direction=-1, speed_uncertainty_mps=0.5)
    res = predict_conflict(veh_a, veh_b, _context())
    assert res.category == ConflictCategory.NO_CONFLICT_OBSERVED
    assert "not proof of safety" in res.reason.lower()


def test_stale_or_invalid_vehicle_returns_unknown() -> None:
    veh_a = VehicleApproachInput("a1", position_m=40.0, speed_mps=10.0, direction=1)
    veh_b = VehicleApproachInput("b1", position_m=160.0, speed_mps=10.0, direction=-1, is_stale=True)
    res = predict_conflict(veh_a, veh_b, _context())
    assert res.category == ConflictCategory.UNKNOWN
