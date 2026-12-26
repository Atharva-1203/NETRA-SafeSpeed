"""Integration tests for Scenario A, B, and C risk pipeline."""

from __future__ import annotations

from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parents[2]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from netra.config.loader import load_scenario_config
from netra.safety.conflict_predictor import VehicleApproachInput
from netra.safety.models import SafetyState
from netra.safety.risk_engine import RiskEvaluationInput, evaluate_risk


def test_scenario_a_restricted_sight_triggers_high_risk_or_slow_now() -> None:
    cfg = load_scenario_config(ROOT_DIR / "config" / "demo_restricted_sight.yaml")
    v = cfg.vehicles[0]
    res = evaluate_risk(
        RiskEvaluationInput(
            timestamp_s=1.0,
            road_context=cfg.road_context,
            primary_vehicle=VehicleApproachInput(
                track_id=v.vehicle_id,
                position_m=v.initial_position_m,
                speed_mps=v.speed_mps,
                direction=v.direction,
                speed_uncertainty_mps=v.speed_uncertainty_mps,
                vehicle_length_m=v.vehicle_length_m,
            ),
        )
    )
    assert res.state in (SafetyState.SLOW_NOW, SafetyState.HIGH_RISK)
    assert res.stopping_distance_m is not None
    assert res.stopping_distance_m > cfg.road_context.available_sight_distance_m
    assert any("stopping distance" in r.lower() for r in res.reasons)
    assert "available_sight_distance_m" in res.inputs_snapshot


def test_scenario_b_oncoming_conflict_triggers_conflict_or_high_risk() -> None:
    cfg = load_scenario_config(ROOT_DIR / "config" / "demo_oncoming_conflict.yaml")
    va, vb = cfg.vehicles[0], cfg.vehicles[1]
    res = evaluate_risk(
        RiskEvaluationInput(
            timestamp_s=1.0,
            road_context=cfg.road_context,
            primary_vehicle=VehicleApproachInput(
                track_id=va.vehicle_id,
                position_m=va.initial_position_m,
                speed_mps=va.speed_mps,
                direction=va.direction,
                speed_uncertainty_mps=va.speed_uncertainty_mps,
                vehicle_length_m=va.vehicle_length_m,
            ),
            opposing_vehicle=VehicleApproachInput(
                track_id=vb.vehicle_id,
                position_m=vb.initial_position_m,
                speed_mps=vb.speed_mps,
                direction=vb.direction,
                speed_uncertainty_mps=vb.speed_uncertainty_mps,
                vehicle_length_m=vb.vehicle_length_m,
            ),
            require_node_b=True,
            node_b_healthy=True,
        )
    )
    assert res.state in (SafetyState.CONFLICT_RISK, SafetyState.HIGH_RISK)
    assert res.conflict_probability_or_category in ("POTENTIAL_CONFLICT", "HIGH_CONCERN")


def test_scenario_c_node_fault_triggers_data_uncertain() -> None:
    cfg = load_scenario_config(ROOT_DIR / "config" / "demo_communication_fault.yaml")
    va = cfg.vehicles[0]
    res = evaluate_risk(
        RiskEvaluationInput(
            timestamp_s=6.5,
            road_context=cfg.road_context,
            primary_vehicle=VehicleApproachInput(
                track_id=va.vehicle_id,
                position_m=va.initial_position_m,
                speed_mps=va.speed_mps,
                direction=va.direction,
            ),
            opposing_vehicle=None,
            require_node_b=True,
            node_b_healthy=False,
            node_b_status_note="Node B heartbeat timed out.",
        )
    )
    assert res.state == SafetyState.DATA_UNCERTAIN
    assert "NODE_B_UNHEALTHY_OR_STALE" in res.data_quality_flags
