"""Gather bounded read-only evidence, rank hypotheses, abstain when thin."""

from __future__ import annotations

from collections.abc import Collection

from .models import Alert, Evidence, Hypothesis, Report
from .rules import RULES, Rule, Signal
from .telemetry import FixtureTelemetry, ReadOnlyToolbox

ABSTAIN_BELOW = 0.5
AMBIGUOUS_GAP = 0.1
SINGLE_SOURCE_CAP = 0.4
MAX_CONFIDENCE = 0.9  # a root cause is always an inference
CONFLICT_PENALTY = 0.2
_TOOLS = ("query_metrics", "query_traces", "query_logs", "query_changes")


def vet_hypothesis(h: Hypothesis, known_ids: Collection[str]) -> tuple[str, ...]:
    """Return the reasons a claim is unsupported. An empty tuple means it passes."""
    problems: list[str] = []
    if not h.evidence_ids:
        problems.append("cites no supporting evidence")
    problems += [f"unknown evidence id {i}" for i in h.evidence_ids if i not in known_ids]
    problems += [f"unknown counter-evidence id {i}" for i in h.counter_evidence_ids if i not in known_ids]
    if set(h.evidence_ids) & set(h.counter_evidence_ids):
        problems.append("same id cited as support and as conflict")
    if not 0.0 <= h.confidence <= 1.0:
        problems.append("confidence outside 0..1")
    return tuple(problems)


def _matching(signal: Signal, evidence: tuple[Evidence, ...]) -> list[str]:
    return [e.id for e in evidence if signal.matches(e)]


def _score(rule: Rule, evidence: tuple[Evidence, ...]) -> Hypothesis | None:
    support_ids: set[str] = set()
    got = total = 0
    for s in rule.support:
        total += s.weight
        ids = _matching(s, evidence)
        if ids:
            got += s.weight
            support_ids.update(ids)
    if not support_ids:
        return None
    counter_ids: set[str] = set()
    conflicts = 0
    for s in rule.conflict:
        ids = _matching(s, evidence)
        if ids:
            conflicts += 1
            counter_ids.update(ids)
    confidence = got / total - CONFLICT_PENALTY * conflicts
    kinds = {e.kind for e in evidence if e.id in support_ids}
    if len(kinds) < 2:
        confidence = min(confidence, SINGLE_SOURCE_CAP)
    confidence = round(max(0.0, min(confidence, MAX_CONFIDENCE)), 2)
    return Hypothesis(
        id=rule.id,
        statement=rule.statement,
        confidence=confidence,
        evidence_ids=tuple(sorted(support_ids)),
        counter_evidence_ids=tuple(sorted(counter_ids)),
        is_inference=True,
        recommended_checks=rule.checks,
    )


def investigate(alert: Alert, telemetry: FixtureTelemetry) -> Report:
    box = ReadOnlyToolbox(telemetry)
    gathered: dict[str, Evidence] = {}
    truncated = False
    for tool in _TOOLS:
        result = box.call(tool, start=alert.start, end=alert.end)
        truncated = truncated or result.truncated
        gathered.update((e.id, e) for e in result.items)
    telemetry_evidence = tuple(gathered.values())

    scored = [(rule, _score(rule, telemetry_evidence)) for rule in RULES]
    hypotheses: list[Hypothesis] = []
    for rule, h in scored:
        if h is None:
            continue
        runbooks = box.call("search_runbooks", query=rule.runbook_term, limit=1).items
        gathered.update((r.id, r) for r in runbooks)
        checks = h.recommended_checks + tuple(f"Follow runbook {r.id}: {r.name}." for r in runbooks)
        hypotheses.append(
            Hypothesis(h.id, h.statement, h.confidence, h.evidence_ids, h.counter_evidence_ids,
                       h.is_inference, checks)
        )

    known = set(gathered)
    accepted: list[Hypothesis] = []
    rejected: list[tuple[str, tuple[str, ...]]] = []
    for h in hypotheses:
        problems = vet_hypothesis(h, known)
        if problems:
            rejected.append((h.id, problems))
        else:
            accepted.append(h)
    ranked = tuple(sorted(accepted, key=lambda h: (-h.confidence, h.id)))

    reason = ""
    if not ranked:
        reason = "no hypothesis has supporting evidence in the window"
    elif ranked[0].confidence < ABSTAIN_BELOW:
        reason = f"best confidence {ranked[0].confidence:.2f} is below {ABSTAIN_BELOW}"
    elif len(ranked) > 1 and (
        ranked[1].confidence >= ABSTAIN_BELOW
        and ranked[0].confidence - ranked[1].confidence < AMBIGUOUS_GAP
    ):
        reason = "top two hypotheses are too close to separate"

    evidence = tuple(sorted(gathered.values(), key=lambda e: e.id))
    timeline = tuple(sorted((e for e in evidence if e.ts), key=lambda e: (e.ts, e.id)))
    return Report(alert, evidence, timeline, ranked, tuple(rejected), bool(reason), reason,
                  truncated, box.calls)
