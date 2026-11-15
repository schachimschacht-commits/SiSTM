"""Absolute criteria: no rematches, no third consecutive color.

These must never be violated by any candidate pairing (CLAUDE.md,
"Domain rules"; FIDE C.04.3 absolute criteria).
"""
import pytest

from backend.engine.can_assign_colors import can_assign_colors
from backend.engine.check_color_constraint import check_color_constraint
from backend.engine.check_no_rematch import check_no_rematch
from backend.engine.is_pairable import is_pairable
from backend.engine.satisfies_absolute_criteria import satisfies_absolute_criteria
from tests.helpers import make_player


# --- no rematch -------------------------------------------------------------

def test_no_rematch_allows_new_opponents() -> None:
    a = make_player("A", opponents=["C"])
    b = make_player("B", opponents=["D"])
    assert check_no_rematch(a, b)


def test_no_rematch_rejects_previous_opponents_in_both_directions() -> None:
    a = make_player("A", opponents=["B"])
    b = make_player("B", opponents=["A"])
    assert not check_no_rematch(a, b)
    assert not check_no_rematch(b, a)


def test_bye_entry_is_not_an_opponent() -> None:
    a = make_player("A", opponents=["bye"])
    b = make_player("B", opponents=["bye"])
    assert check_no_rematch(a, b)


def test_satisfies_absolute_criteria_rejects_any_rematch_in_candidate() -> None:
    a = make_player("A", opponents=["B"])
    b = make_player("B", opponents=["A"])
    c = make_player("C")
    d = make_player("D")
    assert satisfies_absolute_criteria([(a, c), (b, d)])
    assert not satisfies_absolute_criteria([(a, b), (c, d)])


# --- color constraint ---------------------------------------------------------

@pytest.mark.parametrize("colors", [[], ["W"], ["B"], ["W", "B"], ["B", "W"], ["W", "W", "B"]])
@pytest.mark.parametrize("proposed", ["W", "B"])
def test_any_color_allowed_without_two_in_a_row(colors, proposed) -> None:
    assert check_color_constraint(make_player("A", colors=colors), proposed)


@pytest.mark.parametrize("colors, forbidden", [
    (["W", "W"], "W"),
    (["B", "B"], "B"),
    (["B", "W", "W"], "W"),
    (["W", "W", "W"], "W"),          # streak >= 2 still forbids the same color
    (["W", "bye", "W"], "W"),        # a bye does not break a color streak
    (["B", "B", "bye"], "B"),        # nor does a trailing bye
])
def test_third_same_color_is_forbidden(colors, forbidden) -> None:
    player = make_player("A", colors=colors)
    other = "B" if forbidden == "W" else "W"
    assert not check_color_constraint(player, forbidden)
    assert check_color_constraint(player, other)


@pytest.mark.parametrize("colors, forbidden", [
    (["W", "W", "B", "W"], "W"),          # CD +2, last two differ
    (["B", "B", "W", "B"], "B"),          # CD -2, last two differ
    (["W", "bye", "W", "B", "W"], "W"),   # byes have no colour (Art. 1.5)
])
def test_colour_difference_beyond_one_is_absolute(colors, forbidden) -> None:
    # C3 / Art. 1.7.1: |colour difference| > 1 is an absolute preference.
    player = make_player("A", colors=colors)
    other = "B" if forbidden == "W" else "W"
    assert not check_color_constraint(player, forbidden)
    assert check_color_constraint(player, other)


@pytest.mark.parametrize("colors", [["W", "B", "W"], ["B", "W", "B"], ["W", "B", "B", "W"]])
def test_colour_difference_of_one_or_zero_is_not_absolute(colors) -> None:
    player = make_player("A", colors=colors)
    assert check_color_constraint(player, "W")
    assert check_color_constraint(player, "B")


def test_only_byes_means_no_color_history() -> None:
    player = make_player("A", colors=["bye", "bye"])
    assert check_color_constraint(player, "W")
    assert check_color_constraint(player, "B")


# Regression (v1.2 fix): color_streak used to double-count the last real
# color when the history ended in 'bye', so ['W','B','bye'] was treated as
# two Blacks in a row and Black was wrongly forbidden.
@pytest.mark.parametrize("colors, allowed", [
    (["W", "B", "bye"], "B"),
    (["W", "bye"], "W"),
])
def test_single_color_before_trailing_bye_is_not_a_streak(colors, allowed) -> None:
    player = make_player("A", colors=colors)
    assert player.color_streak() == (colors[-2], 1)
    assert check_color_constraint(player, allowed)


@pytest.mark.parametrize("colors, expected", [
    ([], ("", 0)),
    (["bye"], ("", 0)),
    (["bye", "bye"], ("", 0)),               # late entrant, no game yet
    (["W"], ("W", 1)),
    (["B", "W", "W"], ("W", 2)),
    (["W", "bye", "W"], ("W", 2)),           # unplayed rounds are skipped
    (["bye", "B", "bye", "B", "bye"], ("B", 2)),
    (["W", "W", "W", "B"], ("B", 1)),
])
def test_color_streak_counts_played_games_only(colors, expected) -> None:
    assert make_player("A", colors=colors).color_streak() == expected


def test_can_assign_colors_when_streaks_are_opposite() -> None:
    must_get_black = make_player("A", colors=["W", "W"])
    must_get_white = make_player("B", colors=["B", "B"])
    assert can_assign_colors(must_get_black, must_get_white)
    assert can_assign_colors(must_get_white, must_get_black)


def test_cannot_assign_colors_when_both_need_the_same_color() -> None:
    a = make_player("A", colors=["W", "W"])
    b = make_player("B", colors=["B", "W", "W"])
    assert not can_assign_colors(a, b)


# --- is_pairable (used by the C4 completion check) ----------------------------

def test_is_pairable_empty_and_odd() -> None:
    assert is_pairable([])
    assert not is_pairable([make_player("A")])


def test_is_pairable_finds_the_only_legal_matching() -> None:
    # A-B and C-D already played; A-C/B-D remains legal.
    a = make_player("A", opponents=["B"])
    b = make_player("B", opponents=["A"])
    c = make_player("C", opponents=["D"])
    d = make_player("D", opponents=["C"])
    assert is_pairable([a, b, c, d])


def test_is_pairable_respects_rematches_and_colors() -> None:
    # A may only meet C (already played B and D), but both A and C must have White.
    a = make_player("A", opponents=["B", "D"], colors=["B", "B"])
    b = make_player("B", opponents=["A"])
    c = make_player("C", colors=["B", "B"])
    d = make_player("D", opponents=["A"])
    assert not is_pairable([a, b, c, d])
