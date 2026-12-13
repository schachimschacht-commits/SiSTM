"""TPN consistency between GUI state and engine; persistent initial colour.

- TPNs follow ratings corrected before round 1, and equal
  the engine's round-1 numbering, so they don't change after round 1.
- The initial colour (FIDE C.04.3 Art. 5.1) is drawn once before round 1,
  saved with the tournament, and handed to the engine every round.
"""
import json
from pathlib import Path

from backend.bridge.integration_bridge import convert_to_pairing_format
from backend.engine import config
from backend.state.SwissTournament import SwissTournament
from tests.helpers import new_tournament, play_round_white_wins


def _engine_round_one_tpns(tournament: SwissTournament) -> dict:
    state = convert_to_pairing_format(tournament)
    state.recalculateTPN()
    return {p.name: p.tpn for p in state.players}


def test_tpns_follow_ratings_corrected_before_round_one() -> None:
    tournament = new_tournament(4, 3)            # P00 highest ... P03 lowest
    tournament.update_player("P03", rating=2500)  # organizer fixes a rating
    play_round_white_wins(tournament)

    assert tournament.players["P03"].rating == 2500
    assert tournament.players["P03"].tpn == 1
    assert [tournament.players[n].tpn for n in ("P00", "P01", "P02")] == [2, 3, 4]


def test_gui_tpns_equal_engine_round_one_tpns() -> None:
    tournament = new_tournament(7, 3)
    tournament.update_player("P05", rating=2100)
    tournament.update_player("P01", rating=1500)
    play_round_white_wins(tournament)
    gui_tpns = {name: p.tpn for name, p in tournament.players.items()}
    assert gui_tpns == _engine_round_one_tpns(tournament)


def test_withdrawn_before_round_one_are_numbered_last() -> None:
    tournament = new_tournament(5, 3)
    tournament.withdraw_player("P00")            # the top-rated player
    play_round_white_wins(tournament)
    assert tournament.players["P00"].tpn == 5
    active_tpns = {n: p.tpn for n, p in tournament.players.items() if n != "P00"}
    assert active_tpns == _engine_round_one_tpns(tournament)


def test_tpns_do_not_change_after_round_one() -> None:
    tournament = new_tournament(6, 4)
    play_round_white_wins(tournament)
    after_round_one = {n: p.tpn for n, p in tournament.players.items()}
    play_round_white_wins(tournament)
    play_round_white_wins(tournament)
    assert {n: p.tpn for n, p in tournament.players.items()} == after_round_one


def test_initial_colour_is_drawn_once_at_round_one() -> None:
    tournament = new_tournament(4, 3)
    assert tournament.initial_color is None
    play_round_white_wins(tournament)
    drawn = tournament.initial_color
    assert drawn in ("W", "B")
    play_round_white_wins(tournament)
    assert tournament.initial_color == drawn


def test_initial_colour_survives_save_load_and_reaches_engine(tmp_path: Path) -> None:
    tournament = new_tournament(6, 3)
    play_round_white_wins(tournament)
    drawn = tournament.initial_color
    path = tmp_path / "t.json"
    tournament.save_to_file(str(path))

    config.initial_color = None                  # fresh process after reload
    reloaded = SwissTournament.load_from_file(str(path))
    assert reloaded.initial_color == drawn
    reloaded.start_next_round()
    assert config.initial_color == drawn


def test_round_one_uses_the_drawn_colour_for_tpn_parity() -> None:
    # Board 1 in round 1 is TPN 1 (odd) vs TPN 4: TPN 1 gets the initial colour.
    for colour in ("W", "B"):
        tournament = new_tournament(8, 3)
        tournament.initial_color = colour        # e.g. chosen by the arbiter
        tournament.start_next_round()
        board_one = tournament.rounds[0][0]
        top = board_one.white if colour == "W" else board_one.black
        assert top == "P00"


def test_files_without_initial_colour_still_load(tmp_path: Path) -> None:
    tournament = new_tournament(2, 1)
    path = tmp_path / "old.json"
    tournament.save_to_file(str(path))
    data = json.loads(path.read_text(encoding="utf-8"))
    del data["initial_color"]
    path.write_text(json.dumps(data), encoding="utf-8")
    assert SwissTournament.load_from_file(str(path)).initial_color is None
