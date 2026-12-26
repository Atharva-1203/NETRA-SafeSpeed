"""CSV and JSON export helpers for EventRecord lists."""

from __future__ import annotations

import csv
import io
import json

from netra.storage.event_store import EventRecord


def export_events_csv(records: list[EventRecord]) -> str:
    """Serialize event records to CSV string."""
    buf = io.StringIO()
    fieldnames = [
        "timestamp_s",
        "scenario_id",
        "track_id",
        "state",
        "estimated_speed_kmh",
        "advisory_speed_kmh",
        "stopping_distance_m",
        "available_sight_distance_m",
        "stopping_margin_m",
        "conflict_category",
        "confidence",
        "reasons",
        "data_quality_flags",
    ]
    writer = csv.DictWriter(buf, fieldnames=fieldnames)
    writer.writeheader()
    for r in records:
        writer.writerow(
            {
                "timestamp_s": r.timestamp_s,
                "scenario_id": r.scenario_id,
                "track_id": r.track_id or "",
                "state": r.state,
                "estimated_speed_kmh": r.estimated_speed_kmh if r.estimated_speed_kmh is not None else "",
                "advisory_speed_kmh": round(r.advisory_speed_kmh, 2) if r.advisory_speed_kmh is not None else "",
                "stopping_distance_m": round(r.stopping_distance_m, 2) if r.stopping_distance_m is not None else "",
                "available_sight_distance_m": r.available_sight_distance_m,
                "stopping_margin_m": round(r.stopping_margin_m, 2) if r.stopping_margin_m is not None else "",
                "conflict_category": r.conflict_category or "",
                "confidence": round(r.confidence, 3),
                "reasons": " | ".join(r.reasons),
                "data_quality_flags": ";".join(r.data_quality_flags),
            }
        )
    return buf.getvalue()


def export_events_json(records: list[EventRecord]) -> str:
    """Serialize event records (including inputs_snapshot) to JSON string."""
    payload = [r.__dict__ for r in records]
    return json.dumps(payload, indent=2, default=str)
