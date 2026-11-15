
from backend.engine.Player import Player
from backend.engine.check_color_constraint import check_color_constraint

def can_assign_colors(p1: Player, p2: Player) -> bool:
    """
    Check if ANY valid color assignment exists for this pair.
    
    This is more restrictive than satisfies_absolute_criteria because
    it checks if there's at least one way to assign colors that satisfies
    both players' absolute color constraints.
    
    Returns:
        True if at least one valid color assignment exists
    """
    # Can we assign p1=white, p2=black?
    option1 = check_color_constraint(p1, 'W') and check_color_constraint(p2, 'B')
    
    # Can we assign p1=black, p2=white?
    option2 = check_color_constraint(p1, 'B') and check_color_constraint(p2, 'W')
    
    return option1 or option2