"""Unit tests for camera calibration and resolution validation."""

from __future__ import annotations

from pathlib import Path
import sys

import pytest

ROOT_DIR = Path(__file__).resolve().parents[2]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from netra.calibration.coordinate_transform import (
    image_point_to_world,
    world_point_to_longitudinal,
)
from netra.calibration.scene_calibration import (
    CalibrationQuality,
    CalibrationStatus,
    build_homography_calibration,
    default_synthetic_calibration,
    validate_calibration_for_frame,
)


def test_default_synthetic_calibration_projects_known_points() -> None:
    cal = default_synthetic_calibration()
    status, _ = validate_calibration_for_frame(
        cal, 800, 450, source_tag="synthetic_road_scene"
    )
    assert status == CalibrationStatus.VALID


def test_synthetic_calibration_rejected_for_non_synthetic_sources_even_at_800x450() -> None:
    cal = default_synthetic_calibration()
    for bad_tag in ("bundled_demo_clip", "local_video", "webcam", None):
        status, note = validate_calibration_for_frame(cal, 800, 450, source_tag=bad_tag)
        assert status == CalibrationStatus.INVALID
        assert "synthetic" in note.lower() or "mismatch" in note.lower()

    w0 = image_point_to_world((400.0, 145.0), cal.homography_matrix)
    w1 = image_point_to_world((400.0, 425.0), cal.homography_matrix)
    assert w0 is not None and w1 is not None
    assert world_point_to_longitudinal(w0, cal.road_axis_world) == pytest.approx(0.0, abs=0.5)
    assert world_point_to_longitudinal(w1, cal.road_axis_world) == pytest.approx(80.0, abs=0.5)


def test_resolution_mismatch_invalidates_calibration() -> None:
    cal = default_synthetic_calibration()
    status, note = validate_calibration_for_frame(
        cal, 1280, 720, source_tag="synthetic_road_scene"
    )
    assert status == CalibrationStatus.INVALID
    assert "re-calibration required" in note.lower()


def test_insufficient_points_creates_invalid_calibration() -> None:
    cal = build_homography_calibration(
        calibration_id="bad",
        image_width=800,
        image_height=450,
        reference_points_px=[(0, 0), (10, 10)],
        corresponding_points_world_m=[(0, 0), (5, 5)],
    )
    assert cal.calibration_quality == CalibrationQuality.INVALID
    assert cal.homography_matrix is None


def test_collinear_or_non_finite_points_rejected() -> None:
    cal_col = build_homography_calibration(
        calibration_id="collinear",
        image_width=800,
        image_height=450,
        reference_points_px=[(0, 0), (10, 0), (20, 0), (30, 0)],
        corresponding_points_world_m=[(0, 0), (1, 0), (2, 0), (3, 0)],
    )
    assert cal_col.calibration_quality == CalibrationQuality.INVALID
    assert cal_col.homography_matrix is None

    cal_nan = build_homography_calibration(
        calibration_id="nan",
        image_width=800,
        image_height=450,
        reference_points_px=[(0, 0), (10, 0), (10, 10), (float("nan"), 10)],
        corresponding_points_world_m=[(0, 0), (5, 0), (5, 5), (0, 5)],
    )
    assert cal_nan.calibration_quality == CalibrationQuality.INVALID


def test_high_reprojection_error_downgrades_or_rejects_quality() -> None:
    # Overdetermined (>= 5 points) with an inconsistent 5th point producing > 0.5 m RMSE
    cal = build_homography_calibration(
        calibration_id="skewed",
        image_width=800,
        image_height=450,
        reference_points_px=[
            (310, 145),
            (490, 145),
            (700, 425),
            (100, 425),
            (400, 285),
        ],
        corresponding_points_world_m=[
            (-3, 0),
            (3, 0),
            (3, 80),
            (-3, 80),
            (0, 12),
        ],
        quality=CalibrationQuality.HIGH,
        source_tag="custom",
    )
    assert cal.calibration_quality != CalibrationQuality.HIGH
    assert cal.reprojection_error_m is not None and cal.reprojection_error_m > 0.5
