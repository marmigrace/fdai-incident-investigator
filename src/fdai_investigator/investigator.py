"""Gather bounded read-only evidence, rank hypotheses, abstain when thin."""

from __future__ import annotations

from collections.abc import Collection, Iterable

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


def _score(
    rule: Rule, evidence: tuple[Evidence, ...], service: str, *, own_conflicts_only: bool = False
) -> Hypothesis | None:
    """Support must come from the alerted service. Conflict may come from any service."""
    own = tuple(e for e in evidence if e.service == service)
    support_ids: set[str] = set()
    got = total = 0
    for s in rule.support:
        total += s.weight
        ids = _matching(s, own)
        if ids:
            got += s.weight
            support_ids.update(ids)
    if not support_ids:
        return None
    counter_ids: set[str] = set()
    conflicts = 0
    for s in rule.conflict:
        ids = _matching(s, own if own_conflicts_only else evidence)
        if ids:
            conflicts += 1
            counter_ids.update(ids)
    confidence = got / total - CONFLICT_PENALTY * conflicts
    kinds = {e.kind for e in own if e.id in support_ids}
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


def _abstain_reason(ranked: tuple[Hypothesis, ...]) -> str:
    """Empty when the top hypothesis stands. Compares in whole hundredths, not floats."""
    if not ranked:
        return "no hypothesis has supporting evidence in the window"
    top = round(ranked[0].confidence * 100)
    if top < round(ABSTAIN_BELOW * 100):
        return f"best confidence {ranked[0].confidence:.2f} is below {ABSTAIN_BELOW}"
    if len(ranked) > 1:
        second = round(ranked[1].confidence * 100)
        if second >= round(ABSTAIN_BELOW * 100) and top - second < round(AMBIGUOUS_GAP * 100):
            return "top two hypotheses are too close to separate"
    return ""


def _decide(ranked: tuple[Hypothesis, ...], own_ranked: tuple[Hypothesis, ...], truncated: bool) -> str:
    """Reason to abstain, or empty.

    Another service's evidence may weaken an answer but never create one
    that the alerted service's own evidence would not give. So the answer has to stand on the
    alerted service's own evidence first, and again once conflicts from every service are counted.
    """
    if truncated:
        return "a query hit its row cap, so evidence may be missing"
    reason = _abstain_reason(own_ranked) or _abstain_reason(ranked)
    if not reason and own_ranked[0].id != ranked[0].id:
        return "evidence from other services changes which hypothesis ranks first"
    return reason


def _rank(hypotheses: Iterable[Hypothesis]) -> tuple[Hypothesis, ...]:
    return tuple(sorted(hypotheses, key=lambda h: (-h.confidence, h.id)))


def investigate(alert: Alert, telemetry: FixtureTelemetry) -> Report:
    if not alert.service.strip():
        raise ValueError("alert service must not be blank")
    box = ReadOnlyToolbox(telemetry)
    gathered: dict[str, Evidence] = {}
    truncated = False
    for tool in _TOOLS:
        result = box.call(tool, start=alert.start, end=alert.end)
        truncated = truncated or result.truncated
        gathered.update((e.id, e) for e in result.items)
    telemetry_evidence = tuple(gathered.values())

    scored = [(rule, _score(rule, telemetry_evidence, alert.service)) for rule in RULES]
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
    ranked = _rank(accepted)
    accepted_ids = {h.id for h in accepted}
    own = (_score(rule, telemetry_evidence, alert.service, own_conflicts_only=True) for rule in RULES)
    own_ranked = _rank(h for h in own if h is not None and h.id in accepted_ids)

    reason = _decide(ranked, own_ranked, truncated)

    evidence = tuple(sorted(gathered.values(), key=lambda e: e.id))
    timeline = tuple(sorted((e for e in evidence if e.ts), key=lambda e: (e.ts, e.id)))
    return Report(alert, evidence, timeline, ranked, tuple(rejected), bool(reason), reason,
                  truncated, box.calls)
