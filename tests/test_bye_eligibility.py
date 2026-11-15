"""Pairing-allocated bye eligibility, including late entries.

Invariant (CLAUDE.md "Domain rules"): once `had_pairing_bye` is True a
player must never receive another pairing-allocated bye. Late entrants
are marked `had_pairing_bye` for the rounds they missed.
"""
import copy
from typing import List

import pytest

from backend.bridge.integration_bridge import convert_to_pairing_format
from backend.engine.Player import Player as EnginePlayer
from backend.engine.UnpairableRoundError import UnpairableRoundError
from backend.engine.assign_bye import assign_bye
from backend.engine.pair_round import pair_round
from backend.state.SwissTournament import SwissTournament
from tests.helpers import (assert_valid_round, make_player, make_state,
                           new_tournament, play_round_white_wins)


# --- assign_bye ---------------------------------------------------------------

def test_bye_goes_to_lowest_score() -> None:
    players = [make_player("A", score=1, tpn=3), make_player("B", score=0, tpn=1),
               make_player("C", score=2, tpn=2)]
    assert assign_bye(players).name == "B"


def test_bye_tiebreak_is_highest_tpn_within_lowest_score() -> None:
    players = [make_player("A", score=0, tpn=1), make_player("B", score=0, tpn=4),
               make_player("C", score=0, tpn=2)]
    assert assign_bye(players).name == "B"


@pytest.mark.parametrize("flag", ["had_pairing_bye", "had_forfeit_win"])
def test_ineligible_players_are_skipped(flag: str) -> None:
    lowest = make_player("lowest", score=0, tpn=9, **{flag: True})
    other = make_player("other", score=1, tpn=1)
    assert assign_bye([lowest, other]).name == "other"


def test_no_eligible_player_raises() -> None:
    players = [make_player("A", had_pairing_bye=True), make_player("B", had_forfeit_win=True)]
    with pytest.raises(RuntimeError):
        assign_bye(players)


def test_assign_bye_does_not_mutate() -> None:
    players = [make_player("A"), make_player("B", tpn=2)]
    assign_bye(players)
    assert not any(p.had_pairing_bye for p in players)


# --- pair_round: bye only to eligible players ---------------------------------

def test_pair_round_skips_previous_bye_recipient() -> None:
    # 'low' is lowest score + highest TPN, but already had a bye.
    players = [
        make_player("top", score=1, tpn=1, opponents=["mid"], colors=["W"]),
        make_player("mid", score=0, tpn=2, opponents=["top"], colors=["B"]),
        make_player("low", score=0, tpn=3, opponents=["bye"], colors=["bye"], had_pairing_bye=True),
    ]
    before = copy.deepcopy(players)
    pairings = pair_round(make_state(players, round_number=2))
    assert_valid_round(before, pairings)
    byes = [p.white.name for p in pairings if p.black is None]
    assert byes == ["mid"]


@pytest.mark.slow
def test_no_double_byes_over_a_full_odd_tournament() -> None:
    # 9 players, 5 rounds, deterministic results: 5 byes for 9 players.
    tournament = new_tournament(9, 5)
    for _ in range(5):
        play_round_white_wins(tournament)
    for p in tournament.players.values():
        assert p.opponents.count("bye") <= 1, f"{p.name} got several byes: {p.colors}"


def _five_player_round_4() -> List[EnginePlayer]:
    """Real state from a simulated 5-player event, right before round 4.

    assign_bye picks P02, and the remaining four are legally pairable
    (P00(W)-P03(B), P01(W)-P04(B)). Before the v1.2 color_streak fix,
    P03's ['W','B','bye'] was miscounted as two Blacks, the bracket found
    no candidate, and pair_round's fallback gave byes to all four.
    """
    return [
        make_player("P00", rating=2000, score=2.5, tpn=1, opponents=["P01", "P02", "P04"], colors=["W", "B", "B"]),
        make_player("P01", rating=1963, score=1.0, tpn=2, opponents=["P00", "P03", "bye"], colors=["B", "bye", "W"], had_pairing_bye=True),
        make_player("P02", rating=1926, score=2.5, tpn=3, opponents=["P00", "P03", "P04"], colors=["B", "W", "B"]),
        make_player("P03", rating=1889, score=2.0, tpn=4, opponents=["P01", "P02", "bye"], colors=["W", "B", "bye"], had_pairing_bye=True),
        make_player("P04", rating=1852, score=1.0, tpn=5, opponents=["P00", "P02", "bye"], colors=["bye", "W", "W"], had_pairing_bye=True),
    ]


def test_five_player_round_4_pairs_legally() -> None:
    players = _five_player_round_4()
    before = copy.deepcopy(players)
    pairings = pair_round(make_state(players, round_number=4))
    assert_valid_round(before, pairings)


