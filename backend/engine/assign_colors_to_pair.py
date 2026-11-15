from backend.engine.Player import Player
from backend.engine.Pairing import Pairing
from backend.engine.check_color_constraint import check_color_constraint
from backend.engine.get_initial_color import get_initial_color

def assign_colors_to_pair(p1: Player, p2: Player) -> Pairing:
    """
    Assign colors to a pair of players.
    
    Priority:
    0. First round: odd TPN gets black, even TPN gets white
    1. Absolute color constraints (must be satisfied)
    2. Color preference (balance)
    3. Alternation preference
    
    Args:
        p1, p2: The two players to pair
        
    Returns:
        Pairing with colors assigned
    """
    # FIRST ROUND SPECIAL RULE
    # If both players have no color history, use TPN rule
    if not p1.colors and not p2.colors:
        initial_color = get_initial_color()
        i1 = 1
        i2 = 0
        if initial_color == 'W':
            i1 = 0
            i2 = 1
        if p1.tpn < p2.tpn:
            # Odd TPN gets black, even TPN gets white
            if p1.tpn % 2 == i1:
                return Pairing(white=p2, black=p1)
            elif p1.tpn % 2 == i2:
                return Pairing(white=p1, black=p2)
        else:
            # Odd TPN gets black, even TPN gets white
            if p2.tpn % 2 == i1:
                return Pairing(white=p1, black=p2)
            elif p2.tpn % 2 == i2:
                return Pairing(white=p2, black=p1)
    
    # Check absolute constraints
    p1_can_white = check_color_constraint(p1, 'W')
    p1_can_black = check_color_constraint(p1, 'B')
    p2_can_white = check_color_constraint(p2, 'W')
    p2_can_black = check_color_constraint(p2, 'B')
    
    # If only one valid assignment, use it
    if p1_can_white and p2_can_black and not (p1_can_black and p2_can_white):
        return Pairing(white=p1, black=p2)
    
    if p1_can_black and p2_can_white and not (p1_can_white and p2_can_black):
        return Pairing(white=p2, black=p1)
    
    # Both assignments possible - use color preference
    p1_pref = p1.color_preference()  # positive = wants white
    p2_pref = p2.color_preference()  # positive = wants white
    
    # Strong preference: difference >= 2
    if p1_pref - p2_pref >= 2:
        # p1 wants white more than p2
        return Pairing(white=p1, black=p2)
    elif p2_pref - p1_pref >= 2:
        # p2 wants white more than p1
        return Pairing(white=p2, black=p1)
    
    # Mild preference or equal: use due color
    # "Due color" = the color a player should get to maintain balance
    p1_due = 'W' if p1_pref > 0 else 'B' if p1_pref < 0 else None
    p2_due = 'W' if p2_pref > 0 else 'B' if p2_pref < 0 else None
    
    if p1_due == 'W' and p2_due == 'B':
        return Pairing(white=p1, black=p2)
    elif p1_due == 'B' and p2_due == 'W':
        return Pairing(white=p2, black=p1)
    
    # Equal preference: use alternation preference
    # Player with lower TPN gets the opposite color from their last game
    lower_tpn_player = p1 if p1.tpn < p2.tpn else p2
    higher_tpn_player = p2 if p1.tpn < p2.tpn else p1
    
    # Get last color of lower TPN player
    last_color = None
    if lower_tpn_player.colors:
        # Find last non-bye color
        for color in reversed(lower_tpn_player.colors):
            if color != 'bye':
                last_color = color
                break
    
    if last_color == 'W':
        # Lower TPN player gets black (opposite)
        if lower_tpn_player == p1:
            return Pairing(white=p2, black=p1)
        else:
            return Pairing(white=p1, black=p2)
    elif last_color == 'B':
        # Lower TPN player gets white (opposite)
        if lower_tpn_player == p1:
            return Pairing(white=p1, black=p2)
        else:
            return Pairing(white=p2, black=p1)
    else:
        # No history, use rating as tiebreaker
        if p1.rating >= p2.rating:
            return Pairing(white=p1, black=p2)
        else:
            return Pairing(white=p2, black=p1)