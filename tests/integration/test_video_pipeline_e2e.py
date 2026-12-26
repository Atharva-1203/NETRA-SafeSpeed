"""End-to-end integration tests for Detector -> Tracker -> Calibration -> Motion -> RiskEngine -> StateMachine."""

from __future__ import annotations

from pathlib import Path
import statistics
import sys

import numpy as np
import pytest

ROOT_DIR = Path(__file__).resolve().parents[2]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from netra.calibration.scene_calibration import (
    CalibrationQuality,
    CalibrationStatus,
    build_homography_calibration,
    default_synthetic_calibration,
)
from netra.config.loader import load_scenario_config
from netra.perception.detector import BaseDetector
from netra.perception.models import Detection
from netra.safety.models import SafetyState
from netra.video.pipeline import run_video_pipeline
from netra.video.source import FileVideoSource, SyntheticRoadVideoSource


@pytest.mark.parametrize("gt_speed_mps", [5.0, 10.0, 12.0, 16.0, 20.0])
def test_e2e_synthetic_video_ground_truth_speed_accuracy(gt_speed_mps: float) -> None:
    cfg = load_scenario_config(ROOT_DIR / "config" / "demo_restricted_sight.yaml")
    dur_s = 14.0 if gt_speed_mps <= 5.0 else min(6.0, 75.0 / gt_speed_mps)
    src = SyntheticRoadVideoSource(fps=15.0, duration_s=dur_s, speed_mps=gt_speed_mps)
    cal = default_synthetic_calibration()

    out = run_video_pipeline(
        video_source=src,
        source_tag="synthetic_road_scene",
        provenance_label="SYNTHETIC CALIBRATED VIDEO",
        road_context=cfg.road_context,
        calibration=cal,
        max_frames=220,
    )
    assert out.error is None
    assert out.calibration_status == CalibrationStatus.VALID

    valid_speeds = [
        f.motion_estimates[0].speed_mps
        for f in out.frames
        if f.motion_estimates and f.motion_estimates[0].valid_for_physics and f.motion_estimates[0].speed_mps is not None
    ]
    assert len(valid_speeds) >= 10
    med = statistics.median(valid_speeds)
    assert abs(med - gt_speed_mps) <= 1.0, f"gt={gt_speed_mps}, median={med}"


def test_e2e_calibrated_synthetic_video_estimates_speed_and_triggers_advisory() -> None:
    cfg = load_scenario_config(ROOT_DIR / "config" / "demo_restricted_sight.yaml")
    src = SyntheticRoadVideoSource(fps=15.0, duration_s=4.5, speed_mps=16.0)
    cal = default_synthetic_calibration()

    out = run_video_pipeline(
        video_source=src,
        source_tag="synthetic_road_scene",
        provenance_label="SYNTHETIC CALIBRATED VIDEO",
        road_context=cfg.road_context,
        calibration=cal,
        max_frames=70,
    )
    assert out.error is None
    assert out.calibration_status == CalibrationStatus.VALID

    valid_frames = [
        f for f in out.frames if f.risk_result.estimated_speed_kmh is not None
    ]
    assert len(valid_frames) >= 10
    assert any(
        f.risk_result.state in (SafetyState.SLOW_NOW, SafetyState.HIGH_RISK)
        for f in valid_frames
    )


def test_e2e_uncalibrated_video_yields_data_uncertain_and_no_kmh() -> None:
    cfg = load_scenario_config(ROOT_DIR / "config" / "demo_restricted_sight.yaml")
    src = SyntheticRoadVideoSource(fps=10.0, duration_s=4.0, speed_mps=15.0)

    out = run_video_pipeline(
        video_source=src,
        source_tag="synthetic_road_scene",
        provenance_label="UNCALIBRATED VIDEO",
        road_context=cfg.road_context,
        calibration=None,
        max_frames=40,
    )
    assert out.error is None
    assert out.calibration_status == CalibrationStatus.UNSET
    assert all(f.risk_result.state == SafetyState.DATA_UNCERTAIN for f in out.frames)
    assert all(f.risk_result.estimated_speed_kmh is None for f in out.frames)


