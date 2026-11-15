"""assign_colors_to_pair: colour allocation for an already-chosen pair.

FIDE C.04.3 Art. 5.2, after the engine's absolute colour constraints:
5.2.1 both preferences, 5.2.2 stronger preference (wider colour difference
if both absolute), 5.2.3 alternate to the last round with differing
colours, 5.2.4 higher-ranked player's preference, 5.2.5 TPN parity and
initial colour.
"""
import pytest

from backend.engine import config
from backend.engine.assign_colors_to_pair import assign_colors_to_pair
from tests.helpers import make_player


def _colors(pairing) -> dict:
    return {pairing.white.name: "W", pairing.black.name: "B"}


def _both_orders(a, b) -> dict:
    """Allocation must not depend on argument order."""
    first = _colors(assign_colors_to_pair(a, b))
    second = _colors(assign_colors_to_pair(b, a))
    assert first == second
    return first


def test_absolute_constraint_overrides_everything() -> None:
    must_black = make_player("must_black", tpn=1, colors=["B", "W", "W"])
    other = make_player("other", tpn=2, colors=["B", "W", "W", "B"])
    assert _both_orders(must_black, other)["must_black"] == "B"


# --- 5.2.1 -------------------------------------------------------------------

def test_521_both_preferences_granted_when_compatible() -> None:
    wants_white = make_player("wants_white", tpn=1, colors=["B"])
    wants_black = make_player("wants_black", tpn=2, colors=["W"])
    assert _both_orders(wants_white, wants_black) == {"wants_white": "W", "wants_black": "B"}


def test_521_only_preference_present_is_granted() -> None:
    # Regression for the v1.2 bug: the lone preference used to be overridden
    # by the lower-TPN player's alternation.
    no_games = make_player("no_games", tpn=1, colors=["bye"])
    wants_black = make_player("wants_black", tpn=2, colors=["W", "B", "W"])
    assert _both_orders(no_games, wants_black)["wants_black"] == "B"


def test_521_mild_and_strong_compatible_preferences() -> None:
    mild_wants_white = make_player("mild", tpn=1, colors=["W", "B"])          # CD 0, last B
    strong_wants_black = make_player("strong", tpn=2, colors=["W", "B", "W"])  # CD +1
    assert _both_orders(mild_wants_white, strong_wants_black) == {"mild": "W", "strong": "B"}


# --- 5.2.2 -------------------------------------------------------------------

def test_522_strong_beats_mild() -> None:
    # Both want Black: 'strong' (CD +1) beats 'mild' (CD 0, last game White).
    mild = make_player("mild", tpn=1, colors=["B", "W"])
    strong = make_player("strong", tpn=2, colors=["W", "B", "W"])
    assert _both_orders(mild, strong) == {"strong": "B", "mild": "W"}


def test_522_absolute_beats_strong() -> None:
    # Two Whites in a row: absolute preference for Black. (Also enforced by
    # the hard constraint before Art. 5.2 is reached; the CD-based case
    # below exercises 5.2.2 itself.)
    absolute = make_player("absolute", tpn=2, colors=["B", "W", "W"])
    strong = make_player("strong", tpn=1, colors=["W"])                 # CD +1 -> B
    assert _both_orders(absolute, strong) == {"absolute": "B", "strong": "W"}


def test_522_absolute_by_colour_difference() -> None:
    # W W B W: CD +2 is an absolute preference for Black (Art. 1.7.1),
    # even though the last two games differ.
    cd_two = make_player("cd_two", tpn=2, colors=["W", "W", "B", "W"])
    strong = make_player("strong", tpn=1, colors=["B", "W", "W", "B", "W"])  # CD +1
    assert _both_orders(cd_two, strong) == {"cd_two": "B", "strong": "W"}


def test_522_both_absolute_wider_difference_wins() -> None:
    # Both absolute for Black; neither is forced by the two-in-a-row rule.
    wider = make_player("wider", tpn=2, colors=["W", "W", "B", "W", "W", "B", "W"])   # CD +3
    narrow = make_player("narrow", tpn=1, colors=["W", "W", "B", "W"])                # CD +2
    assert _both_orders(wider, narrow) == {"wider": "B", "narrow": "W"}


# --- 5.2.3 -------------------------------------------------------------------

def test_523_alternate_to_most_recent_differing_round() -> None:
    # Same mild preference (both last played W, CD 0); the most recent round
    # where they differed: a had B, b had W -> now a gets W, b gets B.
    a = make_player("a", tpn=1, colors=["W", "B", "B", "W"])
    b = make_player("b", tpn=2, colors=["B", "W", "B", "W"])
    assert _both_orders(a, b) == {"a": "W", "b": "B"}


def test_523_skips_rounds_without_a_game() -> None:
    a = make_player("a", tpn=1, colors=["B", "W", "bye"])
    b = make_player("b", tpn=2, colors=["W", "bye", "W"])
    # Round 3: a had no game. Round 2: b had no game. Round 1: a B, b W.
    assert _both_orders(a, b) == {"a": "W", "b": "B"}


# --- 5.2.4 -------------------------------------------------------------------

def test_524_higher_ranked_preference_when_histories_never_differ() -> None:
    # Identical histories -> no differing round; equal mild preference for B.
    # 5.2.5 would give 'higher' (odd TPN) the initial colour White instead.
    config.initial_color = "W"
    higher = make_player("higher", score=2.0, tpn=5, colors=["B", "W"])
    lower = make_player("lower", score=1.0, tpn=1, colors=["B", "W"])
    assert _both_orders(higher, lower) == {"higher": "B", "lower": "W"}


# --- 5.2.5 -------------------------------------------------------------------

@pytest.mark.parametrize("initial, odd_gets", [("W", "W"), ("B", "B")])
def test_525_round_one_tpn_parity(initial: str, odd_gets: str) -> None:
    config.initial_color = initial
    odd = make_player("odd", tpn=1)
    even = make_player("even", tpn=2)
    other = "B" if odd_gets == "W" else "W"
    assert _both_orders(odd, even) == {"odd": odd_gets, "even": other}
    even_higher = make_player("even_higher", tpn=2)
    odd_lower = make_player("odd_lower", tpn=3)
    assert _both_orders(even_higher, odd_lower) == {"even_higher": other, "odd_lower": odd_gets}


def test_525_unknown_initial_colour_behaves_as_black() -> None:
    config.initial_color = None
    odd = make_player("odd", tpn=1)
    even = make_player("even", tpn=2)
    assert _both_orders(odd, even) == {"odd": "B", "even": "W"}


def test_player_coming_off_a_bye_keeps_full_colour_choice() -> None:
    # ['W','bye'] is one White (strong preference for Black), not two.
    after_bye = make_player("after_bye", tpn=1, colors=["W", "bye"])
    must_black = make_player("must_black", tpn=2, colors=["W", "W"])
    assert _both_orders(after_bye, must_black) == {"after_bye": "W", "must_black": "B"}
