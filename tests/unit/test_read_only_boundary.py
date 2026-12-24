"""The read-only boundary: no write or remediation capability exists or can be reached."""

import ast
import dataclasses
import inspect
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


FORBIDDEN_IMPORTS = {
    "subprocess", "socket", "ssl", "http", "urllib", "requests", "httpx", "aiohttp", "os", "shutil",
    "ftplib", "smtplib", "telnetlib", "ctypes", "multiprocessing", "builtins",
}
FORBIDDEN_CALLS = {"__import__", "eval", "exec", "compile", "import_module"}
FORBIDDEN_METHODS = {"write_text", "write_bytes", "unlink", "rmdir", "rename", "touch", "mkdir",
                     "write", "writelines", "system", "popen", "remove"}


def _has_write_verb(name: str) -> bool:
    return bool(set(name.lower().split("_")) & WRITE_VERBS)


def _violations(source: str) -> list[str]:
    """Imports and calls that could reach the network, a process, or a file write."""
    found: list[str] = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            found += [f"import {a.name}" for a in node.names if a.name.split(".")[0] in FORBIDDEN_IMPORTS]
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0 and (node.module or "").split(".")[0] in FORBIDDEN_IMPORTS:
                found.append(f"from {node.module} import")
        elif isinstance(node, ast.Call):
            fn = node.func
            name = fn.id if isinstance(fn, ast.Name) else fn.attr if isinstance(fn, ast.Attribute) else ""
            if name in FORBIDDEN_CALLS:
                found.append(f"call {name}")
            elif isinstance(fn, ast.Attribute) and name in FORBIDDEN_METHODS:
                found.append(f"call .{name}")
            elif name == "open":
                mode_at = 0 if isinstance(fn, ast.Attribute) else 1  # Path.open(mode) vs open(file, mode)
                mode = node.args[mode_at] if len(node.args) > mode_at else next(
                    (k.value for k in node.keywords if k.arg == "mode"), None)
                if mode is not None and not (
                    isinstance(mode, ast.Constant) and isinstance(mode.value, str)
                    and not set(mode.value) & set("wax+")
                ):
                    found.append("call open with a write or unknown mode")
    return found


def _public_methods(cls: type) -> set[str]:
    return {n for n, _ in inspect.getmembers(cls, inspect.isfunction) if not n.startswith("_")}


def test_adapter_public_surface_equals_the_allowlist() -> None:
    assert _public_methods(FixtureTelemetry) == set(ALLOWED_TOOLS)


def test_no_allowlisted_tool_or_toolbox_method_has_a_write_verb() -> None:
    names = set(ALLOWED_TOOLS) | _public_methods(ReadOnlyToolbox)
    assert not [n for n in names if _has_write_verb(n)]
    assert all(n.startswith(("query_", "search_")) for n in ALLOWED_TOOLS)


def test_no_public_function_or_class_in_the_package_looks_like_remediation() -> None:
    offenders = []
    for mod in (investigator, models, rules, scenarios, telemetry):
        for name, obj in vars(mod).items():
            defined_here = getattr(obj, "__module__", None) == mod.__name__
            if defined_here and not name.startswith("_") and _has_write_verb(name):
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


@pytest.mark.parametrize("path", sorted(SRC.glob("*.py")), ids=lambda p: p.name)
def test_source_has_no_network_process_write_or_dynamic_code(path: Path) -> None:
    assert _violations(path.read_text()) == []


@pytest.mark.parametrize("snippet", [
    "import subprocess", "import os.path", "from urllib.request import urlopen", "from os import system",
    "open('f', 'w')", "open('f', mode='a')", "open('f', 'r+')", "open('f', m)", "p.open('x')",
    "p.write_text('x')", "p.unlink()", "__import__('os')", "eval('1')", "exec('x=1')",
    "importlib.import_module('os')", "compile('1', 'f', 'eval')", "f.write('x')",
])
def test_the_boundary_check_catches_what_it_claims_to_catch(snippet: str) -> None:
    assert _violations(snippet) != []


@pytest.mark.parametrize("snippet", ["open('f')", "open('f', 'rb')", "from importlib import resources",
                                     "import json", "x.read_text('utf-8')"])
def test_the_boundary_check_allows_read_only_code(snippet: str) -> None:
    assert _violations(snippet) == []


def test_recorded_data_is_immutable() -> None:
    _, tel = load_scenario("slow-dependency")
    item = tel.query_metrics(*_window(tel)).items[0]
    with pytest.raises(dataclasses.FrozenInstanceError):
        item.value = 0.0  # type: ignore[misc]


def _window(tel: FixtureTelemetry):  # type: ignore[no-untyped-def]
    alert, _ = load_scenario("slow-dependency")
    return alert.start, alert.end
