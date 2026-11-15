
from backend.engine.Player import Player

def check_color_constraint(player: Player, proposed_color: str) -> bool:
    """
    Absolute Criterion: Check if player can receive proposed color.
    
    FIDE Rules:
    - A player cannot receive the same color more than twice in a row
    - After 2 same colors, opposite color is MANDATORY
    
    Args:
        player: The player
        proposed_color: 'W' or 'B'
        
    Returns:
        True if color assignment is allowed
    """
    color, streak = player.color_streak()
    
    # No history = any color OK
    if not color:
        return True
    
    # If player has had same color 2+ times in a row, must get opposite
    if streak >= 2:
        return proposed_color != color
    
    # Otherwise any color is acceptable (preference is handled in quality criteria)
    return True