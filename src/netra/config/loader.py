"""YAML scenario and default configuration loader."""

from __future__ import annotations

from pathlib import Path

import yaml

from netra.config.models import ScenarioConfig


def load_scenario_config(path: str | Path) -> ScenarioConfig:
    """Load and validate a ScenarioConfig from a YAML file."""
    cfg_path = Path(path)
    if not cfg_path.exists():
        raise FileNotFoundError(f"Scenario config not found: {cfg_path}")

    with cfg_path.open("r", encoding="utf-8") as fh:
        raw = yaml.safe_load(fh)

    if not isinstance(raw, dict):
        raise ValueError(f"Scenario config must be a YAML mapping: {cfg_path}")

    return ScenarioConfig.model_validate(raw)


def discover_scenarios(config_dir: str | Path = "config") -> dict[str, Path]:
    """Return mapping of scenario_id -> YAML path for demo scenario files."""
    base = Path(config_dir)
    if not base.exists():
        return {}
    found: dict[str, Path] = {}
    for yml in sorted(base.glob("demo_*.yaml")):
        cfg = load_scenario_config(yml)
        found[cfg.scenario_id] = yml
    return found
