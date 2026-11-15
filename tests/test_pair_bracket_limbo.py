"""Limbo handling in pair_bracket (FIDE C.04.3 Art. 3.1.3, 3.2.2, 3.2.4, 3.3.4).

When more moved-down players (MDPs) arrive than there are residents, only
as many MDPs as residents can be paired; the lowest-ranked rest are in the
Limbo and float down again. This used to raise "Big Problem, not pairable".
"""
from backend.engine.Bracket import Bracket
from backend.engine.pair_bracket import pair_bracket
from tests.helpers import make_player


def _bracket_with_mdps(n_residents: int, n_mdps: int) -> Bracket:
    residents = [make_player(f"R{i}", score=1.0, tpn=10 + i, colors=["W" if i % 2 else "B"])
                 for i in range(n_residents)]
    bracket = Bracket(residents, 1.0)
    for i in range(n_mdps):
        bracket.add_downfloater(make_player(f"D{i}", score=2.0, tpn=1 + i, colors=["B" if i % 2 else "W"]))
    return bracket


def test_excess_mdps_go_to_limbo_lowest_ranked_first() -> None:
    bracket = _bracket_with_mdps(n_residents=2, n_mdps=4)
    pairings, downfloaters, _ = pair_bracket(bracket)

    assert sorted(p.name for p in downfloaters) == ["D2", "D3"]
    paired = sorted(name for pr in pairings for name in (pr.white.name, pr.black.name))
    assert paired == ["D0", "D1", "R0", "R1"]
    for pr in pairings:
        names = {pr.white.name[0], pr.black.name[0]}
        assert names == {"D", "R"}        # each MDP is paired with a resident


def test_limbo_ranking_uses_score_before_tpn() -> None:
    # Even bracket: 1 resident + 3 MDPs -> one MDP is paired, two are in Limbo.
    # By TPN alone "low_tpn" would stay; by Art. 1.2 ranking the 3.0 player does.
    bracket = Bracket([make_player("R0", score=1.0, tpn=10)], 1.0)
    bracket.add_downfloater(make_player("high_score", score=3.0, tpn=5))
    bracket.add_downfloater(make_player("low_tpn", score=2.0, tpn=1))
    bracket.add_downfloater(make_player("third", score=2.0, tpn=3))
    pairings, downfloaters, _ = pair_bracket(bracket)
    assert sorted(p.name for p in downfloaters) == ["low_tpn", "third"]
    assert {pairings[0].white.name, pairings[0].black.name} == {"R0", "high_score"}


def test_no_limbo_when_residents_suffice() -> None:
    bracket = _bracket_with_mdps(n_residents=4, n_mdps=2)
    pairings, downfloaters, _ = pair_bracket(bracket)
    assert downfloaters == []
    assert len(pairings) == 3


def test_all_mdps_float_when_there_are_no_residents() -> None:
    bracket = _bracket_with_mdps(n_residents=0, n_mdps=2)
    pairings, downfloaters, _ = pair_bracket(bracket)
    assert pairings == []
    assert sorted(p.name for p in downfloaters) == ["D0", "D1"]
