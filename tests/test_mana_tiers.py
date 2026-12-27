import numpy as np
import pytest

from scripts.audit_mana_tiers import breadth, contrasts, forecast, profile


def row(mana, edition=0, extra=0):
    return {
        "set": str(edition),
        "year": 2000 + edition,
        "family": "expansion",
        "pips": "G",
        "rarity": "common",
        "frame": "Creature",
        "stage": 0,
        "mv": mana,
        "pt": (mana + extra, mana),
        "keys": [],
        "facts": {},
        "words": 0,
    }


def test_breadth_counts_effect_once_across_triggers_quantities_and_costs():
    r = row(6)
    r["keys"] = ["flying"]
    r["facts"] = {
        "keyword: cycling": 1,
        "amount: cycling": 2,
        "draw": 1,
        "once / draw": 1,
        "repeat / draw": 1,
        "amount: draw": 2,
        "enters: draw": 1,
        "pay mana": 1,
        "unread": 1,
    }
    assert breadth(r) == 3


def test_six_contrast_cancels_quadratic_and_separates_step_from_bump():
    v = contrasts()
    m = np.arange(1, 8)
    assert v["excess_gain"] @ (3 + m + m * m) == pytest.approx(0)
    assert v["excess_gain"] @ (m >= 6) == pytest.approx(1)
    assert v["midpoint"] @ (m == 6) == pytest.approx(1)
    assert v["five_to_six"] @ m == pytest.approx(1)


def test_fit_recovers_a_six_bonus_with_different_set_intercepts():
    rows = [
        row(m, s, extra=s + 2 * (m == 6))
        for s in range(4)
        for m in range(1, 8)
        for _ in range(s + 1 if m == 6 else 1)
    ]
    result = profile(rows, "adjusted")
    assert result["midpoint"]["estimate"] == pytest.approx(2)
    assert result["five_to_six"]["estimate"] == pytest.approx(4)
    assert result["excess_gain"]["estimate"] == pytest.approx(3)


@pytest.mark.parametrize("method", ["slots", "six", "step"])
def test_predictions_can_recover_step_or_bump_without_query_labels(method):
    train = [
        row(m, s, extra=2 * ((m >= 6) if method == "step" else m == 6))
        for s in range(10)
        for m in range(1, 8)
    ]
    test = [row(m, 10) for m in range(1, 8)]
    for r in test:
        del r["pt"]
    y = forecast(train, test, "adjusted", 2010)
    np.testing.assert_allclose(
        y[method], [2, 4, 6, 8, 10, 14, 16 if method == "step" else 14], atol=1e-7
    )
    assert y["quadratic"][5] < 14


def test_effect_prediction_cannot_see_test_rules_or_stats():
    train = [row(m, s) for s in range(4) for m in range(1, 8)]
    test = [row(6, 10)]
    original = forecast(train, test, "breadth", 2010)
    changed = forecast(
        train,
        [
            dict(
                test[0], keys=["flying"], facts={"once / draw": 1}, stage=2, pt=(20, 20)
            )
        ],
        "breadth",
        2010,
    )
    for k in original:
        np.testing.assert_allclose(original[k], changed[k])


def test_cycling_check_keeps_the_card_and_other_effects():
    from scripts.audit_mana_tiers import outcome

    rows = [
        dict(
            row(6),
            keys=["trample"],
            facts={"keyword: cycling": 1, "amount: cycling": 2},
        ),
        dict(row(5), facts={"once / draw": 1}),
    ]
    assert outcome(rows, "breadth").tolist() == [2, 1]
    assert outcome(rows, "without_cycling").tolist() == [1, 1]


def test_no_training_on_future_sets():
    with pytest.raises(ValueError, match="cutoff"):
        forecast([row(1, 10)], [row(2, 11)], "body", 2010)
