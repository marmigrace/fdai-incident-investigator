import json

import pytest

from fdai_investigator.cli import main
from fdai_investigator.scenarios import SCENARIOS


def test_list(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["list"]) == 0
    assert capsys.readouterr().out.split() == list(SCENARIOS)


@pytest.mark.parametrize("name", SCENARIOS)
def test_json_replay_is_byte_identical_across_runs(name: str, capsys: pytest.CaptureFixture[str]) -> None:
    outs = []
    for _ in range(2):
        assert main(["investigate", name, "--format", "json"]) == 0
        outs.append(capsys.readouterr().out)
    assert outs[0] == outs[1]
    assert json.loads(outs[0])["simulated"] is True


def test_text_report_labels_simulated_and_lists_checks(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["investigate", "slow-dependency"]) == 0
    out = capsys.readouterr().out
    assert "SIMULATED" in out and "supporting:" in out and "conflicting: M-004" in out and "check:" in out


def test_narrow_window_abstains(capsys: pytest.CaptureFixture[str]) -> None:
    code = main(["investigate", "slow-dependency", "--start", "2026-03-01T10:00:00Z", "--end", "2026-03-01T10:05:00Z"])
    assert code == 0 and "ABSTAINED" in capsys.readouterr().out


@pytest.mark.parametrize("args", [["--start", "2026-03-01T10:00:00Z", "--end", "2026-03-01T12:00:00Z"],
                                  ["--start", "garbage"], ["--start", "2026-03-01T10:00:00"],
                                  ["--start", "0001-01-01T00:00:00+23:00"],
                                  ["--end", "9999-12-31T23:59:59-23:00"]])
def test_bad_window_exits_2(args: list[str], capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["investigate", "slow-dependency", *args]) == 2
    captured = capsys.readouterr()
    assert captured.out == "" and captured.err.startswith("error:")
    assert "Traceback" not in captured.err


def test_unknown_scenario_rejected() -> None:
    with pytest.raises(SystemExit):
        main(["investigate", "nope"])
