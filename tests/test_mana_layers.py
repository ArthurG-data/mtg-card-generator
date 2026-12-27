import numpy as np
import pytest

from models.mana_layers import METHODS, SUPPORT, example, forecast, matched, score


def creature(year, text="", keywords=(), cost="{1}{G}", pt=(2, 2)):
    p = {"release": f"{year}-01-01", "family": "expansion"}
    c = {
        "code": str(year),
        "name": text or "Vanilla",
        "cost": cost,
        "mv": int(cost[1]) + 1,
        "kw": keywords,
        "rarity": "common",
        "power": pt[0],
        "toughness": pt[1],
        "text": text,
        "front": ["Creature"],
        "layout": "normal",
        "supers": [],
        "reprint": False,
    }
    return example(p, c)


def test_partition_and_observed_generic_mana_differences():
    a = creature(2011)
    b = creature(2013, "Flying", ["Flying"], "{2}{G}")
    c = creature(
        2013, "Flying\nWhen this creature enters, draw a card.", ["Flying"], "{3}{G}"
    )
    d = creature(2014, "Flying", ["Flying"], "{2}{U}")
    assert [r["stage"] for r in (a, b, c, d)] == [0, 1, 2, 1]
    m = matched([a, b, c, d])["flying"]
    assert m["groups"] == 1 and m["difference"] == 1 and m["matched"] == 1
    assert matched([a, d])["flying"]["difference"] is None


def test_fixed_starting_counters_count_once_and_cannot_wait_for_a_trigger():
    x = creature(2011, "This creature enters with two +1/+1 counters on it.", pt=(0, 0))
    assert x["pt"] == (2, 2) and x["stage"] == 2
    assert (
        creature(
            2011,
            "When this creature enters, put a +1/+1 counter on this creature.",
            pt=(0, 0),
        )
        is None
    )


def test_ranked_score_is_zero_at_truth_and_one_for_a_one_step_miss():
    p = np.eye(len(SUPPORT))[[1, 2]]
    assert np.allclose(score(p, np.array([2, 2]))[:, 0], [0, 1])


@pytest.mark.parametrize(
    "method", ["neighbors", "gaussian", "student", "poisson", "ordinal"]
)
def test_frozen_stages_distributions_and_no_future_label_leakage(method):
    assert method in METHODS
    base = [
        creature(2011 + i, "", (), "{" + str(i) + "}{G}", (i + 1, i + 1))
        for i in range(5)
    ]
    simple = [creature(2012, "Flying", ["Flying"], "{2}{G}")]
    other = [creature(2013, "When this creature enters, draw a card.", (), "{3}{G}")]
    test = [
        creature(2021),
        creature(2021, "Flying", ["Flying"]),
        creature(2021, "Flying\nWhen this creature enters, draw a card.", ["Flying"]),
    ]
    test[-1]["pips"] = "GG"
    result = forecast(method, base + simple + other, test)
    assert result.shape == (3, 3, len(SUPPORT))
    assert (result >= -1e-12).all() and np.allclose(result.sum(axis=-1), 1)
    assert np.allclose(result[:, 2, 0], 0)
    assert np.allclose(result[0, 0], result[2, 0])
    assert np.allclose(result[1, 1], result[2, 1])
    assert np.allclose(result[0, 0], result[0, 1])
    changed = [dict(r, mv=9) for r in test]
    assert np.allclose(result, forecast(method, base + simple + other, changed))
    altered = forecast(method, base + simple + [dict(other[0], mv=8)], test)
    assert np.allclose(result[:2], altered[:2])


def test_draw_comparison_requires_the_same_preexisting_keyword():
    vanilla = creature(2012)
    flying = creature(2013, "Flying", ["Flying"], "{2}{G}")
    draw = creature(
        2014, "Flying\nWhen this creature enters, draw a card.", ["Flying"], "{3}{G}"
    )
    assert matched([vanilla, draw], add_draw=True)["flying"]["difference"] is None
    assert matched([vanilla, flying, draw], add_draw=True)["flying"]["difference"] == 1


def test_earlier_stages_and_set_resampling():
    from scripts.audit_mana_layers import comparison, paired_interval

    test = [
        creature(2013),
        creature(2021, "Flying", ["Flying"]),
        creature(2024, "Flying\nWhen this creature enters, draw a card.", ["Flying"]),
    ]
    right = np.eye(len(SUPPORT))[[1, 1, 1]]
    wrong = np.eye(len(SUPPORT))[[2, 2, 2]]
    report = comparison(test, {"model": (np.array([wrong, wrong, right]), [])})
    assert report["all"]["all"]["cards"] == 3
    assert report["2024"]["other"]["cards"] == 1
    assert report["all"]["other"]["models"]["model"]["added_rules_change_90"] == [
        -1,
        -1,
    ]
    assert paired_interval(["one", "one", "two"], np.array([1, -1, 0])) == [0, 0]
