"""Editing players: SwissTournament.update_player / rename_player.

The GUI pushes every table edit through these methods, so whatever the
tournament holds is what gets saved (before 1.3.0, sex/rating edits only
reached the tournament when round 1 started).
"""
from pathlib import Path

import pytest

from backend.state.SwissTournament import MAX_RATING, SwissTournament
from tests.helpers import new_tournament, play_round_white_wins, player_snapshot


def _save_and_load(tournament: SwissTournament, tmp_path: Path) -> SwissTournament:
    path = tmp_path / "t.json"
    tournament.save_to_file(str(path))
    return SwissTournament.load_from_file(str(path))


# --- update_player ---------------------------------------------------------

def test_edits_before_the_start_survive_save_and_load(tmp_path: Path) -> None:
    tournament = new_tournament(4, 3)
    tournament.update_player("P02", sex="w", rating=2300)
    loaded = _save_and_load(tournament, tmp_path)
    assert loaded.players["P02"].sex == "W"
    assert loaded.players["P02"].rating == 2300
    assert loaded.players["P02"].tpn == 1


def test_rating_change_renumbers_tpns_before_the_start() -> None:
    tournament = new_tournament(4, 3)
    tournament.update_player("P00", rating=100)
    tpns = {name: p.tpn for name, p in tournament.players.items()}
    assert tpns == {"P01": 1, "P02": 2, "P03": 3, "P00": 4}


@pytest.mark.parametrize("rating", ["15OO", "-5", "12.5", "", MAX_RATING + 1])
def test_invalid_rating_is_rejected(rating) -> None:
    tournament = new_tournament(2, 1)
    with pytest.raises(ValueError):
        tournament.update_player("P00", rating=rating)
    assert tournament.players["P00"].rating == 2000


def test_english_f_is_stored_as_w() -> None:
    tournament = new_tournament(2, 1)
    tournament.update_player("P00", sex="f")
    assert tournament.players["P00"].sex == "W"


@pytest.mark.parametrize("sex", ["", "X", "male"])
def test_invalid_sex_is_rejected(sex: str) -> None:
    tournament = new_tournament(2, 1)
    with pytest.raises(ValueError):
        tournament.update_player("P00", sex=sex)


def test_rating_is_fixed_after_the_start_but_sex_is_not() -> None:
    tournament = new_tournament(4, 3)
    play_round_white_wins(tournament)
    with pytest.raises(ValueError):
        tournament.update_player("P01", rating=1000)
    tournament.update_player("P01", rating=tournament.players["P01"].rating)  # unchanged is fine
    tournament.update_player("P01", sex="D")
    assert tournament.players["P01"].sex == "D"


def test_add_player_validates_and_normalizes() -> None:
    tournament = new_tournament(2, 1)
    assert tournament.add_player("  Neu  ", "w", "1500", 0)
    assert tournament.players["Neu"].sex == "W"
    assert tournament.players["Neu"].rating == 1500
    with pytest.raises(ValueError):
        tournament.add_player("Bad", "M", "abc", 0)
    with pytest.raises(ValueError):
        tournament.add_player("BYE", "M", 1500, 0)


# --- rename_player ---------------------------------------------------------

def test_rename_updates_every_reference() -> None:
    tournament = new_tournament(5, 4)               # odd: one player gets a bye
    play_round_white_wins(tournament)
    play_round_white_wins(tournament)
    tournament.withdraw_player("P01")
    old_opponents_of_p01 = list(tournament.players["P01"].opponents)

    tournament.rename_player("P01", "Anna")

    assert "P01" not in tournament.players
    assert tournament.players["Anna"].name == "Anna"
    assert tournament.players["Anna"].opponents == old_opponents_of_p01
    assert tournament.withdrawn_players == {"Anna"}
    for player in tournament.players.values():
        assert "P01" not in player.opponents
    for round_games in tournament.rounds:
        for game in round_games:
            assert "P01" not in (game.white, game.black)
    assert list(tournament.players) == ["P00", "Anna", "P02", "P03", "P04"]


def test_rename_keeps_stats_identical_after_replay(tmp_path: Path) -> None:
    tournament = new_tournament(6, 4)
    play_round_white_wins(tournament)
    play_round_white_wins(tournament)
    before = player_snapshot(tournament)

    tournament.rename_player("P03", "Carla")
    tournament._recalculate_all_stats()
    after = player_snapshot(_save_and_load(tournament, tmp_path))

    def renamed(value):
        if isinstance(value, list):
            return [renamed(v) for v in value]
        if isinstance(value, tuple):
            return tuple(renamed(v) for v in value)
        return "Carla" if value == "P03" else value

    expected = {("Carla" if name == "P03" else name): renamed(snap) for name, snap in before.items()}
    assert after == expected


def test_renamed_player_is_never_paired_against_a_past_opponent_again() -> None:
    tournament = new_tournament(10, 4)
    play_round_white_wins(tournament)
    first_opponent = tournament.players["P00"].opponents[0]
    tournament.rename_player("P00", "Zed")
    for _ in range(3):
        play_round_white_wins(tournament)
    assert tournament.players["Zed"].opponents.count(first_opponent) == 1


@pytest.mark.parametrize("new_name", ["", "   ", "BYE", "bye", "P01"])
def test_invalid_rename_is_rejected(new_name: str) -> None:
    tournament = new_tournament(3, 2)
    with pytest.raises(ValueError):
        tournament.rename_player("P00", new_name)
    assert list(tournament.players) == ["P00", "P01", "P02"]


def test_rename_to_same_name_is_a_no_op() -> None:
    tournament = new_tournament(3, 2)
    tournament.rename_player("P00", " P00 ")
    assert list(tournament.players) == ["P00", "P01", "P02"]


def test_rename_unknown_player_raises_key_error() -> None:
    with pytest.raises(KeyError):
        new_tournament(2, 1).rename_player("nobody", "x")
