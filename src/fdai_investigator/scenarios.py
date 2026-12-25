"""Load the three fixed recorded scenarios (synthetic data)."""

from __future__ import annotations

import json
from importlib import resources
from typing import Any

from .models import Alert, Evidence, parse_ts
from .telemetry import FixtureTelemetry

SCENARIOS = ("slow-dependency", "failed-deployment", "db-pool-exhaustion")


def _read(name: str) -> Any:
    return json.loads(resources.files("fdai_investigator.fixtures").joinpath(name).read_text("utf-8"))


def _evidence(raw: dict[str, Any]) -> Evidence:
    return Evidence(
        id=raw["id"],
        kind=raw["kind"],
        ts=parse_ts(raw["ts"]) if raw.get("ts") else None,
        service=raw.get("service", ""),
        name=raw.get("name", ""),
        value=raw.get("value"),
        text=raw.get("text", ""),
    )


def load_scenario(name: str) -> tuple[Alert, FixtureTelemetry]:
    if name not in SCENARIOS:
        raise KeyError(f"unknown scenario {name!r}; choose from {', '.join(SCENARIOS)}")
    data = _read(f"{name}.json")
    records = [_evidence(r) for r in data["records"] + _read("runbooks.json")]
    a = data["alert"]
    return Alert(a["service"], parse_ts(a["start"]), parse_ts(a["end"])), FixtureTelemetry(records)
