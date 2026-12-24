"""The read-only boundary: no write or remediation capability exists or can be reached."""

import ast
import dataclasses
import inspect
import re
from pathlib import Path

import pytest

import fdai_investigator
from fdai_investigator import investigator, models, rules, scenarios, telemetry
from fdai_investigator.scenarios import load_scenario
from fdai_investigator.telemetry import ALLOWED_TOOLS, FixtureTelemetry, ReadOnlyToolbox, ToolNotAllowed

SRC = Path(fdai_investigator.__file__).parent
WRITE_VERBS = {
    "create", "delete", "update", "patch", "restart", "scale", "rollback", "apply", "remediate",
    "write", "set", "exec", "kill", "drain", "post", "put", "push", "send", "run", "start", "stop",
    "cordon", "annotate", "remove", "reset", "revert",
}


class _Words:
    @staticmethod
    def search(name: str) -> bool:
        return bool(set(name.lower().split("_")) & WRITE_VERBS)


WRITE_WORDS = _Words()
FORBIDDEN_IMPORTS = {"subprocess", "socket", "http", "urllib", "requests", "httpx", "os", "shutil", "ftplib", "smtplib"}


def _public_methods(cls: type) -> set[str]:
    return {n for n, _ in inspect.getmembers(cls, inspect.isfunction) if not n.startswith("_")}


def test_adapter_public_surface_equals_the_allowlist() -> None:
    assert _public_methods(FixtureTelemetry) == set(ALLOWED_TOOLS)


def test_no_allowlisted_tool_or_toolbox_method_has_a_write_verb() -> None:
    names = set(ALLOWED_TOOLS) | _public_methods(ReadOnlyToolbox)
    assert not [n for n in names if WRITE_WORDS.search(n)]
    assert all(n.startswith(("query_", "search_")) for n in ALLOWED_TOOLS)


def test_no_public_function_or_class_in_the_package_looks_like_remediation() -> None:
    offenders = []
    for mod in (investigator, models, rules, scenarios, telemetry):
        for name, obj in vars(mod).items():
            defined_here = getattr(obj, "__module__", None) == mod.__name__
            if defined_here and not name.startswith("_") and WRITE_WORDS.search(name):
                offenders.append(f"{mod.__name__}.{name}")
    assert offenders == []


@pytest.mark.parametrize("tool", ["restart_pod", "rollback_deployment", "scale_deployment", "kubectl_apply",
                                  "write_config"])
def test_remediation_tools_cannot_be_called(tool: str) -> None:
    _, tel = load_scenario("failed-deployment")
    box = ReadOnlyToolbox(tel)
    with pytest.raises(ToolNotAllowed):
        box.call(tool)
    assert not hasattr(tel, tool) and not hasattr(box, tool)
    assert box.calls == ()


def test_source_imports_no_network_process_or_filesystem_write_modules() -> None:
    found = set()
    for path in SRC.glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.Import):
                found |= {a.name.split(".")[0] for a in node.names}
            elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                found.add(node.module.split(".")[0])
    assert found & FORBIDDEN_IMPORTS == set()


def test_source_never_opens_files_for_writing() -> None:
    for path in SRC.glob("*.py"):
        text = path.read_text()
        assert not re.search(r"\.write_text\(|\.write_bytes\(|open\([^)]*[\"'][wax+]", text), path.name


def test_recorded_data_is_immutable() -> None:
    _, tel = load_scenario("slow-dependency")
    item = tel.query_metrics(*_window(tel)).items[0]
    with pytest.raises(dataclasses.FrozenInstanceError):
        item.value = 0.0  # type: ignore[misc]


def _window(tel: FixtureTelemetry):  # type: ignore[no-untyped-def]
    alert, _ = load_scenario("slow-dependency")
    return alert.start, alert.end
