"""pytest fixtures shared across the backend suite."""
import random
from pathlib import Path
from typing import Iterator, List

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
