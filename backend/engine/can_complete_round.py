from typing import List

from backend.engine.Player import Player
from backend.engine.is_pairable import is_pairable


def can_complete_round(players: List[Player]) -> bool:
    """
    Check whether a complete round-pairing exists for these players.

    FIDE C.04.3 Art. 1.9.1: a round-pairing is complete when all players,
    except at most one who receives the pairing-allocated bye, are paired.
    The pairing must satisfy the absolute criteria as implemented by
    is_pairable (C1 no rematch, colour constraint), and the bye assignee
    must be eligible under C2 (Art. 2.1.2): no previous pairing-allocated
    bye and no previous win without playing.

    Args:
        players: All players to be paired this round.

    Returns:
        True if at least one complete legal round-pairing exists.
    """
    if len(players) % 2 == 0:
        return is_pairable(players)

    for bye_candidate in players:
        if bye_candidate.had_pairing_bye or bye_candidate.had_forfeit_win:
            continue
        rest = [p for p in players if p is not bye_candidate]
        if is_pairable(rest):
            return True
    return False
