"""Hypotheses emitted by the investigator satisfy contracts/hypothesis.schema.json (read-only)."""

import json
from pathlib import Path

import pytest

from fdai_investigator.investigator import investigate
from fdai_investigator.scenarios import SCENARIOS, load_scenario

SCHEMA = json.loads((Path(__file__).parents[2] / "contracts" / "hypothesis.schema.json").read_text())
TYPES = {"string": str, "number": (int, float), "array": list, "boolean": bool}


@pytest.mark.parametrize("name", SCENARIOS)
def test_every_emitted_hypothesis_matches_the_schema(name: str) -> None:
    assert SCHEMA["type"] == "object"
    alert, tel = load_scenario(name)
    hyps = investigate(alert, tel).to_dict()["hypotheses"]
    assert hyps
    for h in hyps:
        assert set(SCHEMA["required"]) <= set(h)
        for key, spec in SCHEMA["properties"].items():
            assert isinstance(h[key], TYPES[spec["type"]]), key
            if spec["type"] == "number":
                assert spec["minimum"] <= h[key] <= spec["maximum"]
            if spec["type"] == "array":
                assert all(isinstance(i, str) for i in h[key])
