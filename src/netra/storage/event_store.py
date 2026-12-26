"""Local JSONL and in-memory event store for risk results and state transitions."""

from __future__ import annotations

from dataclasses import dataclass, field
import json
from pathlib import Path
from typing import Any

from netra.safety.models import RiskResult


@dataclass
class EventRecord:
    """Serializable event log entry."""

    timestamp_s: float
    scenario_id: str
    track_id: str | None
    state: str
    estimated_speed_kmh: float | None
    advisory_speed_kmh: float | None
    stopping_distance_m: float | None
    available_sight_distance_m: float
    stopping_margin_m: float | None
    conflict_category: str | None
    confidence: float
    reasons: list[str]
    data_quality_flags: list[str]
    inputs_snapshot: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_risk_result(cls, res: RiskResult, scenario_id: str) -> "EventRecord":
        return cls(
            timestamp_s=res.timestamp_s,
            scenario_id=scenario_id,
            track_id=res.track_id,
            state=res.state.value,
            estimated_speed_kmh=res.estimated_speed_kmh,
            advisory_speed_kmh=res.advisory_speed_kmh,
            stopping_distance_m=res.stopping_distance_m,
            available_sight_distance_m=res.available_sight_distance_m,
            stopping_margin_m=res.stopping_margin_m,
            conflict_category=res.conflict_probability_or_category,
            confidence=res.confidence,
            reasons=list(res.reasons),
            data_quality_flags=list(res.data_quality_flags),
            inputs_snapshot=dict(res.inputs_snapshot),
        )


class EventStore:
    """Manages session event history with optional local JSONL persistence."""

    def __init__(self, jsonl_path: Path | None = None) -> None:
        self.jsonl_path = jsonl_path
        self.records: list[EventRecord] = []

    def clear(self) -> None:
        """Reset stored events in memory and remove session file if present."""
        self.records.clear()
        if self.jsonl_path is not None and self.jsonl_path.exists():
            self.jsonl_path.unlink()

    def record(self, res: RiskResult, scenario_id: str) -> EventRecord:
        """Append a RiskResult to the store."""
        rec = EventRecord.from_risk_result(res, scenario_id)
        self.records.append(rec)
        if self.jsonl_path is not None:
            self.jsonl_path.parent.mkdir(parents=True, exist_ok=True)
            with self.jsonl_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(rec.__dict__, default=str) + "\n")
        return rec
