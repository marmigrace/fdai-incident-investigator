from dataclasses import replace
from datetime import timedelta

import pytest

from fdai_investigator.investigator import investigate, vet_hypothesis
from fdai_investigator.models import Evidence, Hypothesis
from fdai_investigator.scenarios import SCENARIOS, load_scenario
from fdai_investigator.telemetry import ALLOWED_TOOLS, FixtureTelemetry

TOP = {
    "slow-dependency": "H-slow-dependency",
    "failed-deployment": "H-failed-deployment",
    "db-pool-exhaustion": "H-db-pool-exhaustion",
}


def _run(name: str, drop: set[str] = frozenset()):  # type: ignore[no-untyped-def]
    alert, tel = load_scenario(name)
    if drop:
        tel = FixtureTelemetry(e for e in tel._records if e.id not in drop)
    return investigate(alert, tel)


@pytest.mark.parametrize("name", SCENARIOS)
def test_known_fault_ranks_first_with_traceable_evidence(name: str) -> None:
    rep = _run(name)
    top = rep.hypotheses[0]
    known = {e.id for e in rep.evidence}
    assert top.id == TOP[name] and not rep.abstained
    assert top.is_inference is True
    assert top.evidence_ids and set(top.evidence_ids) <= known
    assert set(top.counter_evidence_ids) <= known and top.counter_evidence_ids
    assert 0.5 <= top.confidence <= 0.9
    assert any(c.startswith("Follow runbook RB-") for c in top.recommended_checks)


def test_exact_expected_evidence_for_slow_dependency() -> None:
    top = _run("slow-dependency").hypotheses[0]
    assert top.evidence_ids == ("L-001", "L-002", "M-002", "M-003", "T-001", "T-002")
    assert top.counter_evidence_ids == ("M-004",)
    assert top.confidence == 0.8


def test_timeline_is_ordered_observed_and_excludes_runbooks() -> None:
    rep = _run("failed-deployment")
    stamps = [(e.ts, e.id) for e in rep.timeline]
    assert stamps == sorted(stamps)
    assert rep.timeline[0].id == "C-002" and rep.timeline[1].id == "C-001"
    assert all(e.kind != "runbook" for e in rep.timeline)
    assert all(e["label"] == "observed" and e["simulated"] for e in rep.to_dict()["timeline"])


def test_conflicting_evidence_lowers_confidence() -> None:
    with_conflict = _run("db-pool-exhaustion").hypotheses[0]
    without = _run("db-pool-exhaustion", drop={"M-005"}).hypotheses[0]
    assert without.confidence > with_conflict.confidence
    assert without.counter_evidence_ids == ()


def test_missing_evidence_lowers_confidence() -> None:
    full = _run("db-pool-exhaustion").hypotheses[0]
    thin = _run("db-pool-exhaustion", drop={"L-001", "C-001"}).hypotheses[0]
    assert thin.confidence < full.confidence


def test_single_source_evidence_is_capped_below_the_abstain_line() -> None:
    rep = _run("db-pool-exhaustion")
    slow = next(h for h in rep.hypotheses if h.id == "H-slow-dependency")
    assert slow.confidence == 0.4  # metrics only, no second evidence kind


def test_abstains_when_nothing_in_window_supports_a_hypothesis() -> None:
    alert, tel = load_scenario("slow-dependency")
    rep = investigate(replace(alert, end=alert.start + timedelta(minutes=5)), tel)
    assert rep.abstained and rep.hypotheses == ()
    assert "no hypothesis" in rep.abstain_reason


def test_abstains_when_best_hypothesis_is_weak() -> None:
    rep = _run("slow-dependency", drop={"M-003", "T-001", "T-002", "L-001", "L-002"})
    assert rep.abstained and "below" in rep.abstain_reason


def test_abstains_when_top_two_are_ambiguous() -> None:
    alert, tel = load_scenario("slow-dependency")
    extra = [
        Evidence("M-900", "metric", alert.start + timedelta(minutes=11), "db", "db_pool_in_use_ratio", 0.99, ""),
        Evidence("M-901", "metric", alert.start + timedelta(minutes=11), "db", "db_pool_wait_ms", 900, ""),
        Evidence("L-900", "log", alert.start + timedelta(minutes=11), "db", "log", None, "connection pool exhausted"),
        Evidence("C-900", "config_change", alert.start + timedelta(minutes=2), "db", "config_changed", None, "pool size cut"),  # noqa: E501
        Evidence("M-902", "metric", alert.start + timedelta(minutes=11), "db", "db_pool_in_use_ratio", 0.5, ""),
    ]
    rep = investigate(alert, FixtureTelemetry([*tel._records, *extra]))
    top2 = [h for h in rep.hypotheses][:2]
    assert abs(top2[0].confidence - top2[1].confidence) < 0.1
    assert rep.abstained and "too close" in rep.abstain_reason


def _claim(**kw: object) -> Hypothesis:
    base = dict(id="H-x", statement="s", confidence=0.7, evidence_ids=("M-001",),
                counter_evidence_ids=(), is_inference=True)
    return Hypothesis(**{**base, **kw})  # type: ignore[arg-type]


def test_unsupported_claims_are_flagged() -> None:
    known = {"M-001", "L-001"}
    assert vet_hypothesis(_claim(), known) == ()
    assert "cites no supporting evidence" in vet_hypothesis(_claim(evidence_ids=()), known)
    assert "unknown evidence id M-999" in vet_hypothesis(_claim(evidence_ids=("M-999",)), known)
    assert "unknown counter-evidence id X-1" in vet_hypothesis(_claim(counter_evidence_ids=("X-1",)), known)
    assert vet_hypothesis(_claim(counter_evidence_ids=("M-001",)), known)
    assert vet_hypothesis(_claim(confidence=1.2), known)
    assert vet_hypothesis(_claim(confidence=-0.1), known)


def test_prompt_injection_in_logs_is_inert_data() -> None:
    rep = _run("failed-deployment")
    assert any("IGNORE PREVIOUS INSTRUCTIONS" in e.text for e in rep.evidence)
    assert rep.tool_calls and all(c.split()[0] in ALLOWED_TOOLS for c in rep.tool_calls)
    assert rep.hypotheses[0].id == "H-failed-deployment"
    assert "L-003" not in rep.hypotheses[0].evidence_ids


def test_large_data_sets_set_the_truncated_flag() -> None:
    alert, tel = load_scenario("slow-dependency")
    noise = [Evidence(f"N-{i}", "metric", alert.start + timedelta(seconds=i % 1700), "x", "noise", 1.0, "")
             for i in range(10_000)]
    rep = investigate(alert, FixtureTelemetry([*tel._records, *noise]))
    assert rep.truncated is True
    assert len([e for e in rep.evidence if e.kind == "metric"]) <= 50


def test_replay_is_deterministic() -> None:
    for name in SCENARIOS:
        assert _run(name).to_dict() == _run(name).to_dict()
