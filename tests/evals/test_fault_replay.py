"""Recorded-fault replay. Simulated fixtures only: this checks the logic, not real incidents."""

import pytest

from fdai_investigator.investigator import investigate
from fdai_investigator.scenarios import SCENARIOS, load_scenario

EXPECTED_TOP = {
    "slow-dependency": ("H-slow-dependency", 0.8, "2026-03-01T10:01:00Z"),
    "failed-deployment": ("H-failed-deployment", 0.69, "2026-03-01T10:04:00Z"),
    "db-pool-exhaustion": ("H-db-pool-exhaustion", 0.8, "2026-03-01T10:03:00Z"),
}


@pytest.mark.parametrize("name", SCENARIOS)
def test_replay_top_hypothesis_confidence_and_first_event(name: str) -> None:
    top_id, conf, first_ts = EXPECTED_TOP[name]
    rep = investigate(*load_scenario(name)).to_dict()
    assert rep["hypotheses"][0]["id"] == top_id
    assert rep["hypotheses"][0]["confidence"] == conf
    assert rep["timeline"][0]["ts"] == first_ts
    assert rep["abstained"] is False and rep["rejected"] == []
