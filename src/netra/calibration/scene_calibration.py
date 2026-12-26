"""Scene calibration models and homography builder (PRD Section 5.3 & 7)."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
import math

import numpy as np
from pydantic import BaseModel, Field


class CalibrationStatus(str, Enum):
    UNSET = "UNSET"
    VALID = "VALID"
    WARNING = "WARNING"
    INVALID = "INVALID"


class CalibrationQuality(str, Enum):
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"
    INVALID = "INVALID"


class SceneCalibration(BaseModel):
    """Camera-to-road-plane homography calibration tied to frame dimensions and source."""

    calibration_id: str
    source_tag: str = "custom"
    image_width: int = Field(gt=0)
    image_height: int = Field(gt=0)
    reference_points_px: list[tuple[float, float]] = Field(default_factory=list)
    corresponding_points_world_m: list[tuple[float, float]] = Field(default_factory=list)
    homography_matrix: list[list[float]] | None = None
    road_axis_world: tuple[float, float] = (0.0, 1.0)
    calibration_quality: CalibrationQuality = CalibrationQuality.INVALID
    reprojection_error_m: float | None = None
    calibration_assessment_note: str = (
        "HIGH is a calibration assessment label, not a guarantee of real-world speed accuracy."
    )
    created_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="seconds")
    )


def _points_valid_and_non_degenerate(pts: list[tuple[float, float]], min_dist: float = 1e-3) -> bool:
    """Verify all coordinates are finite, distinct, and non-collinear."""
    for x, y in pts:
        if not (math.isfinite(x) and math.isfinite(y)):
            return False
    for i in range(len(pts)):
        for j in range(i + 1, len(pts)):
            if math.hypot(pts[i][0] - pts[j][0], pts[i][1] - pts[j][1]) < min_dist:
                return False
    # Check at least one triple has non-zero area (not all collinear)
    max_area = 0.0
    for i in range(len(pts)):
        for j in range(i + 1, len(pts)):
            for k in range(j + 1, len(pts)):
                x1, y1 = pts[i]
                x2, y2 = pts[j]
                x3, y3 = pts[k]
                area = abs(x1 * (y2 - y3) + x2 * (y3 - y1) + x3 * (y1 - y2)) * 0.5
                max_area = max(max_area, area)
    return max_area > 1e-2


def build_homography_calibration(
    calibration_id: str,
    image_width: int,
    image_height: int,
    reference_points_px: list[tuple[float, float]],
    corresponding_points_world_m: list[tuple[float, float]],
    road_axis_world: tuple[float, float] = (0.0, 1.0),
    quality: CalibrationQuality = CalibrationQuality.HIGH,
    source_tag: str = "custom",
) -> SceneCalibration:
    """Compute and validate a 3x3 planar homography from >= 4 image-to-world point pairs."""
    if (
        len(reference_points_px) < 4
        or len(reference_points_px) != len(corresponding_points_world_m)
        or not _points_valid_and_non_degenerate(reference_points_px, min_dist=2.0)
        or not _points_valid_and_non_degenerate(corresponding_points_world_m, min_dist=0.1)
    ):
        return SceneCalibration(
            calibration_id=calibration_id,
            source_tag=source_tag,
            image_width=image_width,
            image_height=image_height,
            reference_points_px=reference_points_px,
            corresponding_points_world_m=corresponding_points_world_m,
            homography_matrix=None,
            road_axis_world=road_axis_world,
            calibration_quality=CalibrationQuality.INVALID,
            calibration_assessment_note="Invalid or degenerate calibration reference points.",
        )

    import cv2  # type: ignore

    src = np.array(reference_points_px, dtype=np.float64)
    dst = np.array(corresponding_points_world_m, dtype=np.float64)
    h_mat, _ = cv2.findHomography(src, dst, method=0)

    if h_mat is None or not np.all(np.isfinite(h_mat)) or abs(float(np.linalg.det(h_mat))) < 1e-12:
        return SceneCalibration(
            calibration_id=calibration_id,
            source_tag=source_tag,
            image_width=image_width,
            image_height=image_height,
            reference_points_px=reference_points_px,
            corresponding_points_world_m=corresponding_points_world_m,
            homography_matrix=None,
            road_axis_world=road_axis_world,
            calibration_quality=CalibrationQuality.INVALID,
            calibration_assessment_note="Homography matrix computation failed or is singular.",
        )

    # Compute world-plane reprojection RMSE (m) across reference points
    errs: list[float] = []
    for (px_x, px_y), (wx, wy) in zip(reference_points_px, corresponding_points_world_m):
        proj = h_mat @ np.array([px_x, px_y, 1.0], dtype=np.float64)
        if abs(proj[2]) < 1e-9 or not np.all(np.isfinite(proj)):
            errs.append(float("inf"))
            continue
        est_x = float(proj[0] / proj[2])
        est_y = float(proj[1] / proj[2])
        errs.append(math.hypot(est_x - wx, est_y - wy))

    if not errs or any(not math.isfinite(e) for e in errs):
        return SceneCalibration(
            calibration_id=calibration_id,
            source_tag=source_tag,
            image_width=image_width,
            image_height=image_height,
            reference_points_px=reference_points_px,
            corresponding_points_world_m=corresponding_points_world_m,
            homography_matrix=None,
            road_axis_world=road_axis_world,
            calibration_quality=CalibrationQuality.INVALID,
            calibration_assessment_note="Homography projection produced non-finite world coordinates.",
        )

    rmse_m = float(math.sqrt(sum(e * e for e in errs) / len(errs)))
    assessed_quality = quality
    note = (
        f"Reprojection RMSE={rmse_m:.3f} m. "
        "HIGH is a calibration assessment label, not a guarantee of real-world speed accuracy."
    )
    if rmse_m > 2.0:
        assessed_quality = CalibrationQuality.INVALID
        return SceneCalibration(
            calibration_id=calibration_id,
            source_tag=source_tag,
            image_width=image_width,
            image_height=image_height,
            reference_points_px=reference_points_px,
            corresponding_points_world_m=corresponding_points_world_m,
            homography_matrix=None,
            road_axis_world=road_axis_world,
            calibration_quality=assessed_quality,
            reprojection_error_m=round(rmse_m, 4),
            calibration_assessment_note=f"Rejected: reprojection RMSE ({rmse_m:.2f} m) exceeds 2.0 m.",
        )
    if rmse_m > 0.5 and assessed_quality == CalibrationQuality.HIGH:
        assessed_quality = CalibrationQuality.MEDIUM
        note = (
            f"Downgraded HIGH -> MEDIUM due to reprojection RMSE={rmse_m:.2f} m (> 0.5 m)."
        )

    return SceneCalibration(
        calibration_id=calibration_id,
        source_tag=source_tag,
        image_width=image_width,
        image_height=image_height,
        reference_points_px=reference_points_px,
        corresponding_points_world_m=corresponding_points_world_m,
        homography_matrix=h_mat.tolist(),
        road_axis_world=road_axis_world,
        calibration_quality=assessed_quality,
        reprojection_error_m=round(rmse_m, 4),
        calibration_assessment_note=note,
    )


def validate_calibration_for_frame(
    calibration: SceneCalibration | None,
    frame_width: int,
    frame_height: int,
    source_tag: str | None = None,
) -> tuple[CalibrationStatus, str]:
    """Validate whether calibration is usable for the current video frame size and source."""
    if calibration is None:
        return CalibrationStatus.UNSET, "No camera calibration configured."
    if calibration.homography_matrix is None:
        return CalibrationStatus.INVALID, "Calibration homography matrix is missing or invalid."
    if source_tag is not None and calibration.source_tag != source_tag:
        return (
            CalibrationStatus.INVALID,
            f"Calibration source mismatch (calibration='{calibration.source_tag}', "
            f"video_source='{source_tag}'). Physical speed disabled.",
        )
    if calibration.source_tag == "synthetic_road_scene" and source_tag is None:
        return (
            CalibrationStatus.INVALID,
            "Synthetic calibration cannot be applied without an explicit matching source tag.",
        )
    if calibration.image_width != frame_width or calibration.image_height != frame_height:
        return (
            CalibrationStatus.INVALID,
            f"Calibration resolution ({calibration.image_width}x{calibration.image_height}) "
            f"does not match frame ({frame_width}x{frame_height}). Re-calibration required.",
        )
    if calibration.calibration_quality == CalibrationQuality.INVALID:
        return CalibrationStatus.INVALID, "Calibration quality is marked INVALID."
    if calibration.calibration_quality == CalibrationQuality.LOW:
        return (
            CalibrationStatus.INVALID,
            "Calibration quality is LOW; physics-based speed alerts disabled.",
        )
    if calibration.calibration_quality == CalibrationQuality.MEDIUM:
        return (
            CalibrationStatus.WARNING,
            "Calibration quality is MEDIUM; speed estimates are approximate.",
        )
    return CalibrationStatus.VALID, "Calibration is VALID (HIGH quality; assessment label only)."


def default_synthetic_calibration() -> SceneCalibration:
    """Exact ground-plane calibration for SyntheticRoadVideoSource (800x450)."""
    px_pts = [
        (310.0, 145.0),
        (490.0, 145.0),
        (700.0, 425.0),
        (100.0, 425.0),
    ]
    world_pts = [
        (-3.0, 0.0),
        (3.0, 0.0),
        (3.0, 80.0),
        (-3.0, 80.0),
    ]
    return build_homography_calibration(
        calibration_id="synthetic_road_800x450",
        image_width=800,
        image_height=450,
        reference_points_px=px_pts,
        corresponding_points_world_m=world_pts,
        road_axis_world=(0.0, 1.0),
        quality=CalibrationQuality.HIGH,
        source_tag="synthetic_road_scene",
    )
