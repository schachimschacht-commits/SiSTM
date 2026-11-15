"""generate_legal_transpositions must equal "all transpositions, then filter".

This is the contract that makes it a pure acceleration: find_valid_candidate
sees the same valid candidates in the same order, so pairings don't change.
"""
import random
import time
from typing import List

import pytest

from backend.engine.Player import Player as EnginePlayer
from backend.engine.generate_legal_transpositions import generate_legal_transpositions
from backend.engine.generate_transpositions import generate_transpositions
from backend.engine.validate_candidate_with_colors import validate_candidate_with_colors
from tests.helpers import make_player


def _reference(S1: List[EnginePlayer], S2: List[EnginePlayer]) -> List[List[str]]:
    result = []
    for perm in generate_transpositions(S2):
        if validate_candidate_with_colors(list(zip(S1, perm))):
            result.append([p.name for p in perm])
    return result


def _fast(S1: List[EnginePlayer], S2: List[EnginePlayer]) -> List[List[str]]:
    return [[p.name for p in perm] for perm in generate_legal_transpositions(S1, S2)]


def _random_bracket(rng: random.Random, half: int):
    names = [f"X{i}" for i in range(2 * half)]
    players = []
    for i, name in enumerate(names):
        played = [o for o in names if o != name and rng.random() < 0.3]
        colors = [rng.choice("WB") for _ in range(rng.randint(0, 4))]
        if rng.random() < 0.2:
            colors.insert(rng.randint(0, len(colors)), "bye")
        players.append(make_player(name, tpn=i + 1, opponents=played, colors=colors))
    # Make "played" symmetric, like real histories.
    by_name = {p.name: p for p in players}
    for p in players:
        for o in list(p.opponents):
            by_name[o].opponents.add(p.name)
    return players[:half], players[half:]


@pytest.mark.parametrize("half", [0, 1, 2, 3, 4, 5, 6])
def test_matches_filtered_permutations_on_random_brackets(half: int) -> None:
    rng = random.Random(half)
    trials = 300 if half <= 5 else 60
    for _ in range(trials):
        S1, S2 = _random_bracket(rng, half)
        assert _fast(S1, S2) == _reference(S1, S2)


def test_no_legal_transposition_yields_nothing() -> None:
    a = make_player("A", opponents=["C", "D"])
    b = make_player("B")
    c = make_player("C", opponents=["A"])
    d = make_player("D", opponents=["A"])
    assert _fast([a, b], [c, d]) == []


def test_unequal_halves_are_rejected() -> None:
    with pytest.raises(ValueError):
        list(generate_legal_transpositions([make_player("A")], []))


def test_dead_first_choice_does_not_cost_factorial_time() -> None:
    # S1[0] has played S2[0..17]; only S2[18] is legal for it. Plain
    # permutations would walk 18! dead orderings before reaching it.
    half = 19
    s2 = [make_player(f"B{i}", tpn=half + i + 1) for i in range(half)]
    top = make_player("A0", tpn=1, opponents=[p.name for p in s2[:-1]])
    s1 = [top] + [make_player(f"A{i}", tpn=i + 1) for i in range(1, half)]
    start = time.perf_counter()
    first = next(generate_legal_transpositions(s1, s2))
    assert first[0].name == "B18"
    assert time.perf_counter() - start < 1.0
