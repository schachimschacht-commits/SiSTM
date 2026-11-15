
from backend.engine.Player import Player

def check_color_constraint(player: Player, proposed_color: str) -> bool:
    """
    Absolute Criterion: Check if player can receive proposed color.

    FIDE C.04.3 C3 (Art. 2.1.3): non-topscorers with the same absolute
    colour preference shall not meet. A player has an absolute colour
    preference (Art. 1.7.1) when
    - they had the same colour in the two latest rounds they played, or
    - their colour difference (Art. 1.6, Whites minus Blacks) is greater
      than +1 (preference for Black) or less than -1 (preference for White).
    Since a player with an absolute preference always gets it against a
    player without one (Art. 5.2.2), C3 is enforced here as "never give a
    player the colour opposite to their absolute preference".

    Not implemented: the topscorer exemption for the final round
    (Art. 1.8), so the engine is stricter than FIDE there
    (docs/FIDE_DEVIATIONS.md, N1).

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

    # Colour difference beyond +-1 is also an absolute preference.
    played_white = player.colors.count('W')
    played_black = player.colors.count('B')
    colour_difference = played_white - played_black
    if colour_difference > 1:
        return proposed_color == 'B'
    if colour_difference < -1:
        return proposed_color == 'W'

    # Otherwise any color is acceptable (preference is handled in quality criteria)
    return True
