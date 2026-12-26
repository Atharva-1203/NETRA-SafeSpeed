"""Unit tests for HazardMessage freshness, deduplication, and node offline handling."""

from __future__ import annotations

from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parents[2]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from netra.config.loader import load_scenario_config
from netra.safety.models import SafetyState
from netra.simulation.communication import (
    CommunicationSimulator,
    MessageFreshnessValidator,
)
from netra.simulation.message import HazardMessage
from netra.simulation.node import NodeHealth, SimulatedNode
from netra.simulation.scenarios import run_synthetic_scenario


def _msg(seq: int = 1, ts: float = 1.0, ttl: float = 2.0, msg_id: str | None = None) -> HazardMessage:
    return HazardMessage(
        message_id=msg_id or f"m-{seq}",
        source_node_id="node_b",
        scenario_id="test",
        timestamp_s=ts,
        hazard_type="OPPOSING_VEHICLE",
        hazard_position_m=150.0,
        estimated_vehicle_speed_kmh=40.0,
        predicted_arrival_s=5.0,
        risk_state="MONITORING",
        confidence=0.9,
        ttl_s=ttl,
        sequence_number=seq,
    )


def test_stale_message_beyond_ttl_is_rejected() -> None:
    val = MessageFreshnessValidator(heartbeat_timeout_s=3.0)
    ok, reason = val.ingest(_msg(seq=1, ts=1.0, ttl=2.0), current_time_s=4.0)
    assert ok is False
    assert "stale" in reason.lower()


def test_future_timestamp_beyond_skew_is_rejected() -> None:
    val = MessageFreshnessValidator(heartbeat_timeout_s=3.0, max_future_skew_s=0.5)
    ok, reason = val.ingest(_msg(seq=1, ts=10.0, ttl=2.0), current_time_s=2.0)
    assert ok is False
    assert "future timestamp" in reason.lower()


def test_duplicate_and_out_of_order_messages_are_ignored() -> None:
    val = MessageFreshnessValidator(heartbeat_timeout_s=3.0)
    assert val.ingest(_msg(seq=2, ts=2.0, msg_id="m-2"), current_time_s=2.1)[0] is True
    assert val.ingest(_msg(seq=2, ts=2.0, msg_id="m-2"), current_time_s=2.2)[0] is False
    assert val.ingest(_msg(seq=1, ts=1.5, msg_id="m-1"), current_time_s=2.3)[0] is False


def test_node_marked_offline_after_heartbeat_timeout() -> None:
    val = MessageFreshnessValidator(heartbeat_timeout_s=3.0)
    val.ingest(_msg(seq=1, ts=1.0, ttl=2.0), current_time_s=1.1)
    assert val.get_node_health("node_b", 2.0)[0] == NodeHealth.ONLINE
    assert val.get_node_health("node_b", 3.5)[0] == NodeHealth.STALE
    assert val.get_node_health("node_b", 5.0)[0] == NodeHealth.OFFLINE


def test_scenario_c_runner_transitions_to_data_uncertain_on_disconnect() -> None:
    cfg = load_scenario_config(ROOT_DIR / "config" / "demo_communication_fault.yaml")
    steps, _, _ = run_synthetic_scenario(cfg)
    # After t=3.0s disconnect + heartbeat/TTL expiry, state must become DATA_UNCERTAIN
    late_states = [s.risk_result.state for s in steps if s.sim_time_s >= 7.0]
    assert SafetyState.DATA_UNCERTAIN in late_states
    assert all(st == SafetyState.DATA_UNCERTAIN for st in late_states)


def test_receive_due_returns_chronological_order_and_handles_out_of_order() -> None:
    sim = CommunicationSimulator(
        seed=7,
        min_latency_ms=50.0,
        max_latency_ms=50.0,
        out_of_order_prob=0.0,
    )
    node = SimulatedNode("node_a", "Approach A", 0.0)
    m1 = node.publish_observation("sc", 1.0, "APPROACH", 10.0, 40.0, None, "MONITORING", 2.0)
    m2 = node.publish_observation("sc", 0.5, "APPROACH", 5.0, 40.0, None, "MONITORING", 2.0)
    assert m1 is not None and m2 is not None
    # Send m1 (deliver at 1.05s) before m2 (deliver at 0.55s)
    sim.send(m1, 1.0)
    sim.send(m2, 0.5)

    due = sim.receive_due(2.0)
    assert len(due) == 2
    assert due[0][0].message_id == m2.message_id
    assert due[1][0].message_id == m1.message_id

    # Validator rejects m1 if m2 (seq=2) arrived first, or accepts in chronological order
    val = MessageFreshnessValidator(heartbeat_timeout_s=3.0)
    ok_first, _ = val.ingest(due[0][0], 2.0)
    ok_second, _ = val.ingest(due[1][0], 2.0)
    assert ok_first is True
    assert ok_second is False  # seq=1 <= seq=2


def test_communication_simulation_is_deterministically_repeatable() -> None:
    cfg = load_scenario_config(ROOT_DIR / "config" / "demo_oncoming_conflict.yaml")
    steps1, ev1, _ = run_synthetic_scenario(cfg, packet_loss_override=0.15)
    steps2, ev2, _ = run_synthetic_scenario(cfg, packet_loss_override=0.15)
    assert [s.risk_result.state for s in steps1] == [s.risk_result.state for s in steps2]
    assert ev1 == ev2