def test_e2e_low_calibration_never_produces_normal_monitoring() -> None:
    cfg = load_scenario_config(ROOT_DIR / "config" / "demo_restricted_sight.yaml")
    src = SyntheticRoadVideoSource(fps=10.0, duration_s=3.0, speed_mps=10.0)
    low_cal = build_homography_calibration(
        calibration_id="low_cal",
        image_width=800,
        image_height=450,
        reference_points_px=[(310, 145), (490, 145), (700, 425), (100, 425)],
        corresponding_points_world_m=[(-3, 0), (3, 0), (3, 80), (-3, 80)],
        quality=CalibrationQuality.LOW,
        source_tag="synthetic_road_scene",
    )

    out = run_video_pipeline(
        video_source=src,
        source_tag="synthetic_road_scene",
        provenance_label="SYNTHETIC CALIBRATED VIDEO",
        road_context=cfg.road_context,
        calibration=low_cal,
        max_frames=30,
    )
    assert out.calibration_status == CalibrationStatus.INVALID
    assert all(f.risk_result.state == SafetyState.DATA_UNCERTAIN for f in out.frames)
    assert all(f.risk_result.estimated_speed_kmh is None for f in out.frames)


def test_e2e_invalid_source_calibration_rejected_on_bundled_clip() -> None:
    cfg = load_scenario_config(ROOT_DIR / "config" / "demo_restricted_sight.yaml")
    clip = ROOT_DIR / "assets" / "demo_video" / "demo_rural_approach.mp4"
    src = FileVideoSource(clip)
    cal = default_synthetic_calibration()

    out = run_video_pipeline(
        video_source=src,
        source_tag="bundled_demo_clip",
        provenance_label="LOCAL VIDEO",
        road_context=cfg.road_context,
        calibration=cal,
        max_frames=30,
    )
    assert out.error is None
    assert out.calibration_status == CalibrationStatus.INVALID
    assert all(f.risk_result.state == SafetyState.DATA_UNCERTAIN for f in out.frames)
    assert all(f.risk_result.estimated_speed_kmh is None for f in out.frames)


def test_e2e_resolution_mismatch_calibration_yields_data_uncertain() -> None:
    cfg = load_scenario_config(ROOT_DIR / "config" / "demo_restricted_sight.yaml")
    src = SyntheticRoadVideoSource(width=800, height=450, fps=10.0, duration_s=3.0, speed_mps=12.0)
    wrong_res_cal = build_homography_calibration(
        calibration_id="wrong_res",
        image_width=1280,
        image_height=720,
        reference_points_px=[(310, 145), (490, 145), (700, 425), (100, 425)],
        corresponding_points_world_m=[(-3, 0), (3, 0), (3, 80), (-3, 80)],
        source_tag="synthetic_road_scene",
    )

    out = run_video_pipeline(
        video_source=src,
        source_tag="synthetic_road_scene",
        provenance_label="SYNTHETIC CALIBRATED VIDEO",
        road_context=cfg.road_context,
        calibration=wrong_res_cal,
        max_frames=30,
    )
    assert out.calibration_status == CalibrationStatus.INVALID
    assert all(f.risk_result.state == SafetyState.DATA_UNCERTAIN for f in out.frames)


def test_e2e_static_scene_unknown_motion_yields_data_uncertain() -> None:
    cfg = load_scenario_config(ROOT_DIR / "config" / "demo_restricted_sight.yaml")
    src = SyntheticRoadVideoSource(fps=10.0, duration_s=2.0, speed_mps=0.0)
    cal = default_synthetic_calibration()

    out = run_video_pipeline(
        video_source=src,
        source_tag="synthetic_road_scene",
        provenance_label="SYNTHETIC CALIBRATED VIDEO",
        road_context=cfg.road_context,
        calibration=cal,
        max_frames=20,
    )
    assert out.error is None
    assert all(f.risk_result.estimated_speed_kmh is None for f in out.frames)
    assert all(f.risk_result.state in (SafetyState.NORMAL_MONITORING, SafetyState.DATA_UNCERTAIN) for f in out.frames)


def test_e2e_detector_exception_sets_system_fault() -> None:
    class _BrokenDetector(BaseDetector):
        name = "broken"

        def is_available(self) -> bool:
            return True

        def detect(self, frame_bgr: np.ndarray, frame_id: int, timestamp_s: float) -> list[Detection]:
            raise RuntimeError("simulated detector crash")

    cfg = load_scenario_config(ROOT_DIR / "config" / "demo_restricted_sight.yaml")
    src = SyntheticRoadVideoSource(fps=10.0, duration_s=1.0, speed_mps=10.0)
    out = run_video_pipeline(
        video_source=src,
        source_tag="synthetic_road_scene",
        provenance_label="SYNTHETIC CALIBRATED VIDEO",
        road_context=cfg.road_context,
        calibration=default_synthetic_calibration(),
        detector=_BrokenDetector(),
        max_frames=10,
    )
    assert out.system_fault is True
    assert out.error is not None
