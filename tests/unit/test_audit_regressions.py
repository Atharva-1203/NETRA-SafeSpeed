"""Regression tests for safety edge cases integrated from independent audit."""

from __future__ import annotations

from pathlib import Path
import sys

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from netra.calibration.scene_calibration import default_synthetic_calibration
from netra.config.loader import load_scenario_config
from netra.safety.conflict_predictor import VehicleApproachInput as Veh
from netra.safety.models import SafetyState
from netra.safety.risk_engine import RiskEvaluationInput, evaluate_risk
from netra.video.pipeline import run_video_pipeline
from netra.video.source import VideoSource

CTX = load_scenario_config(ROOT / "config" / "demo_oncoming_conflict.yaml").road_context


@pytest.mark.parametrize("position,speed", [(100.0, 0.0), (120.0, 15.0)])
def test_stopped_or_oncoming_vehicle_in_hazard_is_never_ignored(
    position: float, speed: float
) -> None:
    res = evaluate_risk(
        RiskEvaluationInput(
            timestamp_s=1.0,
            road_context=CTX,
            require_node_b=True,
            node_b_healthy=True,
            primary_vehicle=Veh("a", 70.0, 5.0, 1),
            opposing_vehicle=Veh("b", position, speed, -1),
        )
    )
    assert res.state in (SafetyState.CONFLICT_RISK, SafetyState.HIGH_RISK)


def test_narrow_shared_lane_uses_half_sight_distance() -> None:
    narrow = evaluate_risk(RiskEvaluationInput(timestamp_s=0.0, road_context=CTX))
    wide = evaluate_risk(
        RiskEvaluationInput(
            timestamp_s=0.0,
            road_context=CTX.model_copy(update={"road_width_m": 7.0}),
        )
    )
    assert "SHARED_LANE_HALF_SIGHT_DISTANCE" in narrow.data_quality_flags
    assert narrow.advisory_speed_kmh is not None and wide.advisory_speed_kmh is not None
    assert narrow.advisory_speed_kmh < wide.advisory_speed_kmh


def test_warning_clears_after_both_vehicles_exit_hazard_zone() -> None:
    res = evaluate_risk(
        RiskEvaluationInput(
            timestamp_s=9.0,
            road_context=CTX,
            require_node_b=True,
            node_b_healthy=True,
            primary_vehicle=Veh("a", 170.0, 12.5, 1),
            opposing_vehicle=Veh("b", 29.0, 13.0, -1),
        )
    )
    assert res.state == SafetyState.NORMAL_MONITORING


def test_blank_camera_frame_triggers_system_fault() -> None:
    class _BlankVideoSource(VideoSource):
        def __init__(self) -> None:
            self._idx = 0

        def open(self) -> tuple[bool, str]:
            return True, "ok"

        def read_frame(self) -> tuple[bool, np.ndarray | None, float]:
            if self._idx >= 3:
                return False, None, self._idx * 0.1
            ts = self._idx * 0.1
            self._idx += 1
            return True, np.zeros((450, 800, 3), dtype=np.uint8), ts

        def get_timestamp(self) -> float:
            return self._idx * 0.1

        def get_fps(self) -> float:
            return 10.0

        def is_live(self) -> bool:
            return False

        def close(self) -> None:
            pass

    out = run_video_pipeline(
        video_source=_BlankVideoSource(),
        source_tag="synthetic_road_scene",
        provenance_label="SYNTHETIC CALIBRATED VIDEO",
        road_context=CTX,
        calibration=default_synthetic_calibration(),
    )
    assert out.error is None
    assert len(out.frames) == 3
    assert all(f.risk_result.state == SafetyState.SYSTEM_FAULT for f in out.frames)
