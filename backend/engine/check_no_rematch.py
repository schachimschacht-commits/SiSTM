
from backend.engine.Player import Player

def check_no_rematch(p1: Player, p2: Player) -> bool:
    """
    Absolute Criterion: Players must not have played each other before.
    
    Returns:
        True if pairing is allowed (no previous game)
        False if players have already played
    """
    return not p1.has_played(p2.name)