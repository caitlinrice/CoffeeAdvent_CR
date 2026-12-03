import numpy as np
import pytest

import scoring
from tests.conftest import fake_embedding


def sim(a, b):
    return scoring.similarity_matrix([fake_embedding(x) for x in a], [fake_embedding(x) for x in b])


def test_identical_lists_score_one():
    s = sim(["cherry", "cocoa", "jasmine"], ["jasmine", "cherry", "cocoa"])
    assert scoring.score(s, "soft_f1") == pytest.approx(1.0)
    assert scoring.score(s, "mean_iou") == pytest.approx(1.0)


def test_no_matches_score_zero():
    s = sim(["cherry"], ["tobacco"])
    assert scoring.score(s, "soft_f1") == 0.0
    assert scoring.score(s, "mean_iou") == 0.0


def test_padding_lowers_soft_f1():
    exact = scoring.score(sim(["cherry"], ["cherry"]), "soft_f1")
    padded = scoring.score(sim(["cherry", "tar", "gasoline", "socks"], ["cherry"]), "soft_f1")
    assert padded < exact


def test_missing_reference_notes_lowers_soft_f1():
    full = scoring.score(sim(["cherry", "cocoa"], ["cherry", "cocoa"]), "soft_f1")
    partial = scoring.score(sim(["cherry"], ["cherry", "cocoa"]), "soft_f1")
    assert partial < full


def test_current_rule_matches_legacy_formula():
    s = np.array([[0.9, 0.1], [0.2, 0.3], [0.05, 0.6]])
    # Hungarian picks 0.9 + 0.6; two matches above 0.5 -> IoU (2+1) / (3+2+2-(2+1))
    expected = (0.9 + 0.6) * 3 / 4
    assert scoring.score(s, "current") == pytest.approx(expected)


def test_soft_f2_weights_coverage_over_precision():
    # Onyx has 4 notes. One exact hit with nothing extra vs two exact hits plus six misses.
    ref = ["apple", "butterscotch", "cherry", "vanilla"]
    one = sim(["apple"], ref)
    two_padded = sim(["apple", "cherry", "nutty", "spices", "watermelon", "pineapple", "citrus", "acid"], ref)
    assert scoring.score(one, "soft_f1") > scoring.score(two_padded, "soft_f1")
    assert scoring.score(two_padded, "soft_f2") > scoring.score(one, "soft_f2")
    assert scoring.score(sim(ref, ref), "soft_f2") == pytest.approx(1.0)
    assert scoring.score(two_padded, "soft_f2") == pytest.approx(5 * 2 / (4 * 4 + 8))


@pytest.mark.parametrize("rule", ["mean_iou", "soft_f1", "soft_f2"])
def test_bounded_rules_stay_in_unit_interval(rule):
    rng = np.random.default_rng(0)
    for _ in range(200):
        s = rng.uniform(-0.2, 1.0, size=(rng.integers(1, 9), rng.integers(1, 9)))
        assert 0.0 <= scoring.score(s, rule) <= 1.0


def test_empty_lists():
    assert scoring.score(np.zeros((0, 3)), "soft_f1") == 0.0


def test_unknown_rule():
    with pytest.raises(ValueError):
        scoring.score(np.ones((1, 1)), "vibes")


def test_pick_winner_and_tiebreak():
    assert scoring.pick_winner({"Caitlin": (0.4, 0.9), "Shervin": (0.2, 0.95)}) == "Caitlin"
    assert scoring.pick_winner({"Caitlin": (0.0, 0.41), "Shervin": (0.0, 0.47)}) == "Shervin"
    assert scoring.pick_winner({"Caitlin": (0.0, 0.4), "Shervin": (0.0, 0.4)}) == "tie"
    assert scoring.pick_winner({}) is None


def test_score_credits_uses_grades_and_prefers_closer_pairs():
    import numpy as np
    credit = np.array([[1.0, 0.5], [0.5, 0.0]])
    sim = np.array([[0.9, 0.2], [0.3, 0.1]])
    s, tiebreak, pairing = scoring.score_credits(credit, sim, "soft_f2")
    # pairing (0,0)=1 + (1,1)=0 beats (0,1)=0.5 + (1,0)=0.5 only on closeness; credits tie at 1.0
    assert sorted((i, j) for i, j, _, _ in pairing) == [(0, 0), (1, 1)]
    total = 1.0
    p, r = total / 2, total / 2
    assert s == pytest.approx(5 * p * r / (4 * p + r))
    assert tiebreak == pytest.approx(0.9)


def test_score_credits_no_match_falls_back_to_closest_note():
    import numpy as np
    s, tiebreak, _ = scoring.score_credits(np.zeros((2, 2)), np.array([[0.4, 0.7], [0.1, 0.2]]), "soft_f2")
    assert s == 0.0 and tiebreak == pytest.approx(0.7)


def test_judge_grade_identical_text_is_same_and_missing_ids_are_unrelated(monkeypatch):
    import judge
    monkeypatch.setattr(judge.api_cache, "cached",
                        lambda kind, key, compute: {"grades": [{"id": "t1o0", "grade": "family"}]})
    m = judge.grade(["Juicy", "raspberry", "cherry tomato"], ["juicy", "cherry"])
    assert m == [[1.0, 0.0], [0.5, 0.0], [0.0, 0.0]]
