from typing import Any

import pytest

from fdai_investigator.scenarios import MAX_FIELD, MAX_RECORDS, load_records

GOOD = {"id": "M-1", "kind": "metric", "ts": "2026-03-01T10:00:00Z", "service": "svc", "name": "m", "value": 1}


def test_a_valid_record_loads_unchanged() -> None:
    (e,) = load_records([GOOD])
    assert (e.id, e.kind, e.service, e.name, e.value, e.text) == ("M-1", "metric", "svc", "m", 1, "")


@pytest.mark.parametrize("change", [
    {"value": "high"}, {"value": True}, {"value": float("nan")}, {"value": float("inf")}, {"value": 10**400},
    {"value": [1]}, {"kind": "secret"}, {"kind": None}, {"ts": None}, {"ts": ""}, {"ts": 5}, {"ts": "yesterday"},
    {"service": 7}, {"text": None}, {"text": "x" * (MAX_FIELD + 1)}, {"id": ""}, {"id": "M 1"}, {"id": "M-1\n"},
    {"id": "M\u202e1"}, {"id": "x" * 65}, {"id": 3},
])
def test_a_malformed_record_is_refused(change: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        load_records([{**GOOD, **change}])


@pytest.mark.parametrize("raw", [None, {}, "x", ["x"], [GOOD] * (MAX_RECORDS + 1)])
def test_a_malformed_or_oversized_list_is_refused(raw: object) -> None:
    with pytest.raises(ValueError):
        load_records(raw)


def test_a_runbook_needs_no_timestamp() -> None:
    (e,) = load_records([{"id": "RB-1", "kind": "runbook", "name": "n", "text": "t"}])
    assert e.ts is None
