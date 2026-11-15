from typing import List, Tuple

from backend.engine.Player import Player
from backend.engine.Pairing import Pairing
from backend.engine.check_color_constraint import check_color_constraint
from backend.engine.get_initial_color import get_initial_color

# Strength of a colour preference, FIDE C.04.3 Art. 1.7.
NO_PREFERENCE = 0
MILD = 1
STRONG = 2
ABSOLUTE = 3


def _played_colours(player: Player) -> List[str]:
    """Colours of games actually played (byes/unplayed rounds have no colour, Art. 1.5)."""
    return [c for c in player.colors if c in ("W", "B")]


def _colour_difference(player: Player) -> int:
    """Art. 1.6: games played with White minus games played with Black."""
    played = _played_colours(player)
    return played.count("W") - played.count("B")


def _colour_preference(player: Player) -> Tuple[str | None, int]:
    """Art. 1.7: (preferred colour, strength).

    - Absolute (1.7.1): colour difference > +1 (Black) / < -1 (White), or
      the same colour in the two latest rounds played (the other colour).
      If both conditions point to different colours, the two-in-a-row rule
      wins, because a third consecutive colour is forbidden outright
      (check_color_constraint).
    - Strong (1.7.2): colour difference +1 (Black) / -1 (White).
    - Mild (1.7.3): colour difference 0, alternate from the last game played.
    - None (1.7.4): no games played yet.
    """
    played = _played_colours(player)
    if not played:
        return (None, NO_PREFERENCE)

    difference = _colour_difference(player)
    last_colour, streak = player.color_streak()

    if streak >= 2:
        return ("B" if last_colour == "W" else "W", ABSOLUTE)
    if difference > 1:
        return ("B", ABSOLUTE)
    if difference < -1:
        return ("W", ABSOLUTE)
    if difference == 1:
        return ("B", STRONG)
    if difference == -1:
        return ("W", STRONG)
    return ("B" if played[-1] == "W" else "W", MILD)


def _with_colour(player: Player, colour: str, other: Player) -> Pairing:
    """Pairing in which `player` gets `colour`."""
    if colour == "W":
        return Pairing(white=player, black=other)
    return Pairing(white=other, black=player)


def assign_colors_to_pair(p1: Player, p2: Player) -> Pairing:
    """
    Assign colours to a pair, following FIDE C.04.3 Art. 5.2.

    Absolute colour constraints come first: if only one assignment is legal
    for check_color_constraint (no third consecutive colour), it is used.
    Otherwise, with descending priority (Art. 5.2):

    5.2.1 Grant both colour preferences (a player without a preference
          is always satisfied).
    5.2.2 Grant the stronger colour preference (Art. 1.7); if both are
          absolute, grant the wider colour difference (Art. 1.6).
    5.2.3 Alternate the colours to the most recent round in which one
          player had White and the other Black.
    5.2.4 Grant the colour preference of the higher-ranked player
          (Art. 1.2: higher score, then lower TPN).
    5.2.5 If the higher-ranked player has an odd TPN give them the
          initial colour, otherwise the opposite colour.

    Args:
        p1, p2: The two players to pair

    Returns:
        Pairing with colors assigned
    """
    # Absolute constraints implemented by the engine (C3 subset, see N1).
    p1_can_white = check_color_constraint(p1, 'W')
    p1_can_black = check_color_constraint(p1, 'B')
    p2_can_white = check_color_constraint(p2, 'W')
    p2_can_black = check_color_constraint(p2, 'B')

    if p1_can_white and p2_can_black and not (p1_can_black and p2_can_white):
        return Pairing(white=p1, black=p2)
    if p1_can_black and p2_can_white and not (p1_can_white and p2_can_black):
        return Pairing(white=p2, black=p1)

    colour1, strength1 = _colour_preference(p1)
    colour2, strength2 = _colour_preference(p2)

    # 5.2.1 Grant both colour preferences.
    if colour1 is not None and colour2 is not None and colour1 != colour2:
        return _with_colour(p1, colour1, p2)
    if colour1 is not None and colour2 is None:
        return _with_colour(p1, colour1, p2)
    if colour2 is not None and colour1 is None:
        return _with_colour(p2, colour2, p1)

    # From here on, both prefer the same colour, or neither has a preference.
    if colour1 is not None:
        # 5.2.2 Grant the stronger colour preference.
        if strength1 > strength2:
            return _with_colour(p1, colour1, p2)
        if strength2 > strength1:
            return _with_colour(p2, colour2, p1)
        if strength1 == ABSOLUTE:
            width1 = abs(_colour_difference(p1))
            width2 = abs(_colour_difference(p2))
            if width1 > width2:
                return _with_colour(p1, colour1, p2)
            if width2 > width1:
                return _with_colour(p2, colour2, p1)

    # 5.2.3 Alternate to the most recent round with differing colours.
    # Colour lists are per round (byes/late-entry padding included), so
    # aligning them from the end compares the same rounds.
    for colour_a, colour_b in zip(reversed(p1.colors), reversed(p2.colors)):
        if {colour_a, colour_b} == {"W", "B"}:
            new_colour_for_p1 = "B" if colour_a == "W" else "W"
            return _with_colour(p1, new_colour_for_p1, p2)

    # Ranking per Art. 1.2.
    if (-p1.score, p1.tpn) <= (-p2.score, p2.tpn):
        higher, lower = p1, p2
        higher_colour = colour1
    else:
        higher, lower = p2, p1
        higher_colour = colour2

    # 5.2.4 Grant the colour preference of the higher-ranked player.
    if higher_colour is not None:
        return _with_colour(higher, higher_colour, lower)

    # 5.2.5 Odd TPN -> initial colour, even TPN -> the opposite.
    # The initial colour is drawn in round 1 (Art. 5.1). It isn't saved
    # with the tournament yet; if unknown, behave as before (Black).
    initial_colour = get_initial_color() or "B"
    opposite_colour = "B" if initial_colour == "W" else "W"
    if higher.tpn % 2 == 1:
        return _with_colour(higher, initial_colour, lower)
    return _with_colour(higher, opposite_colour, lower)
