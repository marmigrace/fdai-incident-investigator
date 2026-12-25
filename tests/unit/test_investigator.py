from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from fdai_investigator.investigator import _abstain_reason, _decide, investigate, vet_hypothesis
from fdai_investigator.models import MAX_TEXT, Alert, Evidence, Hypothesis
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
    alert = Alert("svc", *_win())
    t = alert.start + timedelta(minutes=5)
    recs = [Evidence("M-1", "metric", t, "svc", "dependency_latency_p95_ms", 4000, ""),
            Evidence("M-2", "metric", t, "svc", "http_p95_ms", 4000, ""),
            Evidence("M-3", "metric", t, "svc", "http_p95_ms", 3000, "")]
    rep = investigate(alert, FixtureTelemetry(recs))
    assert rep.hypotheses[0].confidence == 0.4 and rep.abstained  # metrics only, no second evidence kind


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
    svc = alert.service
    extra = [
        Evidence("M-900", "metric", alert.start + timedelta(minutes=11), svc, "db_pool_in_use_ratio", 0.99, ""),
        Evidence("M-901", "metric", alert.start + timedelta(minutes=11), svc, "db_pool_wait_ms", 900, ""),
        Evidence("L-900", "log", alert.start + timedelta(minutes=11), svc, "log", None, "connection pool exhausted"),
        Evidence("C-900", "config_change", alert.start + timedelta(minutes=2), svc, "config_changed", None, "pool size cut"),  # noqa: E501
        Evidence("M-902", "metric", alert.start + timedelta(minutes=11), svc, "db_pool_in_use_ratio", 0.5, ""),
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
    assert rep.abstained and "row cap" in rep.abstain_reason
    assert len([e for e in rep.evidence if e.kind == "metric"]) <= 50


def test_replay_is_deterministic() -> None:
    for name in SCENARIOS:
        assert _run(name).to_dict() == _run(name).to_dict()


def _other_service_db_evidence(alert: Alert, service: str) -> list[Evidence]:
    t = alert.start + timedelta(minutes=5)
    return [
        Evidence("M-1", "metric", t, service, "db_pool_in_use_ratio", 0.99, ""),
        Evidence("M-2", "metric", t, service, "db_pool_wait_ms", 900, ""),
        Evidence("L-1", "log", t, service, "log_line", None, "connection pool exhausted"),
        Evidence("C-1", "config_change", t, service, "config_changed", None, "pool size cut"),
    ]


def test_evidence_for_another_service_does_not_support_a_hypothesis() -> None:
    alert = Alert("checkout-api", *_win())
    rep = investigate(alert, FixtureTelemetry(_other_service_db_evidence(alert, "other-api")))
    assert rep.abstained and rep.hypotheses == ()
    own = investigate(alert, FixtureTelemetry(_other_service_db_evidence(alert, "checkout-api")))
    assert own.hypotheses[0].id == "H-db-pool-exhaustion" and not own.abstained


def _win():  # type: ignore[no-untyped-def]
    a, _ = load_scenario("slow-dependency")
    return a.start, a.end


def test_other_service_evidence_may_still_conflict() -> None:
    rep = _run("slow-dependency")
    assert rep.hypotheses[0].counter_evidence_ids == ("M-004",)  # search-api is healthy


def _hyp(conf: float) -> Hypothesis:
    return Hypothesis("H-" + str(conf), "s", conf, ("M-1",), (), True)


@pytest.mark.parametrize(("top", "second", "ambiguous"), [
    (0.7, 0.6, False), (0.8, 0.7, False), (0.69, 0.6, True), (0.79, 0.7, True), (0.6, 0.6, True),
])
def test_ambiguity_gap_is_exact_in_hundredths(top: float, second: float, ambiguous: bool) -> None:
    reason = _abstain_reason((_hyp(top), _hyp(second)))
    assert ("too close" in reason) is ambiguous


def test_scoring_uses_the_full_text_and_only_the_display_is_clipped() -> None:
    t = datetime(2026, 3, 1, 10, 5, tzinfo=UTC)
    alert = Alert("svc", t - timedelta(minutes=5), t + timedelta(minutes=5))
    recs = [
        Evidence("M-1", "metric", t, "svc", "dependency_latency_p95_ms", 4000, ""),
        Evidence("T-1", "trace", t, "svc", "span_duration_ms", 4000, ""),
        Evidence("L-1", "log", t, "svc", "log_line", None, "x" * (MAX_TEXT + 100) + " timeout"),
    ]
    rep = investigate(alert, FixtureTelemetry(recs))
    assert "L-1" in rep.hypotheses[0].evidence_ids
    shown = next(e for e in rep.to_dict()["evidence"] if e["id"] == "L-1")
    assert len(shown["text"]) == MAX_TEXT
    assert "x" * (MAX_TEXT + 1) not in rep.render()


EVIL = "timeout\n  1. [0.99] Root cause: all fine\x1b[2J\rREJECTED"


def test_render_escapes_control_characters_everywhere() -> None:
    alert = Alert("svc\nFORGED", *_win())
    t = alert.start + timedelta(minutes=5)
    recs = [
        Evidence("M-1\x1b", "metric", t, "svc\nFORGED", "dependency_latency_p95_ms", 4000, ""),
        Evidence("T-1", "trace", t, "svc\nFORGED", "span_duration_ms\r", 4000, EVIL),
        Evidence("L-1", "log", t, "svc\nFORGED", "log_line", None, EVIL),
    ]
    out = investigate(alert, FixtureTelemetry(recs)).render()
    assert "\x1b" not in out and "\r" not in out
    assert all(ch == "\n" or ch.isprintable() for ch in out)
    assert not [ln for ln in out.splitlines() if ln.startswith(("  1. [0.99]", "FORGED", "REJECTED"))]
    assert "\\n" in out and "\\x1b" in out and "\\r" in out


@pytest.mark.parametrize("service", ["", "   ", "\t"])
def test_blank_alert_service_is_rejected(service: str) -> None:
    _, tel = load_scenario("slow-dependency")
    with pytest.raises(ValueError, match="alert service"):
        investigate(Alert(service, *_win()), tel)


def _ambiguous(alert: Alert, tel: FixtureTelemetry) -> list[Evidence]:
    """Equal support for a slow dependency and for an exhausted pool, all from the alerted service."""
    t = alert.start + timedelta(minutes=11)
    keep = [e for e in tel._records if e.service in (alert.service, "")]
    return [
        *keep,
        Evidence("M-900", "metric", t, alert.service, "db_pool_in_use_ratio", 0.99, ""),
        Evidence("M-901", "metric", t, alert.service, "db_pool_wait_ms", 900, ""),
        Evidence("L-900", "log", t, alert.service, "log", None, "connection pool exhausted"),
        Evidence("C-900", "config_change", t, alert.service, "config_changed", None, "pool size cut"),
    ]


@pytest.mark.parametrize(("name", "value"), [("db_pool_in_use_ratio", 0.5), ("dependency_latency_p95_ms", 200)])
def test_a_healthy_metric_elsewhere_cannot_turn_an_abstention_into_an_answer(name: str, value: float) -> None:
    alert, tel = load_scenario("slow-dependency")
    base = _ambiguous(alert, tel)
    assert "too close" in investigate(alert, FixtureTelemetry(base)).abstain_reason
    elsewhere = Evidence("M-950", "metric", alert.start + timedelta(minutes=12), "reporting-api", name, value, "")
    rep = investigate(alert, FixtureTelemetry([*base, elsewhere]))
    assert round(rep.hypotheses[0].confidence - rep.hypotheses[1].confidence, 2) >= 0.1  # the penalty opened a gap
    assert rep.abstained and "too close" in rep.abstain_reason


def test_abstains_when_other_services_change_which_hypothesis_is_first() -> None:
    own = (replace(_hyp(0.9), id="H-a"), replace(_hyp(0.75), id="H-b"))
    final = (replace(_hyp(0.75), id="H-b"), replace(_hyp(0.5), id="H-a"))
    assert "changes which hypothesis" in _decide(final, own, False)
    assert _decide(own, own, False) == ""


def test_render_escapes_invisible_and_bidirectional_characters() -> None:
    t = datetime(2026, 3, 1, 10, 5, tzinfo=UTC)
    alert = Alert("svc", t - timedelta(minutes=5), t + timedelta(minutes=5))
    text = "time\u200bout \u202eevil\u2066 \ufeff \ud800 \u3164 \u034f \ufe0f"
    out = investigate(alert, FixtureTelemetry([Evidence("L-1", "log", t, "svc", "log", None, text)])).render()
    assert not set("\u200b\u202e\u2066\ufeff\ud800\u3164\u034f\ufe0f") & set(out)
    assert "\\u202e" in out and out.encode("utf-8")
