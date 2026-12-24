"""Read-only recorded-fixture telemetry adapter and the tool allowlist.

The adapter has query methods only. The toolbox is the single entry point the
investigator uses, and it refuses any tool name outside ALLOWED_TOOLS.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

from .models import Evidence, fmt_ts

MAX_WINDOW = timedelta(hours=1)
DEFAULT_LIMIT = 50
MAX_LIMIT = 200
MAX_TEXT = 300
ALLOWED_TOOLS = frozenset(
    {"query_metrics", "query_traces", "query_logs", "query_changes", "search_runbooks"}
)
_EPOCH = datetime.min.replace(tzinfo=UTC)


class QueryError(ValueError):
    """A query broke a bound (window, limit)."""


class ToolNotAllowed(PermissionError):
    """A tool outside the read-only allowlist was requested."""


@dataclass(frozen=True)
class QueryResult:
    items: tuple[Evidence, ...]
    truncated: bool


def _clip(e: Evidence) -> Evidence:
    if len(e.text) <= MAX_TEXT:
        return e
    return Evidence(e.id, e.kind, e.ts, e.service, e.name, e.value, e.text[:MAX_TEXT], e.simulated)


class FixtureTelemetry:
    """Serves recorded evidence. Query methods only; nothing here changes state."""

    def __init__(self, records: Iterable[Evidence]) -> None:
        self._records = tuple(sorted(records, key=lambda e: (e.ts or _EPOCH, e.id)))

    def _select(self, kind: str, start: datetime, end: datetime, limit: int) -> QueryResult:
        if not 1 <= limit <= MAX_LIMIT:
            raise QueryError(f"limit must be 1..{MAX_LIMIT}, got {limit}")
        if end <= start:
            raise QueryError("window end must be after start")
        if end - start > MAX_WINDOW:
            raise QueryError(f"window longer than {MAX_WINDOW}")
        hits: list[Evidence] = []
        for e in self._records:
            if e.kind == kind and e.ts is not None and start <= e.ts < end:
                hits.append(_clip(e))
                if len(hits) > limit:
                    break
        return QueryResult(tuple(hits[:limit]), len(hits) > limit)

    def query_metrics(self, start: datetime, end: datetime, limit: int = DEFAULT_LIMIT) -> QueryResult:
        return self._select("metric", start, end, limit)

    def query_traces(self, start: datetime, end: datetime, limit: int = DEFAULT_LIMIT) -> QueryResult:
        return self._select("trace", start, end, limit)

    def query_logs(self, start: datetime, end: datetime, limit: int = DEFAULT_LIMIT) -> QueryResult:
        return self._select("log", start, end, limit)

    def query_changes(self, start: datetime, end: datetime, limit: int = DEFAULT_LIMIT) -> QueryResult:
        return self._select("config_change", start, end, limit)

    def search_runbooks(self, query: str, limit: int = 3) -> QueryResult:
        if not 1 <= limit <= MAX_LIMIT:
            raise QueryError(f"limit must be 1..{MAX_LIMIT}, got {limit}")
        needle = query.lower()
        hits = [
            _clip(e)
            for e in self._records
            if e.kind == "runbook" and needle in f"{e.name} {e.text}".lower()
        ]
        return QueryResult(tuple(hits[:limit]), len(hits) > limit)


@dataclass
class ReadOnlyToolbox:
    """Dispatches only allowlisted tool names and keeps an audit of the calls."""

    telemetry: FixtureTelemetry
    _calls: list[str] = field(default_factory=list)

    def call(self, tool: str, /, **kwargs: Any) -> QueryResult:
        if tool not in ALLOWED_TOOLS:
            raise ToolNotAllowed(f"tool {tool!r} is not in the read-only allowlist")
        window = ""
        if "start" in kwargs:
            window = f" {fmt_ts(kwargs['start'])}..{fmt_ts(kwargs['end'])}"
        result: QueryResult = getattr(self.telemetry, tool)(**kwargs)
        self._calls.append(f"{tool}{window or ' ' + repr(kwargs.get('query'))}")
        return result

    @property
    def calls(self) -> tuple[str, ...]:
        return tuple(self._calls)
