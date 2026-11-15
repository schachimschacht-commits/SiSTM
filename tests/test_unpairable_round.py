"""Unpairable rounds: FIDE C.04.3 Art. 1.9.3 ("the Chief Arbiter shall decide").

The engine must never complete an impossible round by itself (e.g. with
extra or repeated byes, which break C2 / Art. 2.1.2 and Art. 1.9.1). It
raises UnpairableRoundError, which the bridge passes through and
SwissTournament rolls back.
"""
import copy
from typing import List

import pytest

from backend.bridge.integration_bridge import generate_pairings_for_gui
from backend.engine import pair_round as pair_round_module
from backend.engine.Player import Player as EnginePlayer
from backend.engine.UnpairableRoundError import UnpairableRoundError
from backend.engine.can_complete_round import can_complete_round
from backend.engine.pair_round import pair_round
from tests.helpers import make_player, make_state, new_tournament, play_round_white_wins, player_snapshot


# --- can_complete_round ---------------------------------------------------------

def test_even_field_without_history_is_completable() -> None:
    players = [make_player(f"P{i}", tpn=i + 1) for i in range(4)]
    assert can_complete_round(players)


def test_even_field_blocked_by_rematches() -> None:
    # A has played everyone, so A can't be paired.
    a = make_player("A", opponents=["B", "C", "D"])
    b = make_player("B", opponents=["A"])
    c = make_player("C", opponents=["A"])
    d = make_player("D", opponents=["A"])
    assert not can_complete_round([a, b, c, d])


def test_odd_field_needs_an_eligible_bye_recipient() -> None:
    # C2 (Art. 2.1.2): nobody may get a second bye. Removing the only
    # possible bye recipients leaves a field that cannot be paired.
    a = make_player("A", opponents=["C"])
    b = make_player("B", opponents=["C"], had_pairing_bye=True)
    c = make_player("C", opponents=["A", "B"], had_pairing_bye=True)
    # Only A may take the bye, leaving B-C: a rematch. Not completable.
    assert not can_complete_round([a, b, c])
    # If C were still eligible, C takes the bye and A-B is legal.
    c_eligible = make_player("C", opponents=["A", "B"])
    assert can_complete_round([a, b, c_eligible])


def test_forfeit_winner_is_not_a_bye_recipient() -> None:
    # C2 also excludes players who already scored a win without playing.
    a = make_player("A", opponents=["B"], had_forfeit_win=True)
    b = make_player("B", opponents=["A"], had_pairing_bye=True)
    c = make_player("C", had_pairing_bye=True)
    assert not can_complete_round([a, b, c])


def test_can_complete_round_does_not_mutate() -> None:
    players = [make_player("A"), make_player("B", tpn=2), make_player("C", tpn=3)]
    before = copy.deepcopy(players)
    can_complete_round(players)
    assert [vars(p) for p in players] == [vars(p) for p in before]


# --- pair_round contract ----------------------------------------------------------

def _field_where_only_a_rematch_is_left() -> List[EnginePlayer]:
    return [
        make_player("A", score=1, tpn=1, opponents=["B"], colors=["W"]),
        make_player("B", score=0, tpn=2, opponents=["A"], colors=["B"]),
    ]


def test_genuinely_unpairable_round_raises_before_pairing() -> None:
    players = _field_where_only_a_rematch_is_left()
    with pytest.raises(UnpairableRoundError) as excinfo:
        pair_round(make_state(players, round_number=2))
    error = excinfo.value
    assert isinstance(error, ValueError)          # existing callers catch ValueError
    assert error.legal_pairing_exists is False
    assert sorted(error.unpaired) == ["A", "B"]
    assert "Chief Arbiter" in str(error)


def test_engine_failure_is_reported_not_papered_over_with_byes(monkeypatch) -> None:
    # Simulate a bracket-pairing defect: pair_bracket pairs nobody and
    # floats everyone down. The old fallback turned these leftovers into
    # byes; now the round must be refused.
    def pair_nobody(bracket):
        return [], list(bracket.players), None
    monkeypatch.setattr(pair_round_module, "pair_bracket", pair_nobody)

    players = [make_player(f"P{i}", tpn=i + 1) for i in range(4)]
    with pytest.raises(UnpairableRoundError) as excinfo:
        pair_round(make_state(players, round_number=2))
    error = excinfo.value
    assert error.legal_pairing_exists is True
    assert sorted(error.unpaired) == ["P0", "P1", "P2", "P3"]
    assert "software limitation" in str(error)
    assert not any(p.had_pairing_bye for p in players)


def test_engine_failure_in_odd_field_keeps_the_one_regular_bye_out_of_it(monkeypatch) -> None:
    def pair_nobody(bracket):
        return [], list(bracket.players), None
    monkeypatch.setattr(pair_round_module, "pair_bracket", pair_nobody)

    players = [make_player(f"P{i}", tpn=i + 1) for i in range(5)]
    with pytest.raises(UnpairableRoundError) as excinfo:
        pair_round(make_state(players, round_number=2))
    # The regular bye (P4: lowest score, highest TPN) is not "unpaired".
    assert sorted(excinfo.value.unpaired) == ["P0", "P1", "P2", "P3"]


# --- bridge and SwissTournament -------------------------------------------------------

def _tournament_that_cannot_pair_round_2():
    """Two players who already met in round 1."""
    tournament = new_tournament(2, 3)
    play_round_white_wins(tournament)
    return tournament


def test_bridge_passes_the_error_through_unchanged() -> None:
    tournament = _tournament_that_cannot_pair_round_2()
    tournament.current_round += 1
    with pytest.raises(UnpairableRoundError) as excinfo:
        generate_pairings_for_gui(tournament)
    assert "Pairing engine failed" not in str(excinfo.value)


def test_swiss_tournament_rolls_back_a_failed_round() -> None:
    tournament = _tournament_that_cannot_pair_round_2()
    before_players = player_snapshot(tournament)
    before_rounds = len(tournament.rounds)

    with pytest.raises(UnpairableRoundError):
        tournament.start_next_round()

    assert tournament.current_round == 1
    assert len(tournament.rounds) == before_rounds
    assert player_snapshot(tournament) == before_players
