"""Calibration-aware sliding-window motion and speed estimator (PRD Section 8)."""

from __future__ import annotations

import math

import numpy as np

from netra.calibration.coordinate_transform import (
    image_point_to_world,
    world_point_to_longitudinal,
)
from netra.calibration.scene_calibration import (
    CalibrationQuality,
    CalibrationStatus,
    SceneCalibration,
    validate_calibration_for_frame,
)
from netra.motion.models import MotionEstimate
from netra.perception.models import Track
from netra.safety.stopping_distance import mps_to_kmh


def _world_lateral_coord(
    world_xy: tuple[float, float],
    road_axis_world: tuple[float, float] = (0.0, 1.0),
) -> float:
    """Project world (X, Y) onto the perpendicular lateral axis in metres."""
    ax, ay = road_axis_world
    norm = math.hypot(ax, ay)
    if norm < 1e-9:
        return world_xy[0]
    ux, uy = ax / norm, ay / norm
    # Perpendicular unit vector (-uy, ux)
    return world_xy[0] * (-uy) + world_xy[1] * ux


class MotionEstimator:
    """Estimates longitudinal speed (m/s, km/h) and direction only when calibration & track permit."""

    def __init__(
        self,
        min_samples: int = 4,
        min_duration_s: float = 0.35,
        window_size: int = 12,
        max_residual_m: float = 3.0,
        max_plausible_speed_mps: float = 55.0,
        min_net_displacement_m: float = 1.0,
        min_speed_for_direction_mps: float = 0.8,
    ) -> None:
        self.min_samples = min_samples
        self.min_duration_s = min_duration_s
        self.window_size = window_size
        self.max_residual_m = max_residual_m
        self.max_plausible_speed_mps = max_plausible_speed_mps
        self.min_net_displacement_m = min_net_displacement_m
        self.min_speed_for_direction_mps = min_speed_for_direction_mps

    def estimate(
        self,
        track: Track,
        calibration: SceneCalibration | None,
        frame_width: int,
        frame_height: int,
        source_tag: str | None = None,
    ) -> MotionEstimate:
        """Estimate speed & longitudinal direction; never fabricates km/h or direction."""
        cal_status, cal_note = validate_calibration_for_frame(
            calibration, frame_width, frame_height, source_tag=source_tag
        )

        if (
            calibration is None
            or cal_status == CalibrationStatus.INVALID
            or cal_status == CalibrationStatus.UNSET
            or calibration.calibration_quality
            not in (CalibrationQuality.HIGH, CalibrationQuality.MEDIUM)
        ):
            return MotionEstimate(
                track_id=track.track_id,
                timestamp_s=track.last_seen_timestamp_s,
                speed_mps=None,
                speed_kmh=None,
                longitudinal_position_m=None,
                longitudinal_direction=None,
                direction="unknown",
                method="uncalibrated_pixel_only",
                confidence=0.1,
                valid_for_physics=False,
                uncertainty_note=f"SPEED UNCERTAIN: {cal_note}",
            )

        if track.is_stale or track.is_unstable:
            return MotionEstimate(
                track_id=track.track_id,
                timestamp_s=track.last_seen_timestamp_s,
                speed_mps=None,
                speed_kmh=None,
                longitudinal_position_m=None,
                longitudinal_direction=None,
                direction="unknown",
                method="homography_linear_regression",
                confidence=0.2,
                valid_for_physics=False,
                uncertainty_note="SPEED UNCERTAIN: Track is stale or unstable (jump detected).",
            )

        pts = track.ground_point_history[-self.window_size :]
        ts = track.timestamp_history[-self.window_size :]

        if len(pts) < self.min_samples or (ts[-1] - ts[0]) < self.min_duration_s:
            return MotionEstimate(
                track_id=track.track_id,
                timestamp_s=track.last_seen_timestamp_s,
                speed_mps=None,
                speed_kmh=None,
                longitudinal_position_m=None,
                longitudinal_direction=None,
                direction="unknown",
                method="homography_linear_regression",
                confidence=0.3,
                valid_for_physics=False,
                uncertainty_note="SPEED UNCERTAIN: Insufficient track history duration/samples.",
            )

        long_positions: list[float] = []
        lat_positions: list[float] = []
        valid_times: list[float] = []
        for p, t_val in zip(pts, ts):
            w = image_point_to_world(p, calibration.homography_matrix)
            if w is None:
                continue
            long_positions.append(world_point_to_longitudinal(w, calibration.road_axis_world))
            lat_positions.append(_world_lateral_coord(w, calibration.road_axis_world))
            valid_times.append(t_val)

        if len(long_positions) < self.min_samples or (valid_times[-1] - valid_times[0]) < self.min_duration_s:
            return MotionEstimate(
                track_id=track.track_id,
                timestamp_s=track.last_seen_timestamp_s,
                speed_mps=None,
                speed_kmh=None,
                longitudinal_position_m=None,
                longitudinal_direction=None,
                direction="unknown",
                method="homography_linear_regression",
                confidence=0.2,
                valid_for_physics=False,
                uncertainty_note="SPEED UNCERTAIN: Insufficient valid projected ground points.",
            )

        t_arr = np.asarray(valid_times, dtype=np.float64) - valid_times[0]
        s_arr = np.asarray(long_positions, dtype=np.float64)
        l_arr = np.asarray(lat_positions, dtype=np.float64)

        slope, intercept = np.polyfit(t_arr, s_arr, 1)
        residuals = np.abs(s_arr - (slope * t_arr + intercept))
        rmse = float(np.sqrt(np.mean(residuals ** 2)))
        speed_mps = float(abs(slope))

        if rmse > self.max_residual_m or speed_mps > self.max_plausible_speed_mps:
            return MotionEstimate(
                track_id=track.track_id,
                timestamp_s=track.last_seen_timestamp_s,
                speed_mps=None,
                speed_kmh=None,
                longitudinal_position_m=float(s_arr[-1]),
                longitudinal_direction=None,
                direction="unknown",
                method="homography_linear_regression",
                confidence=0.25,
                valid_for_physics=False,
                uncertainty_note=(
                    f"SPEED UNCERTAIN: High trajectory noise (RMSE={rmse:.2f} m) or "
                    "implausible speed."
                ),
            )

        # Calibrated direction determination from longitudinal vs lateral displacement
        delta_s = float(s_arr[-1] - s_arr[0])
        lat_slope, _ = np.polyfit(t_arr, l_arr, 1)
        delta_l = float(lat_slope * (t_arr[-1] - t_arr[0]))

        if abs(delta_l) >= 0.5 and abs(delta_s) < 1.5 * abs(delta_l):
            return MotionEstimate(
                track_id=track.track_id,
                timestamp_s=track.last_seen_timestamp_s,
                speed_mps=None,
                speed_kmh=None,
                longitudinal_position_m=round(float(s_arr[-1]), 2),
                longitudinal_direction=None,
                direction="lateral_or_ambiguous",
                method="homography_linear_regression",
                confidence=0.3,
                valid_for_physics=False,
                uncertainty_note=(
                    "DIRECTION UNCERTAIN: Lateral movement dominates over road-axis motion."
                ),
            )

        if abs(delta_s) < self.min_net_displacement_m or speed_mps < self.min_speed_for_direction_mps:
            return MotionEstimate(
                track_id=track.track_id,
                timestamp_s=track.last_seen_timestamp_s,
                speed_mps=None,
                speed_kmh=None,
                longitudinal_position_m=round(float(s_arr[-1]), 2),
                longitudinal_direction=None,
                direction="ambiguous_or_stationary",
                method="homography_linear_regression",
                confidence=0.3,
                valid_for_physics=False,
                uncertainty_note=(
                    "DIRECTION UNCERTAIN: Net longitudinal displacement too small or stationary."
                ),
            )

        long_dir = 1 if slope > 0 else -1
        dir_label = "approaching" if long_dir == 1 else "receding"

        cal_factor = 1.0 if calibration.calibration_quality == CalibrationQuality.HIGH else 0.75
        noise_factor = max(0.3, 1.0 - rmse / max(0.5, self.max_residual_m))
        conf = round(min(0.95, track.tracking_quality * cal_factor * noise_factor), 3)

        note = (
            "Approximate speed (MEDIUM calibration)."
            if calibration.calibration_quality == CalibrationQuality.MEDIUM
            else f"Calibrated homography regression (RMSE={rmse:.2f} m)."
        )

        return MotionEstimate(
            track_id=track.track_id,
            timestamp_s=track.last_seen_timestamp_s,
            speed_mps=round(speed_mps, 2),
            speed_kmh=round(mps_to_kmh(speed_mps), 1),
            longitudinal_position_m=round(float(s_arr[-1]), 2),
            longitudinal_direction=long_dir,
            direction=dir_label,
            method="homography_linear_regression",
            confidence=conf,
            valid_for_physics=True,
            uncertainty_note=note,
        )
