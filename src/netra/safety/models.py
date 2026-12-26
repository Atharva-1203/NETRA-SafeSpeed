"""Safety and road-context domain models for NETRA-SafeSpeed."""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, field_validator


class SafetyState(str, Enum):
    """Primary fail-safe advisory states (no guaranteed-safe state)."""

    NORMAL_MONITORING = "NORMAL_MONITORING"
    SLOW_NOW = "SLOW_NOW"
    CONFLICT_RISK = "CONFLICT_RISK"
    HIGH_RISK = "HIGH_RISK"
    DATA_UNCERTAIN = "DATA_UNCERTAIN"
    SYSTEM_FAULT = "SYSTEM_FAULT"


class StoppingMarginState(str, Enum):
    """Classification of stopping distance relative to available sight distance."""

    MARGIN_ADEQUATE = "MARGIN_ADEQUATE"
    MARGIN_LOW = "MARGIN_LOW"
    STOPPING_DISTANCE_EXCEEDS_SIGHT = "STOPPING_DISTANCE_EXCEEDS_SIGHT"
    UNAVAILABLE = "UNAVAILABLE"


class ConflictCategory(str, Enum):
    """Temporal conflict categories at a configured conflict point."""

    NO_CONFLICT_OBSERVED = "NO_CONFLICT_OBSERVED"
    POTENTIAL_CONFLICT = "POTENTIAL_CONFLICT"
    HIGH_CONCERN = "HIGH_CONCERN"
    UNKNOWN = "UNKNOWN"


class RoadContext(BaseModel):
    """Configurable road geometry and engineering assumptions for a scenario."""

    scenario_id: str
    available_sight_distance_m: float = Field(gt=0)
    hazard_zone_start_m: float = Field(ge=0)
    hazard_zone_end_m: float = Field(ge=0)
    conflict_point_m: float | None = Field(default=None, ge=0)
    road_width_m: float | None = Field(default=None, gt=0)
    road_type: str = "rural_two_lane"
    visibility_condition: str = "daylight_clear"
    friction_coefficient: float = Field(gt=0, le=1.5)
    reaction_time_s: float = Field(gt=0, le=10.0)
    extra_safety_margin_m: float = Field(default=5.0, ge=0)
    low_margin_threshold_m: float = Field(default=10.0, ge=0)
    advisory_exceedance_threshold_kmh: float = Field(default=5.0, ge=0)

    @field_validator("hazard_zone_end_m")
    @classmethod
    def _validate_hazard_zone(cls, v: float, info: Any) -> float:
        start = info.data.get("hazard_zone_start_m")
        if start is not None and v < start:
            raise ValueError("hazard_zone_end_m must be >= hazard_zone_start_m")
        return v


class StoppingDistanceResult(BaseModel):
    """Output of the physics-informed stopping sight distance model."""

    speed_mps: float | None
    speed_kmh: float | None
    reaction_distance_m: float | None
    braking_distance_m: float | None
    stopping_distance_m: float | None
    available_sight_distance_m: float
    stopping_margin_m: float | None
    braking_deceleration_mps2: float | None
    state: StoppingMarginState
    note: str


class AdvisorySpeedResult(BaseModel):
    """Output of the inverse sight-distance advisory speed calculation."""

    advisory_speed_mps: float | None
    advisory_speed_kmh: float | None
    effective_sight_distance_m: float
    braking_deceleration_mps2: float | None
    available: bool
    note: str


class ConflictPredictionResult(BaseModel):
    """Output of temporal conflict arrival-window analysis."""

    category: ConflictCategory
    vehicle_a_eta_s: float | None = None
    vehicle_a_eta_interval_s: tuple[float, float] | None = None
    vehicle_b_eta_s: float | None = None
    vehicle_b_eta_interval_s: tuple[float, float] | None = None
    overlap_window_s: tuple[float, float] | None = None
    reason: str


class RiskResult(BaseModel):
    """Combined explainable risk evaluation output."""

    timestamp_s: float
    track_id: str | None = None
    state: SafetyState
    stopping_distance_m: float | None = None
    available_sight_distance_m: float
    stopping_margin_m: float | None = None
    advisory_speed_kmh: float | None = None
    estimated_speed_kmh: float | None = None
    arrival_time_s: float | None = None
    vehicle_a_eta_interval_s: tuple[float, float] | None = None
    vehicle_b_eta_interval_s: tuple[float, float] | None = None
    conflict_probability_or_category: str | None = None
    confidence: float = Field(ge=0.0, le=1.0)
    reasons: list[str] = Field(default_factory=list)
    data_quality_flags: list[str] = Field(default_factory=list)
    inputs_snapshot: dict[str, Any] = Field(default_factory=dict)
