"""Unit tests for safety state machine hysteresis and fail-safe transitions."""

from __future__ import annotations

from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parents[2]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from netra.safety.models import RiskResult, SafetyState
from netra.safety.state_machine import SafetyStateMachine


def _mk_result(ts: float, state: SafetyState) -> RiskResult:
    return RiskResult(
        timestamp_s=ts,
        state=state,
        available_sight_distance_m=60.0,
        confidence=0.9,
        reasons=[f"test-{state.value}"],
    )


def test_high_risk_escalates_immediately_without_hysteresis() -> None:
    sm = SafetyStateMachine(
        initial_state=SafetyState.NORMAL_MONITORING,
        entry_persistence=3,
        exit_persistence=4,
    )
    out = sm.update(_mk_result(1.0, SafetyState.HIGH_RISK))
    assert out.state == SafetyState.HIGH_RISK
    assert sm.current_state == SafetyState.HIGH_RISK
    assert len(sm.transitions) == 1


def test_downgrade_to_normal_monitoring_requires_exit_persistence() -> None:
    sm = SafetyStateMachine(
        initial_state=SafetyState.SLOW_NOW,
        entry_persistence=2,
        exit_persistence=3,
    )
    assert sm.update(_mk_result(1.0, SafetyState.NORMAL_MONITORING)).state == SafetyState.SLOW_NOW
    assert sm.update(_mk_result(1.5, SafetyState.NORMAL_MONITORING)).state == SafetyState.SLOW_NOW
    assert sm.update(_mk_result(2.0, SafetyState.NORMAL_MONITORING)).state == SafetyState.NORMAL_MONITORING
    assert len(sm.transitions) == 1


def test_normal_to_data_uncertain_is_immediate_failsafe() -> None:
    sm = SafetyStateMachine(
        initial_state=SafetyState.NORMAL_MONITORING,
        entry_persistence=3,
        exit_persistence=3,
    )
    out = sm.update(_mk_result(1.0, SafetyState.DATA_UNCERTAIN))
    assert out.state == SafetyState.DATA_UNCERTAIN
