"""assign_colors_to_pair: colour allocation for an already-chosen pair.

Absolute colour constraints always win; among legal assignments the
FIDE colour allocation rules grant both preferences if possible, else
the stronger one.
"""
import pytest

from backend.engine.assign_colors_to_pair import assign_colors_to_pair
from tests.helpers import make_player


def _colors(pairing) -> dict:
    return {pairing.white.name: "W", pairing.black.name: "B"}


def test_absolute_constraint_overrides_everything() -> None:
    must_black = make_player("must_black", tpn=1, colors=["B", "W", "W"])
    other = make_player("other", tpn=2, colors=["B", "W", "W", "B"])
    assert _colors(assign_colors_to_pair(must_black, other))["must_black"] == "B"
    assert _colors(assign_colors_to_pair(other, must_black))["must_black"] == "B"


def test_both_preferences_granted_when_compatible() -> None:
    wants_white = make_player("wants_white", tpn=1, colors=["B"])
    wants_black = make_player("wants_black", tpn=2, colors=["W"])
    assert _colors(assign_colors_to_pair(wants_white, wants_black)) == {"wants_white": "W", "wants_black": "B"}
    assert _colors(assign_colors_to_pair(wants_black, wants_white)) == {"wants_white": "W", "wants_black": "B"}


def test_player_coming_off_a_bye_keeps_full_colour_choice() -> None:
    # Regression for the v1.2 color_streak fix: ['W','bye'] is one White,
    # not two, so White is still legal for this player.
    after_bye = make_player("after_bye", tpn=1, colors=["W", "bye"])
    must_black = make_player("must_black", tpn=2, colors=["W", "W"])
    assert _colors(assign_colors_to_pair(after_bye, must_black)) == {"after_bye": "W", "must_black": "B"}


@pytest.mark.xfail(strict=True, reason=(
    "Known bug (NEXT_STEPS.md P1-1, FIDE_DEVIATIONS N5): when only one player has a due "
    "colour (colour difference != 0) and the other has none, neither due-colour "
    "branch matches and the decision falls through to the lower-TPN player's "
    "alternation, overriding the other player's preference."
))
def test_only_preference_present_is_granted() -> None:
    mild = make_player("mild", tpn=1, colors=["B", "W"])              # difference 0
    wants_black = make_player("wants_black", tpn=2, colors=["W", "B", "W"])  # one White too many
    assert _colors(assign_colors_to_pair(mild, wants_black))["wants_black"] == "B"