def _unpairable_five_player_round_4() -> List[EnginePlayer]:
    """Real state from a simulated 5-player event: round 4 cannot be paired.

    P00 and P01 have both played P02, P03 and P04, and only P00/P01 are
    still bye-eligible. Whichever gets the bye, the other has no legal
    opponent left. The correct outcome is an error for the arbiter.
    """
    return [
        make_player("P00", rating=2000, score=2.5, tpn=1, opponents=["P02", "P03", "P04"], colors=["W", "B", "W"]),
        make_player("P01", rating=1963, score=1.5, tpn=2, opponents=["P02", "P03", "P04"], colors=["B", "W", "B"]),
        make_player("P02", rating=1926, score=1.5, tpn=3, opponents=["P00", "P01", "bye"], colors=["B", "bye", "W"], had_pairing_bye=True),
        make_player("P03", rating=1889, score=2.0, tpn=4, opponents=["P00", "P01", "bye"], colors=["W", "W", "bye"], had_pairing_bye=True),
        make_player("P04", rating=1852, score=1.5, tpn=5, opponents=["P00", "P01", "bye"], colors=["bye", "B", "B"], had_pairing_bye=True),
    ]


def test_unpairable_fixture_really_has_no_legal_round() -> None:
    from backend.engine.is_pairable import is_pairable
    players = _unpairable_five_player_round_4()
    for bye in players:
        if bye.had_pairing_bye:
            continue
        assert not is_pairable([p for p in players if p is not bye])


def test_unpairable_round_raises_instead_of_handing_out_byes() -> None:
    # Regression for P0-2: this used to return byes for P00, P01 and P04
    # (P04's second). FIDE Art. 1.9.3 leaves an unpairable round to the
    # Chief Arbiter, so the engine must stop and say so.
    players = _unpairable_five_player_round_4()
    with pytest.raises(UnpairableRoundError) as excinfo:
        pair_round(make_state(players, round_number=4))
    assert excinfo.value.legal_pairing_exists is False
    assert excinfo.value.round_number == 4
    assert sorted(excinfo.value.unpaired) == ["P00", "P01", "P02", "P03", "P04"]
    assert "1.9.3" in str(excinfo.value)
    assert not any(p.had_pairing_bye for p in players if p.name in ("P00", "P01"))


# --- late entries -------------------------------------------------------------

def _tournament_with_late_entrant() -> SwissTournament:
    """4 players play round 1, then 'Late' joins (lowest rating => highest TPN)."""
    tournament = new_tournament(4, 5)
    play_round_white_wins(tournament)
    assert tournament.add_player("Late", "f", 1000, 0)
    return tournament


def test_late_entry_is_padded_and_bye_ineligible() -> None:
    tournament = _tournament_with_late_entrant()
    late = tournament.players["Late"]
    assert late.late_entry_missed_rounds == 1
    assert late.opponents == ["bye"]
    assert late.colors == ["bye"]
    assert late.had_pairing_bye
    assert late.score == 0           # missed rounds award no points


def test_bridge_passes_late_entry_bye_flag_to_engine() -> None:
    tournament = _tournament_with_late_entrant()
    state = convert_to_pairing_format(tournament)
    late = next(p for p in state.players if p.name == "Late")
    assert late.had_pairing_bye


def test_late_entrant_does_not_get_the_bye() -> None:
    # Odd field of 5: 'Late' has 0 points and the highest TPN, so it would be
    # first in line for the bye if it were eligible.
    tournament = _tournament_with_late_entrant()
    play_round_white_wins(tournament)
    round_2 = tournament.rounds[-1]
    bye_games = [g for g in round_2 if g.black == "BYE"]
    assert len(bye_games) == 1
    assert bye_games[0].white != "Late"


def test_late_entry_padding_survives_recalculation() -> None:
    tournament = _tournament_with_late_entrant()
    tournament._recalculate_all_stats()
    late = tournament.players["Late"]
    assert late.opponents == ["bye"]
    assert late.had_pairing_bye


def test_late_entry_padding_survives_deleting_all_rounds() -> None:
    tournament = _tournament_with_late_entrant()
    assert tournament.delete_rounds_from(1)
    late = tournament.players["Late"]
    assert late.late_entry_missed_rounds == 1
    assert late.opponents == ["bye"]
    assert late.had_pairing_bye
    # Regular players lose their (replayed) state entirely.
    assert tournament.players["P00"].opponents == []


def test_late_entry_padding_survives_save_and_load(tmp_path) -> None:
    tournament = _tournament_with_late_entrant()
    path = tmp_path / "late.json"
    tournament.save_to_file(str(path))
    loaded = SwissTournament.load_from_file(str(path))
    loaded._recalculate_all_stats()
    late = loaded.players["Late"]
    assert late.late_entry_missed_rounds == 1
    assert late.opponents == ["bye"]
    assert late.had_pairing_bye


def test_entry_before_start_is_not_a_late_entry() -> None:
    tournament = new_tournament(3, 3)
    tournament.add_player("Early", "m", 1200, 0)
    early = tournament.players["Early"]
    assert early.late_entry_missed_rounds == 0
    assert early.opponents == []
    assert not early.had_pairing_bye
