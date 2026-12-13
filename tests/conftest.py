"""pytest fixtures shared across the backend suite."""
import hashlib
import random
from pathlib import Path
from typing import Dict, Iterator, List

import pytest

from backend.engine import config

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TOURNAMENTS_DIR = PROJECT_ROOT / "tournaments"
# Tracked regression tournaments (dummy names only).
FIXTURES_DIR = PROJECT_ROOT / "tests" / "fixtures"


def saved_tournament_files() -> List[Path]:
    """All saved tournaments to replay: tests/fixtures/ plus, if present,
    the local (untracked, real-event) files in tournaments/."""
    files = sorted(FIXTURES_DIR.glob("*.json"))
    if TOURNAMENTS_DIR.is_dir():
        files += sorted(TOURNAMENTS_DIR.glob("*.json"))
    return files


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


def _fingerprint(directory: Path) -> Dict[str, str] | None:
    """sha256 per file in `directory`; None if it doesn't exist (fresh clone)."""
    if not directory.is_dir():
        return None
    result = {}
    for path in sorted(directory.iterdir()):
        if path.is_file():
            result[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    return result


@pytest.fixture(scope="session", autouse=True)
def tournaments_folder_is_read_only() -> Iterator[None]:
    """Fail the run if any test creates, changes or deletes files in
    tournaments/ or tests/fixtures/.

    tournaments/ holds real, untracked event data (no git copy to restore
    from); fixtures are regression cases. Tests must write to tmp_path
    only. Guards against e.g. a GUI autosave on window close.
    """
    before = (_fingerprint(TOURNAMENTS_DIR), _fingerprint(FIXTURES_DIR))
    yield
    after = (_fingerprint(TOURNAMENTS_DIR), _fingerprint(FIXTURES_DIR))
    assert after == before, (
        "A test modified tournaments/ or tests/fixtures/ - fix the test. "
        "tournaments/ is not in git: check your files there."
    )
