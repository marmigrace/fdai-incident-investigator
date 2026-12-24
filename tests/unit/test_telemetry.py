from datetime import UTC, datetime, timedelta

import pytest

from fdai_investigator.models import Evidence, parse_ts
from fdai_investigator.scenarios import load_scenario
from fdai_investigator.telemetry import (
    ALLOWED_TOOLS,
    MAX_LIMIT,
    MAX_TEXT,
    FixtureTelemetry,
    QueryError,
    ReadOnlyToolbox,
    ToolNotAllowed,
)

T0 = datetime(2026, 3, 1, 10, 0, tzinfo=UTC)


def _metric(i: int, ts: datetime, text: str = "") -> Evidence:
    return Evidence(f"M-{i}", "metric", ts, "svc", "m", 1.0, text)


def test_window_is_half_open_and_excludes_outside_records() -> None:
    tel = FixtureTelemetry([_metric(1, T0 - timedelta(seconds=1)), _metric(2, T0),
                           _metric(3, T0 + timedelta(minutes=5))])
    ids = [e.id for e in tel.query_metrics(T0, T0 + timedelta(minutes=5)).items]
    assert ids == ["M-2"]


def test_record_before_window_in_scenario_is_not_retrieved() -> None:
    alert, tel = load_scenario("slow-dependency")
    ids = {e.id for e in tel.query_metrics(alert.start, alert.end).items}
    assert "M-000" not in ids and "M-001" in ids


@pytest.mark.parametrize("delta", [timedelta(0), timedelta(seconds=-5), timedelta(hours=1, seconds=1)])
def test_bad_window_rejected(delta: timedelta) -> None:
    with pytest.raises(QueryError):
        FixtureTelemetry([]).query_logs(T0, T0 + delta)


@pytest.mark.parametrize("limit", [0, -1, MAX_LIMIT + 1])
def test_bad_limit_rejected(limit: int) -> None:
    with pytest.raises(QueryError):
        FixtureTelemetry([]).query_metrics(T0, T0 + timedelta(minutes=1), limit=limit)
    with pytest.raises(QueryError):
        FixtureTelemetry([]).search_runbooks("x", limit=limit)


def test_row_cap_truncates_large_data_and_says_so() -> None:
    rows = [_metric(i, T0 + timedelta(milliseconds=i)) for i in range(10_000)]
    res = FixtureTelemetry(rows).query_metrics(T0, T0 + timedelta(minutes=30), limit=50)
    assert len(res.items) == 50 and res.truncated is True


def test_exact_limit_is_not_flagged_truncated() -> None:
    rows = [_metric(i, T0 + timedelta(seconds=i)) for i in range(5)]
    res = FixtureTelemetry(rows).query_metrics(T0, T0 + timedelta(minutes=1), limit=5)
    assert len(res.items) == 5 and res.truncated is False


def test_text_is_clipped() -> None:
    tel = FixtureTelemetry([_metric(1, T0, "x" * 5000)])
    assert len(tel.query_metrics(T0, T0 + timedelta(minutes=1)).items[0].text) == MAX_TEXT


def test_special_characters_pass_through_as_data() -> None:
    text = "'; DROP TABLE logs; -- \u2603 \U0001f525 | where 1==1"
    tel = FixtureTelemetry([Evidence("L-1", "log", T0, "s", "n", None, text)])
    assert tel.query_logs(T0, T0 + timedelta(minutes=1)).items[0].text == text


def test_runbook_search_is_case_insensitive_and_empty_when_no_match() -> None:
    _, tel = load_scenario("slow-dependency")
    assert [r.id for r in tel.search_runbooks("SLOW DEPENDENCY").items] == ["RB-001"]
    assert tel.search_runbooks("nonexistent-term").items == ()


def test_naive_timestamp_rejected() -> None:
    with pytest.raises(ValueError):
        parse_ts("2026-03-01T10:00:00")


def test_toolbox_refuses_unlisted_tools_and_audits_allowed_ones() -> None:
    box = ReadOnlyToolbox(FixtureTelemetry([]))
    for bad in ("restart_pod", "delete_deployment", "__init__", "query_metrics ", ""):
        with pytest.raises(ToolNotAllowed):
            box.call(bad)
    box.call("query_logs", start=T0, end=T0 + timedelta(minutes=1))
    assert len(box.calls) == 1 and box.calls[0].startswith("query_logs")
    assert ALLOWED_TOOLS == {"query_metrics", "query_traces", "query_logs", "query_changes", "search_runbooks"}
