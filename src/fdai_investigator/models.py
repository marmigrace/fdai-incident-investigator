"""Plain data types shared by the adapter and the investigator. All frozen."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

KINDS = ("metric", "trace", "log", "config_change", "runbook")


def parse_ts(value: str) -> datetime:
    """Parse an ISO-8601 timestamp that carries a UTC offset."""
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        raise ValueError(f"timestamp needs a UTC offset: {value!r}")
    return parsed.astimezone(UTC)


def fmt_ts(value: datetime) -> str:
    return value.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass(frozen=True)
class Evidence:
    """One recorded observation. Everything here is observed, never inferred."""

    id: str
    kind: str
    ts: datetime | None  # None for runbooks, which are documents
    service: str
    name: str
    value: float | None
    text: str
    simulated: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "kind": self.kind,
            "ts": fmt_ts(self.ts) if self.ts else None,
            "service": self.service,
            "name": self.name,
            "value": self.value,
            "text": self.text,
            "label": "observed",
            "simulated": self.simulated,
        }


def _detail(e: Evidence) -> str:
    head = f"{e.name}={e.value:g}" if e.value is not None else e.name
    return f"{head} {e.text}".strip() if e.kind == "metric" else (e.text or head)


@dataclass(frozen=True)
class Alert:
    service: str
    start: datetime
    end: datetime


@dataclass(frozen=True)
class Hypothesis:
    """An inference. Fields up to is_inference follow contracts/hypothesis.schema.json."""

    id: str
    statement: str
    confidence: float
    evidence_ids: tuple[str, ...]
    counter_evidence_ids: tuple[str, ...]
    is_inference: bool
    recommended_checks: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "statement": self.statement,
            "confidence": self.confidence,
            "evidence_ids": list(self.evidence_ids),
            "counter_evidence_ids": list(self.counter_evidence_ids),
            "is_inference": self.is_inference,
            "recommended_checks": list(self.recommended_checks),
        }


@dataclass(frozen=True)
class Report:
    alert: Alert
    evidence: tuple[Evidence, ...]
    timeline: tuple[Evidence, ...]
    hypotheses: tuple[Hypothesis, ...]
    rejected: tuple[tuple[str, tuple[str, ...]], ...]
    abstained: bool
    abstain_reason: str
    truncated: bool
    tool_calls: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "alert": {
                "service": self.alert.service,
                "start": fmt_ts(self.alert.start),
                "end": fmt_ts(self.alert.end),
            },
            "simulated": True,
            "abstained": self.abstained,
            "abstain_reason": self.abstain_reason,
            "truncated": self.truncated,
            "tool_calls": list(self.tool_calls),
            "timeline": [e.to_dict() for e in self.timeline],
            "hypotheses": [h.to_dict() for h in self.hypotheses],
            "rejected": [{"id": i, "problems": list(p)} for i, p in self.rejected],
            "evidence": [e.to_dict() for e in self.evidence],
        }

    def render(self) -> str:
        lines = [
            f"Investigation of {self.alert.service} "
            f"{fmt_ts(self.alert.start)} to {fmt_ts(self.alert.end)} (SIMULATED fixture data)",
            "",
            "Timeline (observed):",
        ]
        lines += [
            f"  {fmt_ts(e.ts)}  {e.id}  {e.kind}  {e.service}: {_detail(e)}"
            for e in self.timeline
            if e.ts
        ]
        lines.append("")
        if self.abstained:
            lines.append(f"ABSTAINED: {self.abstain_reason}")
        lines.append("Hypotheses (inferred, ranked):")
        for rank, h in enumerate(self.hypotheses, 1):
            lines.append(f"  {rank}. [{h.confidence:.2f}] {h.statement}")
            lines.append(f"     supporting: {', '.join(h.evidence_ids) or 'none'}")
            lines.append(f"     conflicting: {', '.join(h.counter_evidence_ids) or 'none'}")
            lines += [f"     check: {c}" for c in h.recommended_checks]
        if not self.hypotheses:
            lines.append("  none")
        for hid, problems in self.rejected:
            lines.append(f"REJECTED {hid}: {'; '.join(problems)}")
        if self.truncated:
            lines.append("NOTE: a query hit its row cap; evidence may be incomplete.")
        return "\n".join(lines)
