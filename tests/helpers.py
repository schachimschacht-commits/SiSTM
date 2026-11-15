"""Shared builders and validators for the backend test suite."""
from typing import Dict, Iterable, List

from backend.engine.Player import Player as EnginePlayer
from backend.engine.Pairing import Pairing
from backend.engine.TournamentState import TournamentState
from backend.engine.check_color_constraint import check_color_constraint
from backend.state.SwissTournament import SwissTournament


def make_player(name: str, score: float = 0.0, tpn: int = 1, rating: int = 1500,
                opponents: Iterable[str] = (), colors: Iterable[str] = (),
                had_pairing_bye: bool = False, had_forfeit_win: bool = False) -> EnginePlayer:
    """Build an engine Player the same way the bridge does (opponents as a set)."""
    return EnginePlayer(
        name=name,
        rating=rating,
        sex="m",
        score=score,
        tpn=tpn,
        opponents=set(opponents),
        colors=list(colors),
        had_pairing_bye=had_pairing_bye,
        had_forfeit_win=had_forfeit_win,
    )


def make_state(players: List[EnginePlayer], round_number: int) -> TournamentState:
    """Wrap engine players in a TournamentState."""
    return TournamentState(name="test", round_number=round_number, players=players)


class FakeGui:
    """Stand-in for TournamentGUI.

    `SwissTournament.start_next_round()` reads ratings/sex back from the GUI
    table in round 1. This returns the values already stored on the players,
    in insertion order (the GUI's row order).
    """

    def __init__(self) -> None:
        self.tournament: SwissTournament | None = None
        # Simulates ratings edited in the GUI table: name -> rating.
        self.table_ratings: Dict[str, int] = {}

    def _row(self, row: int):
        return list(self.tournament.players.values())[row]

    def get_rating_of_player(self, row: int, column: int) -> int:
        player = self._row(row)
        return self.table_ratings.get(player.name, player.rating)

    def get_sex_of_player(self, row: int, column: int) -> str:
        return self._row(row).sex


def new_tournament(n_players: int, total_rounds: int, name: str = "test") -> SwissTournament:
    """Create a SwissTournament with `n_players` players P00.. (descending rating)."""
    gui = FakeGui()
    tournament = SwissTournament(name, total_rounds, gui)
    gui.tournament = tournament
    for i in range(n_players):
        tournament.add_player(f"P{i:02d}", "m", 2000 - 37 * i, 0)
    return tournament


def play_round_white_wins(tournament: SwissTournament) -> None:
    """Pair the next round and enter 1-0 for every real game."""
    tournament.start_next_round()
    games = tournament.rounds[-1]
    results: Dict[int, str] = {}
    for idx, game in enumerate(games):
        if game.black != "BYE":
            results[idx] = "1-0"
    tournament.enter_results(results)
    tournament.update_player_stats()


def player_snapshot(tournament: SwissTournament) -> Dict[str, tuple]:
    """Every per-player field that save/load and replay must preserve."""
    snapshot = {}
    for name, p in tournament.players.items():
        snapshot[name] = (
            p.name, p.rating, p.sex, p.score, p.tpn, p.buchholz, p.sum_points,
            list(p.opponents), list(p.colors), p.had_pairing_bye,
            p.had_forfeit_win, p.late_entry_missed_rounds,
        )
    return snapshot


def assert_valid_round(players_before: List[EnginePlayer], pairings: List[Pairing]) -> None:
    """Check a pair_round() result against the state the engine was given.

    `players_before` must be an untouched copy: pair_round mutates
    had_pairing_bye and TPNs on the players it pairs.

    Checks: every player appears exactly once, nobody unknown appears,
    no rematch, both color assignments legal, at most one bye and only for
    an odd field, and the bye only goes to a bye-eligible player.
    """
    by_name = {p.name: p for p in players_before}
    seen: List[str] = []
    byes: List[str] = []

    for pairing in pairings:
        white = by_name[pairing.white.name]
        seen.append(white.name)
        if pairing.black is None:
            byes.append(white.name)
            continue
        black = by_name[pairing.black.name]
        seen.append(black.name)
        assert not white.has_played(black.name), f"rematch: {white.name} vs {black.name}"
        assert check_color_constraint(white, "W"), f"illegal W for {white.name} {white.colors}"
        assert check_color_constraint(black, "B"), f"illegal B for {black.name} {black.colors}"

    assert sorted(seen) == sorted(by_name), "every active player must be paired exactly once"
    assert len(byes) == len(players_before) % 2, f"expected {len(players_before) % 2} bye(s), got {byes}"
    for name in byes:
        assert not by_name[name].had_pairing_bye, f"{name} already had a pairing-allocated bye"
        assert not by_name[name].had_forfeit_win, f"{name} had a forfeit win and is bye-ineligible"
