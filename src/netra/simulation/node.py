"""Simulated roadside node model."""

from __future__ import annotations

from enum import Enum

from netra.simulation.message import HazardMessage


class NodeHealth(str, Enum):
    """Health status of a simulated roadside node."""

    ONLINE = "ONLINE"
    STALE = "STALE"
    OFFLINE = "OFFLINE"


class SimulatedNode:
    """Represents a simulated roadside sensor/communication node (Node A or Node B)."""

    def __init__(
        self,
        node_id: str,
        approach_label: str,
        position_m: float,
        sensor_confidence: float = 0.9,
        clock_offset_s: float = 0.0,
    ) -> None:
        self.node_id = node_id
        self.approach_label = approach_label
        self.position_m = position_m
        self.sensor_confidence = sensor_confidence
        self.clock_offset_s = clock_offset_s
        self.connected: bool = True
        self.health: NodeHealth = NodeHealth.ONLINE
        self.last_heartbeat_s: float | None = None
        self.sequence_number: int = 0

    def publish_observation(
        self,
        scenario_id: str,
        sim_time_s: float,
        hazard_type: str,
        vehicle_position_m: float | None,
        vehicle_speed_kmh: float | None,
        predicted_arrival_s: float | None,
        risk_state: str,
        ttl_s: float,
        vehicle_direction: int | None = None,
        vehicle_length_m: float = 4.5,
        speed_uncertainty_mps: float = 1.0,
    ) -> HazardMessage | None:
        """Emit a HazardMessage if connected; returns None if node is disconnected."""
        if not self.connected:
            return None

        self.sequence_number += 1
        msg_ts = max(0.0, sim_time_s + self.clock_offset_s)
        self.last_heartbeat_s = sim_time_s

        return HazardMessage(
            message_id=f"{self.node_id}-{scenario_id}-seq{self.sequence_number:04d}",
            source_node_id=self.node_id,
            scenario_id=scenario_id,
            timestamp_s=msg_ts,
            hazard_type=hazard_type,
            hazard_position_m=vehicle_position_m,
            estimated_vehicle_speed_kmh=vehicle_speed_kmh,
            predicted_arrival_s=predicted_arrival_s,
            risk_state=risk_state,
            confidence=self.sensor_confidence,
            ttl_s=ttl_s,
            sequence_number=self.sequence_number,
            vehicle_direction=vehicle_direction,
            vehicle_length_m=vehicle_length_m,
            speed_uncertainty_mps=speed_uncertainty_mps,
        )
