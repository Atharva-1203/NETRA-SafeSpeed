"""Normalized MotionEstimate domain model (PRD Section 5.4)."""

from __future__ import annotations

from pydantic import BaseModel, Field


class MotionEstimate(BaseModel):
    """Calibration-aware motion and speed estimate for a single track."""

    track_id: str
    timestamp_s: float = Field(ge=0.0)
    speed_mps: float | None = None
    speed_kmh: float | None = None
    longitudinal_position_m: float | None = None
    longitudinal_direction: int | None = None
    direction: str | None = None
    method: str
    confidence: float = Field(ge=0.0, le=1.0)
    valid_for_physics: bool
    uncertainty_note: str
