"""Expanded unit tests for calibration-aware motion, speed, and direction estimation."""

from __future__ import annotations

from pathlib import Path
import random
import sys

import numpy as np
import pytest

ROOT_DIR = Path(__file__).resolve().parents[2]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from netra.calibration.scene_calibration import (
    CalibrationQuality,
    build_homography_calibration,
    default_synthetic_calibration,
)
from netra.motion.estimator import MotionEstimator
from netra.perception.models import Track


def _project_world_pts(
    cal_h: list[list[float]], world_pts: list[tuple[float, float]]
) -> list[tuple[float, float]]:
    h_inv = np.linalg.inv(np.asarray(cal_h, dtype=np.float64))
    out: list[tuple[float, float]] = []
    for wx, wy in world_pts:
        px = h_inv @ np.array([wx, wy, 1.0], dtype=np.float64)
        out.append((float(px[0] / px[2]), float(px[1] / px[2])))
    return out


@pytest.mark.parametrize("target_speed_mps", [5.0, 10.0, 15.0, 20.0])
def test_calibrated_speeds_within_tolerance(target_speed_mps: float) -> None:
    cal = default_synthetic_calibration()
    assert cal.homography_matrix is not None

    ts = [i * 0.25 for i in range(12)]
    world_pts = [(0.0, min(78.0, target_speed_mps * t)) for t in ts]
    # Keep only points before reaching 78m so motion isn't clamped
    valid_pairs = [(t, wp) for t, wp in zip(ts, world_pts) if target_speed_mps * t <= 78.0]
    ts = [p[0] for p in valid_pairs]
    px_pts = _project_world_pts(cal.homography_matrix, [p[1] for p in valid_pairs])

    trk = Track(
        track_id="T1",
        class_name="car",
        ground_point_history=px_pts,
        timestamp_history=ts,
        last_seen_timestamp_s=ts[-1],
        tracking_quality=0.95,
    )
    est = MotionEstimator().estimate(
        trk, cal, 800, 450, source_tag="synthetic_road_scene"
    )
    assert est.valid_for_physics is True
    assert est.longitudinal_direction == 1
    assert est.direction == "approaching"
    assert est.speed_mps is not None
    assert abs(est.speed_mps - target_speed_mps) <= 1.0


def test_receding_direction_detected_from_calibrated_history() -> None:
    cal = default_synthetic_calibration()
    assert cal.homography_matrix is not None
    ts = [i * 0.5 for i in range(8)]
    world_pts = [(0.0, 70.0 - 10.0 * t) for t in ts]
    px_pts = _project_world_pts(cal.homography_matrix, world_pts)

    trk = Track(
        track_id="T_rec",
        class_name="car",
        ground_point_history=px_pts,
        timestamp_history=ts,
        last_seen_timestamp_s=ts[-1],
        tracking_quality=0.9,
    )
    est = MotionEstimator().estimate(
        trk, cal, 800, 450, source_tag="synthetic_road_scene"
    )
    assert est.valid_for_physics is True
    assert est.longitudinal_direction == -1
    assert est.direction == "receding"
    assert est.speed_mps == pytest.approx(10.0, abs=1.0)


def test_lateral_movement_remains_uncertain() -> None:
    cal = default_synthetic_calibration()
    assert cal.homography_matrix is not None
    ts = [i * 0.5 for i in range(8)]
    # Moves laterally across road (-2.5m to +2.5m) at constant y=40m
    world_pts = [(-2.5 + 1.2 * t, 40.0 + 0.1 * t) for t in ts]
    px_pts = _project_world_pts(cal.homography_matrix, world_pts)

    trk = Track(
        track_id="T_lat",
        class_name="person",
        ground_point_history=px_pts,
        timestamp_history=ts,
        last_seen_timestamp_s=ts[-1],
        tracking_quality=0.9,
    )
    est = MotionEstimator().estimate(
        trk, cal, 800, 450, source_tag="synthetic_road_scene"
    )
    assert est.valid_for_physics is False
    assert est.longitudinal_direction is None
    assert est.direction == "lateral_or_ambiguous"
    assert est.speed_kmh is None


