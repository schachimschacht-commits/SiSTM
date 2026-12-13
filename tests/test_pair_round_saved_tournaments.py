"""pair_round on every saved tournament (tests/fixtures/, plus local tournaments/): no crash, valid output.

Pairs the *next* round exactly as the GUI does: SwissTournament.start_next_round()
increments current_round and then hands the tournament to the bridge.
"""
import copy
from pathlib import Path
from typing import List

import pytest

from backend.bridge.integration_bridge import (convert_to_pairing_format,
                                               generate_pairings_for_gui)
from backend.engine.Pairing import Pairing
from backend.engine.UnpairableRoundError import UnpairableRoundError
from backend.engine.load_tournament_from_json import load_tournament_from_json
from backend.engine.pair_round import pair_round
from backend.state.SwissTournament import SwissTournament
from tests.conftest import saved_tournament_files
from tests.helpers import assert_valid_round

SAVED = saved_tournament_files()
IDS = [p.stem for p in SAVED]


def _load_for_next_round(path: Path) -> SwissTournament:
    tournament = SwissTournament.load_from_file(str(path))
    tournament.current_round += 1
    return tournament


def test_saved_tournaments_are_present() -> None:
    assert len(SAVED) >= 5, "tests/fixtures/ tournaments are missing"


@pytest.mark.parametrize("path", SAVED, ids=IDS)
def test_pair_round_produces_a_valid_round(path: Path) -> None:
    tournament = _load_for_next_round(path)
    before = convert_to_pairing_format(tournament).players
    state = convert_to_pairing_format(tournament)

    pairings: List[Pairing] = pair_round(state)

    assert_valid_round(before, pairings)


@pytest.mark.parametrize("path", SAVED, ids=IDS)
def test_withdrawn_players_are_never_paired(path: Path) -> None:
    tournament = _load_for_next_round(path)
    games = generate_pairings_for_gui(tournament)
    paired = set()
    for game in games:
        paired.add(game["white"])
        paired.add(game["black"])
    assert not (paired & tournament.withdrawn_players)


@pytest.mark.parametrize("path", SAVED, ids=IDS)
def test_bridge_output_format(path: Path) -> None:
    tournament = _load_for_next_round(path)
    games = generate_pairings_for_gui(tournament)
    for game in games:
        assert set(game) == {"white", "black", "result"}
        assert game["white"] in tournament.players
        if game["black"] == "BYE":
            assert game["result"] == "1-0"     # byes are scored immediately
        else:
            assert game["black"] in tournament.players
            assert game["result"] is None
    # Byes are listed after all real games (pair_round output ordering).
    is_bye = [g["black"] == "BYE" for g in games]
    assert is_bye == sorted(is_bye)


@pytest.mark.parametrize("path", SAVED, ids=IDS)
def test_real_games_are_ordered_by_score_then_tpn(path: Path) -> None:
    tournament = _load_for_next_round(path)
    pairings = pair_round(convert_to_pairing_format(tournament))
    keys = []
    for p in pairings:
        if p.black is None:
            continue
        keys.append((-max(p.white.score, p.black.score),
                     -(p.white.score + p.black.score),
                     min(p.white.tpn, p.black.tpn)))
    assert keys == sorted(keys)


@pytest.mark.parametrize("path", SAVED, ids=IDS)
def test_pairing_does_not_touch_gui_side_players(path: Path) -> None:
    # The bridge must hand the engine copies: pair_round mutates TPN and
    # had_pairing_bye on the players it receives.
    tournament = _load_for_next_round(path)
    snapshot = copy.deepcopy({n: vars(p) for n, p in tournament.players.items()})
    generate_pairings_for_gui(tournament)
    assert {n: vars(p) for n, p in tournament.players.items()} == snapshot


def _completed_unfinished() -> List[Path]:
    """Saved tournaments where the next round can be started right away."""
    result = []
    for path in SAVED:
        t = SwissTournament.load_from_file(str(path))
        if not (0 < t.current_round < t.total_rounds):
            continue
        if any(g.result is None for g in t.rounds[-1]):
            continue
        result.append(path)
    return result


@pytest.mark.parametrize("path", _completed_unfinished(), ids=lambda p: p.stem)
def test_start_next_round_end_to_end(path: Path) -> None:
    tournament = SwissTournament.load_from_file(str(path))
    previous_round = tournament.current_round
    bye_eligible_before = {n for n, p in tournament.players.items() if not p.had_pairing_bye}

    assert tournament.start_next_round()

    assert tournament.current_round == previous_round + 1
    assert len(tournament.rounds) == tournament.current_round
    for game in tournament.rounds[-1]:
        if game.black == "BYE":
            assert game.white in bye_eligible_before
            bye_player = tournament.players[game.white]
            assert bye_player.had_pairing_bye
            assert bye_player.opponents[-1] == "bye"


