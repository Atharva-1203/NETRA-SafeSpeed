"""End-to-end synthetic scenario runner with two-node communication simulation."""

from __future__ import annotations

from dataclasses import dataclass

from netra.config.models import ScenarioConfig, SyntheticVehicleSpec
from netra.safety.conflict_predictor import VehicleApproachInput
from netra.safety.models import RiskResult, SafetyState
from netra.safety.risk_engine import RiskEvaluationInput, evaluate_risk
from netra.safety.state_machine import SafetyStateMachine
from netra.safety.stopping_distance import kmh_to_mps, mps_to_kmh
from netra.simulation.communication import (
    CommunicationEvent,
    CommunicationSimulator,
    MessageFreshnessValidator,
)
from netra.simulation.node import NodeHealth, SimulatedNode


@dataclass
class ScenarioStepOutput:
    """Snapshot of one simulation step."""

    sim_time_s: float
    risk_result: RiskResult
    node_a_health: NodeHealth
    node_b_health: NodeHealth
    node_a_age_s: float | None
    node_b_age_s: float | None
    vehicle_positions_m: dict[str, float]


def _vehicle_position_at(v: SyntheticVehicleSpec, t_s: float) -> float:
    return v.initial_position_m + v.direction * v.speed_mps * t_s


def run_synthetic_scenario(
    config: ScenarioConfig,
    force_node_b_disconnect_at_s: float | None = None,
    packet_loss_override: float | None = None,
) -> tuple[list[ScenarioStepOutput], list[CommunicationEvent], SafetyStateMachine]:
    """Run a full deterministic scenario replay through nodes, comm sim, and risk engine."""
    sim_cfg = config.node_simulation
    disconnect_at = (
        force_node_b_disconnect_at_s
        if force_node_b_disconnect_at_s is not None
        else sim_cfg.node_b_disconnect_at_s
    )
    loss_prob = packet_loss_override if packet_loss_override is not None else sim_cfg.packet_loss_prob

    node_a = SimulatedNode("node_a", "Approach A", position_m=0.0)
    node_b = SimulatedNode("node_b", "Approach B", position_m=200.0)
    comm = CommunicationSimulator(
        seed=sim_cfg.seed,
        min_latency_ms=sim_cfg.min_latency_ms,
        max_latency_ms=sim_cfg.max_latency_ms,
        packet_loss_prob=loss_prob,
        duplicate_prob=sim_cfg.duplicate_prob,
        out_of_order_prob=sim_cfg.out_of_order_prob,
    )
    validator = MessageFreshnessValidator(heartbeat_timeout_s=sim_cfg.heartbeat_timeout_s)
    state_machine = SafetyStateMachine(initial_state=SafetyState.DATA_UNCERTAIN)

    steps: list[ScenarioStepOutput] = []
    num_steps = int(round(config.duration_s / config.dt_s)) + 1

    for idx in range(num_steps):
        t = round(idx * config.dt_s, 3)

        if disconnect_at is not None and t >= disconnect_at:
            node_b.connected = False

        positions: dict[str, float] = {}
        veh_a_spec = next((v for v in config.vehicles if v.node_id == "node_a"), None)
        veh_b_spec = next((v for v in config.vehicles if v.node_id == "node_b"), None)

        if veh_a_spec is not None:
            pos_a = _vehicle_position_at(veh_a_spec, t)
            positions[veh_a_spec.vehicle_id] = pos_a
            if sim_cfg.enabled:
                msg_a = node_a.publish_observation(
                    scenario_id=config.scenario_id,
                    sim_time_s=t,
                    hazard_type="APPROACH_VEHICLE",
                    vehicle_position_m=pos_a,
                    vehicle_speed_kmh=mps_to_kmh(veh_a_spec.speed_mps),
                    predicted_arrival_s=None,
                    risk_state="MONITORING",
                    ttl_s=sim_cfg.message_ttl_s,
                    vehicle_direction=veh_a_spec.direction,
                    vehicle_length_m=veh_a_spec.vehicle_length_m,
                    speed_uncertainty_mps=veh_a_spec.speed_uncertainty_mps,
                )
                if msg_a is not None:
                    comm.send(msg_a, t)

        if veh_b_spec is not None:
            pos_b = _vehicle_position_at(veh_b_spec, t)
            positions[veh_b_spec.vehicle_id] = pos_b
            if sim_cfg.enabled:
                msg_b = node_b.publish_observation(
                    scenario_id=config.scenario_id,
                    sim_time_s=t,
                    hazard_type="OPPOSING_VEHICLE",
                    vehicle_position_m=pos_b,
                    vehicle_speed_kmh=mps_to_kmh(veh_b_spec.speed_mps),
                    predicted_arrival_s=None,
                    risk_state="MONITORING",
                    ttl_s=sim_cfg.message_ttl_s,
                    vehicle_direction=veh_b_spec.direction,
                    vehicle_length_m=veh_b_spec.vehicle_length_m,
                    speed_uncertainty_mps=veh_b_spec.speed_uncertainty_mps,
                )
                if msg_b is not None:
                    comm.send(msg_b, t)

        # Deliver due messages into freshness validator
        if sim_cfg.enabled:
            for msg, latency_ms in comm.receive_due(t):
                validator.ingest(msg, t, latency_ms=latency_ms)

        health_a, age_a, note_a = (
            validator.get_node_health("node_a", t)
            if sim_cfg.enabled
            else (NodeHealth.ONLINE, 0.0, "Direct scenario input (node sim disabled).")
        )
        health_b, age_b, note_b = (
            validator.get_node_health("node_b", t)
            if sim_cfg.enabled
            else (NodeHealth.OFFLINE, None, "Node B not enabled in scenario.")
        )

        primary_input = (
            VehicleApproachInput(
                track_id=veh_a_spec.vehicle_id,
                position_m=positions[veh_a_spec.vehicle_id],
                speed_mps=veh_a_spec.speed_mps,
                direction=veh_a_spec.direction,
                speed_uncertainty_mps=veh_a_spec.speed_uncertainty_mps,
                vehicle_length_m=veh_a_spec.vehicle_length_m,
                timestamp_s=t,
            )
            if veh_a_spec is not None
            else None
        )

        opposing_input = None
        if sim_cfg.enabled:
            latest_b = validator.get_latest_valid_message("node_b", t)
            if latest_b is not None and latest_b.estimated_vehicle_speed_kmh is not None:
                b_speed_mps = kmh_to_mps(latest_b.estimated_vehicle_speed_kmh)
                extrap_pos = latest_b.hazard_position_m
                if (
                    extrap_pos is not None
                    and latest_b.vehicle_direction is not None
                ):
                    extrap_pos = extrap_pos + latest_b.vehicle_direction * b_speed_mps * max(
                        0.0, t - latest_b.timestamp_s
                    )
                opposing_input = VehicleApproachInput(
                    track_id=veh_b_spec.vehicle_id if veh_b_spec else "node_b_veh",
                    position_m=extrap_pos,
                    speed_mps=b_speed_mps,
                    direction=latest_b.vehicle_direction,
                    speed_uncertainty_mps=latest_b.speed_uncertainty_mps,
                    vehicle_length_m=latest_b.vehicle_length_m,
                    is_valid=True,
                    is_stale=False,
                    timestamp_s=latest_b.timestamp_s,
                )
        elif veh_b_spec is not None:
            opposing_input = VehicleApproachInput(
                track_id=veh_b_spec.vehicle_id,
                position_m=positions[veh_b_spec.vehicle_id],
                speed_mps=veh_b_spec.speed_mps,
                direction=veh_b_spec.direction,
                speed_uncertainty_mps=veh_b_spec.speed_uncertainty_mps,
                vehicle_length_m=veh_b_spec.vehicle_length_m,
                timestamp_s=t,
            )

        raw_risk = evaluate_risk(
            RiskEvaluationInput(
                timestamp_s=t,
                road_context=config.road_context,
                primary_vehicle=primary_input,
                opposing_vehicle=opposing_input,
                calibration_valid=True,
                calibration_quality="HIGH",
                perception_confidence=0.95,
                require_node_b=sim_cfg.require_node_b,
                node_b_healthy=(health_b == NodeHealth.ONLINE),
                node_b_status_note=note_b,
            )
        )
        stabilized = state_machine.update(raw_risk)
        steps.append(
            ScenarioStepOutput(
                sim_time_s=t,
                risk_result=stabilized,
                node_a_health=health_a,
                node_b_health=health_b,
                node_a_age_s=age_a,
                node_b_age_s=age_b,
                vehicle_positions_m=positions,
            )
        )

    all_events = sorted(comm.events + validator.events, key=lambda e: e.sim_time_s)
    return steps, all_events, state_machine
