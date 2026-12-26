"""Integration tests for event logging and CSV/JSON export."""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parents[2]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from netra.config.loader import load_scenario_config
from netra.simulation.scenarios import run_synthetic_scenario
from netra.storage.event_store import EventStore
from netra.storage.export import export_events_csv, export_events_json


def test_event_store_and_exports(tmp_path: Path) -> None:
    cfg = load_scenario_config(ROOT_DIR / "config" / "demo_restricted_sight.yaml")
    steps, _, _ = run_synthetic_scenario(cfg)

    store = EventStore(jsonl_path=tmp_path / "events.jsonl")
    for s in steps:
        store.record(s.risk_result, cfg.scenario_id)

    assert len(store.records) == len(steps)
    assert (tmp_path / "events.jsonl").exists()

    csv_text = export_events_csv(store.records)
    rows = list(csv.DictReader(io.StringIO(csv_text)))
    assert len(rows) == len(steps)
    assert rows[0]["scenario_id"] == cfg.scenario_id

    json_text = export_events_json(store.records)
    parsed = json.loads(json_text)
    assert len(parsed) == len(steps)
    assert "inputs_snapshot" in parsed[0]
