"""Normalized detection and track domain models (PRD Sections 5.1–5.2)."""

from __future__ import annotations

from pydantic import BaseModel, Field


class Detection(BaseModel):
    """Single-frame road-user detection."""

    frame_id: int = Field(ge=0)
    timestamp_s: float = Field(ge=0.0)
    bbox_xyxy: tuple[float, float, float, float]
    class_name: str
    confidence: float = Field(ge=0.0, le=1.0)
    detection_id: str


class Track(BaseModel):
    """Multi-frame tracked road user with timestamped history."""

    track_id: str
    class_name: str
    bbox_history: list[tuple[float, float, float, float]] = Field(default_factory=list)
    center_history: list[tuple[float, float]] = Field(default_factory=list)
    ground_point_history: list[tuple[float, float]] = Field(default_factory=list)
    timestamp_history: list[float] = Field(default_factory=list)
    confidence_history: list[float] = Field(default_factory=list)
    last_seen_timestamp_s: float = 0.0
    missed_frames: int = 0
    tracking_quality: float = Field(default=1.0, ge=0.0, le=1.0)
    direction: str | None = None
    is_stale: bool = False
    is_unstable: bool = False