def _eleven_player_round_6() -> List:
    """Real state from a simulated 11-player event, right before round 6.

    assign_bye picks P02 (lowest score, eligible). Removing P02 leaves a
    field that is_pairable() confirms has a legal pairing under the
    absolute criteria. P02 is the only resident of the lowest scoregroup,
    so after the pre-assigned bye the moved-down players have nobody to be
    paired with (no bracket per Art. 1.3.2) and pair_round refuses the round.
    """
    from tests.helpers import make_player
    return [
        make_player("P00", rating=2000, score=4.0, tpn=1, opponents=["P01", "P03", "P05", "P08", "P09"], colors=["W", "B", "W", "B", "W"]),
        make_player("P01", rating=1963, score=2.0, tpn=2, opponents=["P00", "P02", "P06", "P10", "bye"], colors=["B", "W", "B", "bye", "W"], had_pairing_bye=True),
        make_player("P02", rating=1926, score=1.0, tpn=3, opponents=["P01", "P04", "P07", "P09", "P10"], colors=["W", "B", "W", "B", "W"]),
        make_player("P03", rating=1889, score=3.0, tpn=4, opponents=["P00", "P05", "P06", "P07", "P08"], colors=["B", "W", "B", "W", "B"]),
        make_player("P04", rating=1852, score=2.0, tpn=5, opponents=["P02", "P07", "P08", "P09", "bye"], colors=["W", "B", "bye", "W", "B"], had_pairing_bye=True),
        make_player("P05", rating=1815, score=4.5, tpn=6, opponents=["P00", "P03", "P06", "P07", "P09"], colors=["B", "W", "W", "B", "B"]),
        make_player("P06", rating=1778, score=2.0, tpn=7, opponents=["P01", "P03", "P05", "P09", "bye"], colors=["W", "B", "B", "W", "bye"], had_pairing_bye=True),
        make_player("P07", rating=1741, score=3.0, tpn=8, opponents=["P02", "P03", "P04", "P05", "P10"], colors=["B", "W", "B", "B", "W"]),
        make_player("P08", rating=1704, score=3.0, tpn=9, opponents=["P00", "P03", "P04", "P10", "bye"], colors=["W", "bye", "B", "W", "W"], had_pairing_bye=True),
        make_player("P09", rating=1667, score=3.0, tpn=10, opponents=["P00", "P02", "P04", "P05", "P06"], colors=["B", "B", "W", "W", "B"]),
        make_player("P10", rating=1630, score=2.5, tpn=11, opponents=["P01", "P02", "P07", "P08", "bye"], colors=["bye", "W", "W", "B", "B"], had_pairing_bye=True),
    ]


def test_eleven_player_fixture_really_has_a_legal_pairing() -> None:
    from backend.engine.is_pairable import is_pairable
    players = _eleven_player_round_6()
    assert is_pairable([p for p in players if p.name != "P02"])


@pytest.mark.xfail(strict=True, raises=UnpairableRoundError, reason=(
    "Known bug (NEXT_STEPS.md P0-3, FIDE_DEVIATIONS N6): the pre-assigned bye "
    "empties the lowest scoregroup, MDPs end up with no residents to pair "
    "with, and pair_round refuses the round with "
    "UnpairableRoundError(legal_pairing_exists=True) although a legal "
    "pairing exists."
))
def test_pairs_whenever_a_legal_pairing_exists() -> None:
    from backend.engine.TournamentState import TournamentState
    players = _eleven_player_round_6()
    before = copy.deepcopy(players)
    pairings = pair_round(TournamentState(name="sim", round_number=6, players=players))
    assert_valid_round(before, pairings)


@pytest.mark.xfail(strict=True, raises=TypeError, reason=(
    "Known bug (NEXT_STEPS.md test gaps #5): load_tournament_from_json passes "
    "`color_history=` but engine Player's field is `colors`. Only used by "
    "scripts/_example_pairing.py and scripts/test.ipynb."
))
def test_load_tournament_from_json_builds_engine_state() -> None:
    state = load_tournament_from_json(str(SAVED[0]))
    assert state.players


def test_engine_defect_reaches_the_arbiter_as_a_clear_error() -> None:
    # Until P0-3 is fixed, the failure must at least be arbiter-facing.
    from backend.engine.TournamentState import TournamentState
    players = _eleven_player_round_6()
    with pytest.raises(UnpairableRoundError) as excinfo:
        pair_round(TournamentState(name="sim", round_number=6, players=players))
    assert excinfo.value.legal_pairing_exists is True
    assert excinfo.value.unpaired                 # names the players to pair by hand
    assert "manually" in str(excinfo.value)
