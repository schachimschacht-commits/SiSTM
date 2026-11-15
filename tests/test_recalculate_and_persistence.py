"""SwissTournament._recalculate_all_stats replay and save/load round-trip.

_recalculate_all_stats() is the single source of truth: it resets derived
player stats and replays self.rounds (CLAUDE.md "Domain rules").
"""
from pathlib import Path

import pytest

from backend.state.SwissTournament import SwissTournament
from tests.conftest import saved_tournament_files
from tests.helpers import new_tournament, play_round_white_wins, player_snapshot

SAVED = saved_tournament_files()
IDS = [p.stem for p in SAVED]


def _core_stats(tournament: SwissTournament) -> dict:
    """Stats replay must reproduce exactly (Buchholz can be stale on disk)."""
    stats = {}
    for name, p in tournament.players.items():
        stats[name] = (p.score, list(p.opponents), list(p.colors), p.had_pairing_bye)
    return stats


# --- replay ------------------------------------------------------------------

@pytest.mark.parametrize("path", SAVED, ids=IDS)
def test_replay_reproduces_saved_stats(path: Path) -> None:
    tournament = SwissTournament.load_from_file(str(path))
    saved = _core_stats(tournament)
    tournament._recalculate_all_stats()
    assert _core_stats(tournament) == saved


@pytest.mark.parametrize("path", SAVED, ids=IDS)
def test_replay_is_idempotent(path: Path) -> None:
    tournament = SwissTournament.load_from_file(str(path))
    tournament._recalculate_all_stats()
    first = player_snapshot(tournament)
    tournament._recalculate_all_stats()
    assert player_snapshot(tournament) == first


def test_replay_matches_live_result_entry() -> None:
    tournament = new_tournament(7, 3)
    for _ in range(3):
        play_round_white_wins(tournament)
    live = player_snapshot(tournament)
    tournament._recalculate_all_stats()
    assert player_snapshot(tournament) == live


def test_edit_round_result_rescores_and_reverts() -> None:
    tournament = new_tournament(6, 3)
    play_round_white_wins(tournament)
    play_round_white_wins(tournament)
    original = player_snapshot(tournament)

    game = tournament.rounds[0][0]
    assert tournament.edit_round_result(1, 0, "0-1")
    assert tournament.players[game.white].score == original[game.white][3] - 1
    assert tournament.players[game.black].score == original[game.black][3] + 1

    assert tournament.edit_round_result(1, 0, "1-0")
    assert player_snapshot(tournament) == original


def test_edit_round_result_rejects_bad_indices() -> None:
    tournament = new_tournament(4, 2)
    play_round_white_wins(tournament)
    assert not tournament.edit_round_result(0, 0, "1-0")
    assert not tournament.edit_round_result(2, 0, "1-0")
    assert not tournament.edit_round_result(1, 99, "1-0")


def test_delete_rounds_restores_earlier_state() -> None:
    tournament = new_tournament(5, 4)
    play_round_white_wins(tournament)
    after_round_1 = player_snapshot(tournament)
    play_round_white_wins(tournament)
    play_round_white_wins(tournament)

    assert tournament.delete_rounds_from(2)
    assert tournament.current_round == 1
    assert len(tournament.rounds) == 1
    assert tournament.tournament_started
    assert player_snapshot(tournament) == after_round_1


def test_deleting_a_bye_round_restores_bye_eligibility() -> None:
    tournament = new_tournament(5, 3)
    play_round_white_wins(tournament)
    bye_player = next(g.white for g in tournament.rounds[0] if g.black == "BYE")
    assert tournament.players[bye_player].had_pairing_bye

    assert tournament.delete_rounds_from(1)
    assert not tournament.tournament_started
    assert not tournament.players[bye_player].had_pairing_bye
    assert tournament.players[bye_player].score == 0


def test_unfinished_games_are_not_replayed() -> None:
    tournament = new_tournament(4, 2)
    tournament.start_next_round()          # results not entered yet
    tournament._recalculate_all_stats()
    for p in tournament.players.values():
        assert p.score == 0
        assert p.opponents == []


# --- save / load ---------------------------------------------------------------

def _tournament_state(t: SwissTournament) -> dict:
    rounds = []
    for round_games in t.rounds:
        rounds.append([(g.white, g.black, g.result) for g in round_games])
    return {
        "name": t.name,
        "total_rounds": t.total_rounds,
        "current_round": t.current_round,
        "created_date": t.created_date,
        "tournament_started": t.tournament_started,
        "withdrawn_players": set(t.withdrawn_players),
        "initial_color": t.initial_color,
        "players": player_snapshot(t),
        "rounds": rounds,
    }


@pytest.mark.parametrize("path", SAVED, ids=IDS)
def test_save_load_round_trip_of_saved_tournaments(path: Path, tmp_path: Path) -> None:
    original = SwissTournament.load_from_file(str(path))
    out = tmp_path / "copy.json"
    original.save_to_file(str(out))
    reloaded = SwissTournament.load_from_file(str(out))
    assert _tournament_state(reloaded) == _tournament_state(original)


def test_save_load_round_trip_of_live_tournament(tmp_path: Path) -> None:
    tournament = new_tournament(7, 4, name="Schach im Schacht – Ümlaut-Test")
    play_round_white_wins(tournament)
    tournament.add_player("Late", "f", 1100, 0)
    tournament.withdraw_player("P03")
    play_round_white_wins(tournament)

    out = tmp_path / "live.json"
    tournament.save_to_file(str(out))
    reloaded = SwissTournament.load_from_file(str(out))
    assert _tournament_state(reloaded) == _tournament_state(tournament)

    # ...and replaying the reloaded file reproduces the live stats.
    reloaded._recalculate_all_stats()
    assert player_snapshot(reloaded) == player_snapshot(tournament)


def test_load_defaults_for_fields_missing_in_older_files(tmp_path: Path) -> None:
    import json
    tournament = new_tournament(2, 1)
    out = tmp_path / "old.json"
    tournament.save_to_file(str(out))
    data = json.loads(out.read_text(encoding="utf-8"))
    del data["withdrawn_players"]
    for pdata in data["players"].values():
        for key in ("tpn", "had_pairing_bye", "had_forfeit_win", "late_entry_missed_rounds"):
            del pdata[key]
    out.write_text(json.dumps(data), encoding="utf-8")

    reloaded = SwissTournament.load_from_file(str(out))
    assert reloaded.withdrawn_players == set()
    for p in reloaded.players.values():
        assert p.tpn == 0
        assert not p.had_pairing_bye
        assert not p.had_forfeit_win
        assert p.late_entry_missed_rounds == 0
