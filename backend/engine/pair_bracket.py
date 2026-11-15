from backend.engine.find_valid_candidate import find_valid_candidate
from backend.engine.assign_colors_to_candidate import assign_colors_to_candidate

def pair_bracket(bracket):
    pairings = []
    pending_downfloaters = []
    pending_upfloaters = []

    # Remove players with no legal opponents
    for p in bracket.players:
        if not bracket.has_legal_opponent(p):
            floater = p
            print(f"Floating down: {floater.name} (TPN {floater.tpn})")
            if floater in bracket.players:
                bracket.players.remove(floater)
            if floater in bracket.upfloaters:
                bracket.upfloaters.remove(floater)
            if floater in bracket.downfloaters:
                bracket.downfloaters.remove(floater)
            pending_downfloaters.append(floater)

    # Make bracket even if needed
    if len(bracket.players) % 2 != 0:
        floater = None
        available = bracket.get_available_for_float()
        
        for p in available:
            # Test if removing this player leaves everyone with legal opponents
            remaining = [x for x in bracket.players if x != p]
            all_have_opponents = all(
                any(not player.has_played(other.name) 
                    for other in remaining if other != player)
                for player in remaining
            )
            
            if all_have_opponents:
                floater = p
                break
        
        # Fallback: take first available if none found
        if floater is None and available:
            floater = available[0]
        
        if floater:
            print(f"Floating down to make even: {floater.name} (TPN {floater.tpn})")
            if floater in bracket.players:
                bracket.players.remove(floater)
            if floater in bracket.upfloaters:
                bracket.upfloaters.remove(floater)
            if floater in bracket.downfloaters:
                bracket.downfloaters.remove(floater)
            pending_downfloaters.append(floater)
    
    # Limbo (FIDE C.04.3 Art. 3.1.3, 3.2.2, 3.2.4, 3.3.4): each MDP paired
    # in this bracket needs a resident partner, so at most as many MDPs as
    # there are residents can go to S1 ("the first set of M1 pairable
    # MDPs"). The excluded, lowest-ranked MDPs are in the Limbo and are
    # bound to double-float. Without this, candidate generation gave up
    # with "Big Problem, not pairable" (NEXT_STEPS.md P0-3).
    residents = bracket.get_available_for_float()
    excess = len(bracket.downfloaters) - len(residents)
    if excess > 0:
        # Ranking per Art. 1.2: higher score first, then lower TPN.
        ranked_mdps = sorted(bracket.downfloaters, key=lambda p: (-p.score, p.tpn))
        limbo = ranked_mdps[len(ranked_mdps) - excess:]
        for floater in limbo:
            print(f"Limbo, floating down again: {floater.name} (TPN {floater.tpn})")
            bracket.downfloaters.remove(floater)
            if floater in bracket.players:
                bracket.players.remove(floater)
            pending_downfloaters.append(floater)

    # Find valid pairing candidate
    print(f"\nSearching for valid pairing...")
    result = find_valid_candidate(bracket)
    
    if result is None:
        print(f"ERROR: No valid pairing found for bracket!")
        print(f"This should not happen with proper floating logic.")
        for p in bracket.players:
            print(f"Floating down: {p.name} (TPN {p.tpn})")
            pending_downfloaters.append(p)
        return [], pending_downfloaters, pending_upfloaters
    
    candidate, method = result
    print(f"Found valid pairing using: {method}")
    
    # Assign colors
    pairings = assign_colors_to_candidate(candidate)
    
    return pairings, pending_downfloaters, pending_upfloaters