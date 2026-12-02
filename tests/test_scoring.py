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
