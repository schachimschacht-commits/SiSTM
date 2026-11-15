"""pytest fixtures shared across the backend suite."""
import hashlib
import random
from pathlib import Path
from typing import Dict, Iterator, List

import pytest

from backend.engine import config

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TOURNAMENTS_DIR = PROJECT_ROOT / "tournaments"


def saved_tournament_files() -> List[Path]:
    """All saved tournaments shipped in tournaments/ (used for parametrization)."""
    return sorted(TOURNAMENTS_DIR.glob("*.json"))


@pytest.fixture(autouse=True)
def deterministic_engine() -> Iterator[None]:
    """Seed `random` and restore engine config after each test.

    pair_round() picks a random initial color in round 1 and stores it in
    the module-global `config.initial_color`; without this, tests would
    leak state into each other and be order-dependent.
    """
    saved_initial_color = config.initial_color
    random.seed(1234)
    yield
    config.initial_color = saved_initial_color


def _fingerprint(directory: Path) -> Dict[str, str]:
    result = {}
    for path in sorted(directory.iterdir()):
        if path.is_file():
            result[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    return result


@pytest.fixture(scope="session", autouse=True)
def tournaments_folder_is_read_only() -> Iterator[None]:
    """Fail the run if any test creates, changes or deletes files in tournaments/.

    Those files are real tournament data (and fixtures). Tests must write to
    tmp_path only. Guards against e.g. a GUI autosave on window close.
    """
    before = _fingerprint(TOURNAMENTS_DIR)
    yield
    after = _fingerprint(TOURNAMENTS_DIR)
    assert after == before, (
        "A test modified tournaments/ - restore it with "
        "`git checkout -- tournaments/` and fix the test"
    )
