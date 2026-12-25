"""Read-only recorded-fixture telemetry adapter and the tool allowlist.

The adapter has query methods only. The toolbox is the single entry point the
investigator uses, and it refuses any tool name outside ALLOWED_TOOLS.
"""

from __future__ import annotations

import inspect
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

from .models import Evidence, fmt_ts

MAX_WINDOW = timedelta(hours=1)
DEFAULT_LIMIT = 50
MAX_LIMIT = 200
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


def _check_limit(limit: int) -> None:
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= MAX_LIMIT:
        raise QueryError(f"limit must be an integer 1..{MAX_LIMIT}, got {limit!r}")


def _show(value: object) -> str:
    return fmt_ts(value) if isinstance(value, datetime) and value.tzinfo else repr(value)


class FixtureTelemetry:
    """Serves recorded evidence. Query methods only; nothing here changes state."""

    def __init__(self, records: Iterable[Evidence]) -> None:
        ordered = tuple(sorted(records, key=lambda e: (e.ts or _EPOCH, e.id)))
        dupes = sorted(i for i, n in Counter(e.id for e in ordered).items() if n > 1)
        if dupes:
            raise ValueError(f"duplicate evidence id {', '.join(dupes)}")
        self._records = ordered

    def _select(self, kind: str, start: datetime, end: datetime, limit: int) -> QueryResult:
        _check_limit(limit)
        for bound in (start, end):
            if not isinstance(bound, datetime) or bound.utcoffset() is None:
                raise QueryError("window bounds must be datetimes with a UTC offset")
        if end <= start:
            raise QueryError("window end must be after start")
        if end - start > MAX_WINDOW:
            raise QueryError(f"window longer than {MAX_WINDOW}")
        hits: list[Evidence] = []
        for e in self._records:
            if e.kind == kind and e.ts is not None and start <= e.ts < end:
                hits.append(e)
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
        _check_limit(limit)
        if not isinstance(query, str):
            raise QueryError("query must be a string")
        needle = query.lower()
        hits = [
            e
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
            window = f" {_show(kwargs['start'])}..{_show(kwargs.get('end'))}"
        label = f"{tool}{window or ' ' + repr(kwargs.get('query'))}"
        method = getattr(self.telemetry, tool)
        try:
            try:
                inspect.signature(method).bind(**kwargs)
            except TypeError as exc:
                raise QueryError(f"bad arguments for {tool}: {exc}") from None
            result: QueryResult = method(**kwargs)
        except QueryError:
            self._calls.append(f"{label} REJECTED")
            raise
        self._calls.append(label)
        return result

    @property
    def calls(self) -> tuple[str, ...]:
        return tuple(self._calls)
