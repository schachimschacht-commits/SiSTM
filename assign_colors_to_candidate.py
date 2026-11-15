
from typing import List, Tuple
from Player import Player
from Pairing import Pairing
from assign_colors_to_pair import assign_colors_to_pair

def assign_colors_to_candidate(candidate: List[Tuple[Player, Player]]) -> List[Pairing]:
    """
    Assign colors to all pairs in a candidate.
    
    Args:
        candidate: List of (player1, player2) tuples
        
    Returns:
        List of Pairings with colors assigned
    """
    pairings = []
    
    for p1, p2 in candidate:
        pairing = assign_colors_to_pair(p1, p2)
        pairings.append(pairing)
    
    return pairings