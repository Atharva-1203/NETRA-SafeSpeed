"""Reusable single-vehicle video perception and risk pipeline."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from netra.calibration.scene_calibration import (
    CalibrationQuality,
    CalibrationStatus,
    SceneCalibration,
    validate_calibration_for_frame,
)
from netra.motion.estimator import MotionEstimator
from netra.motion.models import MotionEstimate
from netra.perception.detector import BaseDetector, create_detector
from netra.perception.models import Track
from netra.perception.tracker import SimpleTracker
from netra.safety.conflict_predictor import VehicleApproachInput
from netra.safety.models import RiskResult, RoadContext, SafetyState
from netra.safety.risk_engine import RiskEvaluationInput, evaluate_risk
from netra.safety.state_machine import SafetyStateMachine
from netra.video.overlay import draw_overlays
from netra.video.source import VideoSource


@dataclass
class VideoFrameResult:
    """Processed output for a single video frame."""

    frame_idx: int
    timestamp_s: float
    rgb_frame: np.ndarray
    risk_result: RiskResult
    motion_estimates: list[MotionEstimate] = field(default_factory=list)
    track_rows: list[dict] = field(default_factory=list)


@dataclass
class VideoPipelineOutput:
    """Complete output from running the video perception pipeline."""

    frames: list[VideoFrameResult]
    provenance_label: str
    source_tag: str
    detector_name: str
    calibration_status: CalibrationStatus
    calibration_note: str
    error: str | None = None
    system_fault: bool = False


def run_video_pipeline(
    video_source: VideoSource,
    source_tag: str,
    provenance_label: str,
    road_context: RoadContext,
    calibration: SceneCalibration | None,
    detector: BaseDetector | None = None,
    tracker: SimpleTracker | None = None,
    estimator: MotionEstimator | None = None,
    state_machine: SafetyStateMachine | None = None,
    show_overlays: bool = True,
    max_frames: int = 75,
    max_observation_age_s: float = 0.25,
) -> VideoPipelineOutput:
    """Run Detector -> Tracker -> Calibration -> MotionEstimator -> RiskEngine -> StateMachine.

    Note:
        Camera mode evaluates single-vehicle stopping distance and advisory speed
        only. Cooperative two-vehicle conflict prediction requires an opposing
        node/sensor and is demonstrated in Scenario Simulation mode.
    """
    ok, msg = video_source.open()
    if not ok:
        return VideoPipelineOutput(
            frames=[],
            provenance_label=provenance_label,
            source_tag=source_tag,
            detector_name="none",
            calibration_status=CalibrationStatus.UNSET,
            calibration_note="Video source failed to open.",
            error=msg,
        )

    active_detector = detector or create_detector(prefer_yolo=False)
    active_tracker = tracker or SimpleTracker()
    active_estimator = estimator or MotionEstimator()
    active_sm = state_machine or SafetyStateMachine(initial_state=SafetyState.DATA_UNCERTAIN)
    active_sm.reset(initial_state=SafetyState.DATA_UNCERTAIN)

    frames_out: list[VideoFrameResult] = []
    last_cal_status = CalibrationStatus.UNSET
    last_cal_note = "No frames processed."

    try:
        for idx in range(max_frames):
            ok_f, frame, ts = video_source.read_frame()
            if not ok_f or frame is None:
                break

            h, w = frame.shape[:2]
            cal_status, cal_note = validate_calibration_for_frame(
                calibration, w, h, source_tag=source_tag
            )
            last_cal_status = cal_status
            last_cal_note = cal_note
            cal_valid = (
                cal_status == CalibrationStatus.VALID
                or (
                    cal_status == CalibrationStatus.WARNING
                    and calibration is not None
                    and calibration.calibration_quality == CalibrationQuality.MEDIUM
                )
            )

            dets = active_detector.detect(frame, idx, ts)
            tracks = active_tracker.update(dets, ts)

            speed_map: dict[str, tuple[float | None, bool, str]] = {}
            track_rows: list[dict] = []
            motion_estimates: list[MotionEstimate] = []
            candidates: list[tuple[float, int, Track, MotionEstimate]] = []

            for trk in tracks:
                obs_age_s = max(0.0, ts - trk.last_seen_timestamp_s)
                is_fresh = (trk.missed_frames == 0) and (obs_age_s <= max_observation_age_s)

                est = active_estimator.estimate(
                    trk, calibration, w, h, source_tag=source_tag
                )
                if not is_fresh:
                    est = est.model_copy(
                        update={
                            "valid_for_physics": False,
                            "speed_mps": None,
                            "speed_kmh": None,
                            "uncertainty_note": (
                                f"STALE OBSERVATION (missed={trk.missed_frames}, "
                                f"age={obs_age_s:.2f}s); excluded from physics."
                            ),
                        }
                    )

                motion_estimates.append(est)
                speed_map[trk.track_id] = (
                    est.speed_kmh,
                    est.valid_for_physics,
                    est.uncertainty_note,
                )
                track_rows.append(
                    {
                        "Track ID": trk.track_id,
                        "Class": trk.class_name,
                        "Direction": est.direction or "unknown",
                        "Speed (km/h)": (
                            f"{est.speed_kmh:.1f}"
                            if est.speed_kmh is not None
                            else "UNCERTAIN"
                        ),
                        "Quality": round(trk.tracking_quality, 2),
                        "Obs Age (s)": round(obs_age_s, 2),
                        "Valid for Physics": est.valid_for_physics,
                        "Note": est.uncertainty_note,
                    }
                )
                if (
                    is_fresh
                    and not trk.is_unstable
                    and est.valid_for_physics
                    and est.speed_mps is not None
                    and est.longitudinal_direction is not None
                ):
                    score = est.confidence * trk.tracking_quality
                    candidates.append((score, len(trk.timestamp_history), trk, est))

            primary_veh: VehicleApproachInput | None = None
            selected_conf = 0.25 if tracks else 0.0
            extra_flags = [
                f"PROVENANCE:{provenance_label}",
                "RISK_SCOPE:SINGLE_VEHICLE_SSD_ADVISORY",
                f"DETECTOR:{active_detector.name}",
                f"CAL:{cal_status.value}",
                "STATE_MACHINE:STABILIZED",
            ]

            if candidates:
                candidates.sort(key=lambda item: (item[0], item[1]), reverse=True)
                _, _, best_trk, best_est = candidates[0]
                selected_conf = max(0.0, min(1.0, best_est.confidence * best_trk.tracking_quality))
                primary_veh = VehicleApproachInput(
                    track_id=best_trk.track_id,
                    position_m=best_est.longitudinal_position_m,
                    speed_mps=best_est.speed_mps,
                    direction=best_est.longitudinal_direction,
                    is_valid=True,
                    is_stale=False,
                    timestamp_s=best_trk.last_seen_timestamp_s,
                )
            elif tracks:
                extra_flags.append("NO_FRESH_VALID_TRACK")

            # Detect covered/blank/blacked-out camera frames via near-zero pixel variance
            blank_frame = float(frame.std()) < 5.0

            raw_risk = evaluate_risk(
                RiskEvaluationInput(
                    timestamp_s=ts,
                    road_context=road_context,
                    primary_vehicle=primary_veh,
                    opposing_vehicle=None,
                    calibration_valid=cal_valid,
                    calibration_quality=(
                        calibration.calibration_quality.value
                        if calibration is not None
                        else "INVALID"
                    ),
                    perception_confidence=selected_conf,
                    require_node_b=False,
                    system_fault=blank_frame,
                    system_fault_reason=(
                        "Camera frame is blank or blacked out (near-zero variance)."
                        if blank_frame
                        else None
                    ),
                    extra_quality_flags=extra_flags,
                )
            )
            stabilized_risk = active_sm.update(raw_risk)

            annotated = draw_overlays(
                frame, tracks, speed_by_track_kmh=speed_map, enabled=show_overlays
            )
            rgb = annotated[:, :, ::-1]
            frames_out.append(
                VideoFrameResult(
                    frame_idx=idx,
                    timestamp_s=ts,
                    rgb_frame=rgb,
                    risk_result=stabilized_risk,
                    motion_estimates=motion_estimates,
                    track_rows=track_rows,
                )
            )
    except Exception as exc:
        fault_risk = evaluate_risk(
            RiskEvaluationInput(
                timestamp_s=video_source.get_timestamp(),
                road_context=road_context,
                system_fault=True,
                system_fault_reason=f"Video processing exception: {exc}",
                extra_quality_flags=[f"PROVENANCE:{provenance_label}", "SYSTEM_FAULT"],
            )
        )
        active_sm.update(fault_risk)
        return VideoPipelineOutput(
            frames=frames_out,
            provenance_label=provenance_label,
            source_tag=source_tag,
            detector_name=active_detector.name,
            calibration_status=last_cal_status,
            calibration_note=last_cal_note,
            error=f"Video processing fault: {exc}",
            system_fault=True,
        )
    finally:
        video_source.close()

    return VideoPipelineOutput(
        frames=frames_out,
        provenance_label=provenance_label,
        source_tag=source_tag,
        detector_name=active_detector.name,
        calibration_status=last_cal_status,
        calibration_note=last_cal_note,
        error=None,
        system_fault=False,
    )
