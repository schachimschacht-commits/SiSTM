"""build_scoregroups: static score groups, highest score first, TPN order inside."""
from backend.engine.build_scoregroups import build_scoregroups
from tests.helpers import make_player


def test_empty_field() -> None:
    assert build_scoregroups([]) == {}


def test_groups_by_score_descending_with_tpn_order() -> None:
    players = [
        make_player("low", score=0.0, tpn=2),
        make_player("top_b", score=2.0, tpn=5),
        make_player("mid", score=1.5, tpn=3),
        make_player("top_a", score=2.0, tpn=1),
        make_player("low2", score=0.0, tpn=1),
    ]
    groups = build_scoregroups(players)

    assert list(groups.keys()) == [2.0, 1.5, 0.0]
    assert [p.name for p in groups[2.0]] == ["top_a", "top_b"]
    assert [p.name for p in groups[1.5]] == ["mid"]
    assert [p.name for p in groups[0.0]] == ["low2", "low"]


def test_int_and_float_scores_share_a_group() -> None:
    # Saved tournaments mix 1 and 1.0; they must not form separate groups.
    players = [make_player("a", score=1, tpn=2), make_player("b", score=1.0, tpn=1)]
    groups = build_scoregroups(players)
    assert len(groups) == 1
    assert [p.name for p in groups[1.0]] == ["b", "a"]


def test_every_player_lands_in_exactly_one_group() -> None:
    players = [make_player(f"P{i}", score=(i % 4) * 0.5, tpn=i + 1) for i in range(11)]
    groups = build_scoregroups(players)
    grouped = []
    for members in groups.values():
        grouped.extend(p.name for p in members)
    assert sorted(grouped) == sorted(p.name for p in players)


def test_does_not_reorder_or_mutate_the_input() -> None:
    players = [make_player("b", score=0, tpn=2), make_player("a", score=1, tpn=1)]
    build_scoregroups(players)
    assert [p.name for p in players] == ["b", "a"]
    assert [p.score for p in players] == [0, 1]
