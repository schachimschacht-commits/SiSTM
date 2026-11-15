"""Layering rules from CLAUDE.md, enforced statically (no imports executed).

- backend/engine: pure; never imports state, bridge, frontend or PySide6.
- backend/state:  reaches the engine only through backend.bridge.
- frontend:       talks to the backend only through backend.state.
- Engine keeps "one function per file, filename == function name".
"""
import ast
from pathlib import Path
from typing import List

import pytest

ROOT = Path(__file__).resolve().parent.parent


def _python_files(package: str) -> List[Path]:
    return sorted((ROOT / package).glob("*.py"))


def _imported_modules(path: Path) -> List[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    modules = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                modules.append(alias.name)
        elif isinstance(node, ast.ImportFrom) and node.module:
            modules.append(node.module)
    return modules


def _violations(package: str, forbidden: List[str]) -> List[str]:
    found = []
    for path in _python_files(package):
        for module in _imported_modules(path):
            for prefix in forbidden:
                if module == prefix or module.startswith(prefix + "."):
                    found.append(f"{path.relative_to(ROOT)} imports {module}")
    return found


def test_engine_is_pure() -> None:
    assert _violations("backend/engine", ["backend.state", "backend.bridge", "frontend", "PySide6"]) == []


def test_state_reaches_engine_only_through_bridge() -> None:
    assert _violations("backend/state", ["backend.engine", "frontend", "PySide6"]) == []


def test_bridge_has_no_gui_dependency() -> None:
    assert _violations("backend/bridge", ["frontend", "PySide6"]) == []


def test_frontend_uses_only_the_state_layer() -> None:
    assert _violations("frontend", ["backend.engine", "backend.bridge"]) == []


def test_no_flat_imports_left() -> None:
    # Every first-party import must be package-qualified after the v1.2 move.
    first_party = {p.stem for pkg in ("backend/engine", "backend/state", "backend/bridge", "frontend")
                   for p in _python_files(pkg)} - {"__init__"}
    offenders = []
    for pkg in ("backend/engine", "backend/state", "backend/bridge", "frontend", "scripts"):
        for path in _python_files(pkg):
            for module in _imported_modules(path):
                if module in first_party:
                    offenders.append(f"{path.relative_to(ROOT)}: {module}")
    assert offenders == []


# Model classes are the documented exception; config holds constants.
NON_FUNCTION_MODULES = {"__init__", "config", "Bracket", "Pairing", "Player", "TournamentState",
                        "UnpairableRoundError"}


@pytest.mark.parametrize("path", [p for p in _python_files("backend/engine")
                                  if p.stem not in NON_FUNCTION_MODULES],
                         ids=lambda p: p.stem)
def test_engine_one_function_per_file(path: Path) -> None:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    public_functions = [n.name for n in tree.body
                        if isinstance(n, ast.FunctionDef) and not n.name.startswith("_")]
    assert public_functions == [path.stem]


@pytest.mark.parametrize("name", ["Bracket", "Pairing", "Player", "TournamentState", "UnpairableRoundError"])
def test_engine_model_files_define_their_class(name: str) -> None:
    tree = ast.parse((ROOT / "backend/engine" / f"{name}.py").read_text(encoding="utf-8"))
    assert name in [n.name for n in tree.body if isinstance(n, ast.ClassDef)]
