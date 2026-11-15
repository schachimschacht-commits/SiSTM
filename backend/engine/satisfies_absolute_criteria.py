
from typing import Tuple, List
from backend.engine.Player import Player

from backend.engine.check_no_rematch import check_no_rematch


def satisfies_absolute_criteria(candidate: List[Tuple[Player, Player]]) -> bool:
    """
    Check if a pairing candidate satisfies ALL absolute criteria.
    
    Note: This checks pairing validity only.
    Color assignment is done separately after pairing is determined.
    
    Args:
        candidate: List of (player1, player2) tuples
        
    Returns:
        True if candidate satisfies absolute criteria
    """
    for p1, p2 in candidate:
        # Criterion: No rematches
        if not check_no_rematch(p1, p2):
            return False
    
    return True