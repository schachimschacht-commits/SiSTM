
from typing import Tuple, List
from backend.engine.Player import Player

from backend.engine.satisfies_absolute_criteria import satisfies_absolute_criteria
from backend.engine.can_assign_colors import can_assign_colors

def validate_candidate_with_colors(candidate: List[Tuple[Player, Player]]) -> bool:
    """
    Check if candidate satisfies absolute criteria AND has valid color assignments.
    
    This is the complete absolute criteria check including color constraints.
    """
    # First check basic pairing criteria
    if not satisfies_absolute_criteria(candidate):
        return False
    
    # Then check that colors can be assigned
    for p1, p2 in candidate:
        if not can_assign_colors(p1, p2):
            return False
    
    return True