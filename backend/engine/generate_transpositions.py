
from itertools import permutations
from backend.engine.Player import Player
from typing import Iterator, List

def generate_transpositions(S2: List[Player]) -> Iterator[List[Player]]:
    """
    Generate all transpositions (permutations) of S2.
    
    FIDE Article 4.2: All possible transpositions are sorted by lexicographic value.
    
    Args:
        S2: The bottom half of the bracket
        
    Yields:
        Permutations of S2 in lexicographic order
    """
    # Get BSNs (bracket sequence numbers) for sorting
    # BSN is the player's position in the original bracket order
    for perm in permutations(S2):
        yield list(perm)
