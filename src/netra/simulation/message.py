"""Transport-independent HazardMessage schema (PRD Section 5.7)."""

from __future__ import annotations

from pydantic import BaseModel, Field


class HazardMessage(BaseModel):
    """Normalized roadside node hazard message."""

    message_id: str
    source_node_id: str
    scenario_id: str
    timestamp_s: float = Field(ge=0.0)
    hazard_type: str
    hazard_position_m: float | None = None
    estimated_vehicle_speed_kmh: float | None = Field(default=None, ge=0.0)
    predicted_arrival_s: float | None = Field(default=None, ge=0.0)
    risk_state: str
    confidence: float = Field(ge=0.0, le=1.0)
    ttl_s: float = Field(gt=0.0)
    sequence_number: int = Field(ge=0)
    vehicle_direction: int | None = None
    vehicle_length_m: float = Field(default=4.5, gt=0.0)
    speed_uncertainty_mps: float = Field(default=1.0, ge=0.0)
