"""Safety state machine with hysteresis and immediate high-risk escalation."""

from __future__ import annotations

from dataclasses import dataclass

from netra.safety.models import RiskResult, SafetyState


@dataclass(frozen=True)
class StateTransition:
    """Recorded transition between safety states."""

    timestamp_s: float
    from_state: SafetyState
    to_state: SafetyState
    reasons: list[str]
    inputs_snapshot: dict


class SafetyStateMachine:
    """Stateful wrapper around RiskResult to prevent alert flickering.

    Design rules (PRD Section 11.4):
    - Never delay HIGH_RISK or SYSTEM_FAULT escalation.
    - Require configurable persistence counts before downgrading or entering
      lower-severity states.
    """

    def __init__(
        self,
        initial_state: SafetyState = SafetyState.DATA_UNCERTAIN,
        entry_persistence: int = 2,
        exit_persistence: int = 3,
    ) -> None:
        if entry_persistence < 1 or exit_persistence < 1:
            raise ValueError("Persistence counts must be >= 1.")
        self.current_state: SafetyState = initial_state
        self.entry_persistence = entry_persistence
        self.exit_persistence = exit_persistence
        self._pending_state: SafetyState | None = None
        self._pending_count: int = 0
        self.transitions: list[StateTransition] = []

    def reset(self, initial_state: SafetyState = SafetyState.DATA_UNCERTAIN) -> None:
        """Reset state machine history and pending counters."""
        self.current_state = initial_state
        self._pending_state = None
        self._pending_count = 0
        self.transitions.clear()

    def update(self, risk_result: RiskResult) -> RiskResult:
        """Apply hysteresis to a raw RiskResult and return the stabilized result."""
        raw = risk_result.state

        if raw == self.current_state:
            self._pending_state = None
            self._pending_count = 0
            return risk_result

        # Immediate escalation for critical states (never delay HIGH_RISK or SYSTEM_FAULT)
        if raw in (SafetyState.HIGH_RISK, SafetyState.SYSTEM_FAULT):
            self._commit_transition(raw, risk_result)
            return risk_result

        # Immediate transition into DATA_UNCERTAIN from NORMAL_MONITORING (fail-safe)
        if raw == SafetyState.DATA_UNCERTAIN and self.current_state == SafetyState.NORMAL_MONITORING:
            self._commit_transition(raw, risk_result)
            return risk_result

        # Hysteresis for other transitions
        required = (
            self.exit_persistence
            if raw == SafetyState.NORMAL_MONITORING
            else self.entry_persistence
        )

        if self._pending_state == raw:
            self._pending_count += 1
        else:
            self._pending_state = raw
            self._pending_count = 1

        if self._pending_count >= required:
            self._commit_transition(raw, risk_result)
            return risk_result

        # Hold current state until persistence threshold is met
        held_reasons = list(risk_result.reasons) + [
            f"State held at {self.current_state.value} pending hysteresis "
            f"({self._pending_count}/{required} toward {raw.value})."
        ]
        return risk_result.model_copy(
            update={"state": self.current_state, "reasons": held_reasons}
        )

    def _commit_transition(self, new_state: SafetyState, risk_result: RiskResult) -> None:
        prev = self.current_state
        self.current_state = new_state
        self._pending_state = None
        self._pending_count = 0
        self.transitions.append(
            StateTransition(
                timestamp_s=risk_result.timestamp_s,
                from_state=prev,
                to_state=new_state,
                reasons=list(risk_result.reasons),
                inputs_snapshot=dict(risk_result.inputs_snapshot),
            )
        )
