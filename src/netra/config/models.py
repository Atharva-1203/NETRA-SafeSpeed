"""Configuration models for scenarios and application defaults."""

from __future__ import annotations

from pydantic import BaseModel, Field

from netra.safety.models import RoadContext


class SyntheticVehicleSpec(BaseModel):
    """Synthetic vehicle trajectory specification for scenario replay."""

    vehicle_id: str
    node_id: str = "node_a"
    class_name: str = "car"
    initial_position_m: float
    speed_mps: float = Field(ge=0.0)
    direction: int = Field(description="+1 moves toward increasing position_m, -1 toward decreasing")
    speed_uncertainty_mps: float = Field(default=1.0, ge=0.0)
    vehicle_length_m: float = Field(default=4.5, gt=0.0)


class NodeSimulationConfig(BaseModel):
    """Simulation parameters for two-node roadside communication."""

    enabled: bool = True
    seed: int = 42
    min_latency_ms: float = Field(default=40.0, ge=0.0)
    max_latency_ms: float = Field(default=120.0, ge=0.0)
    packet_loss_prob: float = Field(default=0.0, ge=0.0, le=1.0)
    duplicate_prob: float = Field(default=0.0, ge=0.0, le=1.0)
    out_of_order_prob: float = Field(default=0.0, ge=0.0, le=1.0)
    message_ttl_s: float = Field(default=2.0, gt=0.0)
    heartbeat_timeout_s: float = Field(default=3.0, gt=0.0)
    node_b_disconnect_at_s: float | None = Field(default=None, ge=0.0)
    require_node_b: bool = False


class ScenarioConfig(BaseModel):
    """Complete reproducible scenario configuration."""

    scenario_id: str
    name: str
    purpose: str
    duration_s: float = Field(default=12.0, gt=0.0)
    dt_s: float = Field(default=0.5, gt=0.0)
    road_context: RoadContext
    vehicles: list[SyntheticVehicleSpec] = Field(default_factory=list)
    node_simulation: NodeSimulationConfig = Field(default_factory=NodeSimulationConfig)
    expected_outcomes: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    demo_steps: list[str] = Field(default_factory=list)