def test_stationary_or_ambiguous_motion_remains_uncertain() -> None:
    cal = default_synthetic_calibration()
    assert cal.homography_matrix is not None
    ts = [i * 0.5 for i in range(8)]
    world_pts = [(0.0, 35.0 + (0.05 if i % 2 else -0.05)) for i in range(8)]
    px_pts = _project_world_pts(cal.homography_matrix, world_pts)

    trk = Track(
        track_id="T_stat",
        class_name="car",
        ground_point_history=px_pts,
        timestamp_history=ts,
        last_seen_timestamp_s=ts[-1],
        tracking_quality=0.9,
    )
    est = MotionEstimator().estimate(
        trk, cal, 800, 450, source_tag="synthetic_road_scene"
    )
    assert est.valid_for_physics is False
    assert est.longitudinal_direction is None


def test_bbox_jitter_and_missed_detections_remain_accurate() -> None:
    cal = default_synthetic_calibration()
    assert cal.homography_matrix is not None
    rng = random.Random(123)

    # Drop frames 3 and 6 to simulate missed detections, add +/- 1.5 px jitter
    raw_indices = [0, 1, 2, 4, 5, 7, 8, 9]
    ts = [i * 0.3 for i in raw_indices]
    world_pts = [(0.0, 10.0 * t) for t in ts]
    px_pts = [
        (px + rng.uniform(-1.5, 1.5), py + rng.uniform(-1.5, 1.5))
        for px, py in _project_world_pts(cal.homography_matrix, world_pts)
    ]

    trk = Track(
        track_id="T_jit",
        class_name="car",
        ground_point_history=px_pts,
        timestamp_history=ts,
        last_seen_timestamp_s=ts[-1],
        tracking_quality=0.85,
    )
    est = MotionEstimator().estimate(
        trk, cal, 800, 450, source_tag="synthetic_road_scene"
    )
    assert est.valid_for_physics is True
    assert est.speed_mps is not None
    assert abs(est.speed_mps - 10.0) <= 1.5


def test_uncalibrated_and_low_calibration_disable_physics_speed() -> None:
    trk = Track(
        track_id="T1",
        class_name="car",
        ground_point_history=[(400.0, 150.0 + i * 20.0) for i in range(6)],
        timestamp_history=[i * 0.5 for i in range(6)],
        last_seen_timestamp_s=2.5,
        tracking_quality=0.9,
    )
    est_none = MotionEstimator().estimate(trk, None, 800, 450, source_tag="local_video")
    assert est_none.valid_for_physics is False
    assert est_none.speed_kmh is None

    low_cal = build_homography_calibration(
        calibration_id="low",
        image_width=800,
        image_height=450,
        reference_points_px=[(310, 145), (490, 145), (700, 425), (100, 425)],
        corresponding_points_world_m=[(-3, 0), (3, 0), (3, 80), (-3, 80)],
        quality=CalibrationQuality.LOW,
        source_tag="local_video",
    )
    est_low = MotionEstimator().estimate(trk, low_cal, 800, 450, source_tag="local_video")
    assert est_low.valid_for_physics is False
    assert est_low.speed_kmh is None


def test_resolution_mismatch_and_insufficient_history_rejected() -> None:
    cal = default_synthetic_calibration()
    trk_short = Track(
        track_id="T_short",
        class_name="car",
        ground_point_history=[(400.0, 200.0), (400.0, 210.0)],
        timestamp_history=[0.0, 0.2],
        last_seen_timestamp_s=0.2,
        tracking_quality=0.9,
    )
    est_short = MotionEstimator().estimate(
        trk_short, cal, 800, 450, source_tag="synthetic_road_scene"
    )
    assert est_short.valid_for_physics is False

    est_res = MotionEstimator().estimate(
        trk_short, cal, 1280, 720, source_tag="synthetic_road_scene"
    )
    assert est_res.valid_for_physics is False
    assert "re-calibration required" in est_res.uncertainty_note.lower()


def test_unstable_track_disables_physics_speed() -> None:
    cal = default_synthetic_calibration()
    trk = Track(
        track_id="T1",
        class_name="car",
        ground_point_history=[(400.0, 150.0 + i * 20.0) for i in range(6)],
        timestamp_history=[i * 0.5 for i in range(6)],
        last_seen_timestamp_s=2.5,
        tracking_quality=0.35,
        is_unstable=True,
    )
    est = MotionEstimator().estimate(
        trk, cal, 800, 450, source_tag="synthetic_road_scene"
    )
    assert est.valid_for_physics is False
    assert est.speed_kmh is None
