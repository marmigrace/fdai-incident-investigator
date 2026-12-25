"""Load the three fixed recorded scenarios (synthetic data)."""

from __future__ import annotations

import json
import re
from importlib import resources
from typing import Any

from .models import KINDS, Alert, Evidence, parse_ts
from .telemetry import FixtureTelemetry

SCENARIOS = ("slow-dependency", "failed-deployment", "db-pool-exhaustion")
MAX_RECORDS = 10_000
MAX_FIELD = 10_000
MAX_VALUE = 1e15
ID = r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}"


def _read(name: str) -> Any:
    return json.loads(resources.files("fdai_investigator.fixtures").joinpath(name).read_text("utf-8"))


def _text(raw: dict[str, Any], key: str) -> str:
    value = raw.get(key, "")
    if not isinstance(value, str) or len(value) > MAX_FIELD:
        raise ValueError(f"record field {key!r} must be text of at most {MAX_FIELD} characters")
    return value


def _value(raw: dict[str, Any]) -> float | None:
    value = raw.get("value")
    if value is None:
        return None
    # A bound also refuses nan and infinity, which would otherwise pass or fail every threshold silently.
    if isinstance(value, bool) or not isinstance(value, int | float) or not abs(value) <= MAX_VALUE:
        raise ValueError("record field 'value' must be a finite number")
    return value


def _evidence(raw: Any) -> Evidence:
    if not isinstance(raw, dict):
        raise ValueError("each record must be an object")
    ident, kind = _text(raw, "id"), _text(raw, "kind")
    if not re.fullmatch(ID, ident):
        raise ValueError(f"bad evidence id {ident[:80]!r}")
    if kind not in KINDS:
        raise ValueError(f"unknown evidence kind {kind[:80]!r}")
    stamp = _text(raw, "ts")
    if not stamp and kind != "runbook":
        raise ValueError(f"record {ident} needs a timestamp")
    return Evidence(
        id=ident,
        kind=kind,
        ts=parse_ts(stamp) if stamp else None,
        service=_text(raw, "service"),
        name=_text(raw, "name"),
        value=_value(raw),
        text=_text(raw, "text"),
    )


def load_records(raw: Any) -> list[Evidence]:
    """Validate raw records. Anything malformed or oversized is refused, never repaired."""
    if not isinstance(raw, list) or len(raw) > MAX_RECORDS:
        raise ValueError(f"records must be a list of at most {MAX_RECORDS}")
    return [_evidence(r) for r in raw]


def load_scenario(name: str) -> tuple[Alert, FixtureTelemetry]:
    if name not in SCENARIOS:
        raise KeyError(f"unknown scenario {name!r}; choose from {', '.join(SCENARIOS)}")
    data = _read(f"{name}.json")
    records = load_records(data["records"] + _read("runbooks.json"))
    a = data["alert"]
    return Alert(a["service"], parse_ts(a["start"]), parse_ts(a["end"])), FixtureTelemetry(records)
