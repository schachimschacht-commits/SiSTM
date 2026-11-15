from typing import List, Iterator, Tuple
from backend.engine.Player import Player
from itertools import combinations

def generate_exchanges(S1: List[Player], S2: List[Player]) -> Iterator[Tuple[List[Player], List[Player]]]:
    """
    Generate all resident exchanges between S1 and S2.
    
    FIDE Article 4.3: Exchanges swap equally-sized groups between S1 and S2.
    Priority rules:
    1. Smallest number of exchanged players
    2. Smallest sum difference
    3. Largest differing player from S1 to S2
    4. Smallest differing player from S2 to S1
    
    Args:
        S1, S2: The two halves of the bracket
        
    Yields:
        (new_S1, new_S2) tuples after exchange
    """
    n1 = len(S1)
    n2 = len(S2)
    
    # Try exchanges from size 1 up to min(n1, n2)
    for exchange_size in range(1, min(n1, n2) + 1):
        # Generate all combinations of players to exchange
        s1_combinations = list(combinations(range(n1), exchange_size))
        s2_combinations = list(combinations(range(n2), exchange_size))
        
        exchanges = []
        for s1_indices in s1_combinations:
            for s2_indices in s2_combinations:
                # Calculate priority metrics for sorting
                s1_sum = sum(s1_indices)
                s2_sum = sum(s2_indices)
                sum_diff = abs(s2_sum - s1_sum)
                max_s1_idx = max(s1_indices) if s1_indices else -1
                min_s2_idx = min(s2_indices) if s2_indices else float('inf')
                
                exchanges.append({
                    's1_indices': s1_indices,
                    's2_indices': s2_indices,
                    'sum_diff': sum_diff,
                    'max_s1_idx': max_s1_idx,
                    'min_s2_idx': min_s2_idx
                })
        
        # Sort by FIDE priority rules
        exchanges.sort(key=lambda x: (
            x['sum_diff'],           # Rule 2: smallest sum difference
            -x['max_s1_idx'],        # Rule 3: largest from S1 to S2 (negated for desc)
            x['min_s2_idx']          # Rule 4: smallest from S2 to S1
        ))
        
        # Generate the actual exchanges
        for ex in exchanges:
            new_S1 = S1.copy()
            new_S2 = S2.copy()
            
            # Swap the players
            s1_players = [S1[i] for i in ex['s1_indices']]
            s2_players = [S2[i] for i in ex['s2_indices']]
            
            # Remove from original positions (in reverse to maintain indices)
            for i in sorted(ex['s1_indices'], reverse=True):
                new_S1.pop(i)
            for i in sorted(ex['s2_indices'], reverse=True):
                new_S2.pop(i)
            
            # Add to new positions
            new_S1.extend(s2_players)
            new_S2.extend(s1_players)
            
            # Re-sort by TPN (article 1.2)
            new_S1.sort(key=lambda p: p.tpn)
            new_S2.sort(key=lambda p: p.tpn)
            
            yield (new_S1, new_S2)
