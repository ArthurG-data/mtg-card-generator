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


def test_hybrid_freezes_the_vanilla_and_keyword_layers():
    train = [
        creature(2011 + i, "", (), "{" + str(i) + "}{G}", (i + 1, i + 1))
        for i in range(5)
    ]
    train.extend(
        [
            creature(2012, "Flying", ["Flying"], "{2}{G}"),
            creature(2013, "When this creature enters, draw a card.", (), "{3}{G}"),
        ]
    )
    test = [
        creature(2021),
        creature(2021, "Flying", ["Flying"]),
        creature(2021, "Flying\nWhen this creature enters, draw a card.", ["Flying"]),
    ]
    pred = forecast("hybrid", train, test)
    assert np.allclose(pred[0], forecast("student", train, test)[0])
    assert np.allclose(pred[1, :2], pred[2, :2])
    assert np.allclose(pred.sum(axis=2), 1) and pred.min() >= 0
    assert np.allclose(pred, forecast("hybrid", train, [dict(r, mv=8) for r in test]))
    changed = forecast("hybrid", train[:-1] + [dict(train[-1], mv=9)], test)
    assert np.allclose(pred[:2], changed[:2]) and not np.allclose(pred[2], changed[2])


def test_equal_price_and_era_switches_hold_everything_else_fixed():
    from models.mana_layers import features

    a = creature(2011, pt=(2, 3))
    b = creature(2021, pt=(3, 2))
    assert features(a, 0, "student", body="equal", era=False) == features(
        b, 0, "student", body="equal", era=False
    )
    assert features(a, 0, "student", body="split", era=False) != features(
        b, 0, "student", body="split", era=False
    )
    assert features(a, 0, "student", body="equal") != features(
        b, 0, "student", body="equal"
    )
    assert "era" not in features(a, 2, "neighbors", era=False)
    assert "power G" in features(a, 0, "student", body="color")
    assert "power G" not in features(a, 0, "student", body="split")


def test_green_matches_hold_both_stats_and_pip_count_fixed():
    from scripts.audit_mana_stats import direct

    cards = [
        creature(2001),
        creature(2001, cost="{2}{U}"),
        creature(2018, cost="{4}{R}"),
        creature(2001, cost="{1}{W}", pt=(3, 1)),
        dict(creature(2001), pips="WW"),
    ]
    m = direct(cards)
    assert m["all"]["groups"] == 1 and m["all"]["mean"] == -2
    assert m["near"]["groups"] == 1 and m["near"]["mean"] == -1
    assert direct(cards[1:])["all"]["mean"] is None


def test_color_estimates_recover_separate_synthetic_prices():
    from scripts.audit_mana_stats import prices

    rows = []
    for c in "WUBRG":
        for year in range(2000, 2006):
            for p in (1, 2, 3):
                for t in (1, 2, 3):
                    r = creature(year, cost="{1}{" + c + "}", pt=(p, t))
                    r["mv"] = 2 * p + t - (c == "G") + (year % 2)
                    rows.append(r)
    result = prices(rows)
    assert result["G"]["power"]["estimate"] == pytest.approx(2)
    assert result["G"]["toughness"]["estimate"] == pytest.approx(1)
    assert result["G"]["swap"]["estimate"] == pytest.approx(1)
    assert result["green_difference"]["body_2_2"]["estimate"] == pytest.approx(-1)
    assert result["green_difference"]["power"]["estimate"] == pytest.approx(0)


def test_observed_increments_do_not_mix_color_keyword_or_other_stat():
    from scripts.audit_mana_stats import increments

    rows = [
        creature(2011),
        creature(2015, cost="{2}{G}", pt=(3, 2)),
        creature(2019, cost="{1}{G}", pt=(2, 3)),
        creature(2011, "Flying", ["Flying"], cost="{3}{G}", pt=(3, 2)),
        creature(2011, cost="{1}{W}", pt=(3, 2)),
    ]
    observed = increments(rows)
    assert observed["all/G/power"] == {"mana": 1, "groups": 1}
    assert observed["near/G/power"] == observed["all/G/power"]
    assert observed["all/G/toughness"] == {"mana": 0, "groups": 1}
    assert "near/G/toughness" not in observed


def test_green_power_adjustment_only_changes_green_feature():
    from models.mana_layers import features

    for cost, pt, expected in [
        ("{1}{G}", (2, 2), 0),
        ("{1}{U}", (3, 2), 0),
        ("{1}{G}", (3, 2), 1),
    ]:
        r = creature(2021, cost=cost, pt=pt)
        x = features(r, 0, "student", body="green_power")
        assert x.pop("power G") == expected
        assert x == features(r, 0, "student")


def test_experimental_baseline_pins_the_year_aware_green_hybrid():
    from models.mana_layers import MANA_BASELINE

    rows = [
        creature(2011 + i, cost="{" + str(i) + "}{G}", pt=(i + 1, i + 1))
        for i in range(5)
    ]
    rows += [
        creature(2012, "Flying", ["Flying"]),
        creature(2013, "When this creature enters, draw a card."),
    ]
    test = [creature(2021, pt=(4, 2)), creature(2021, "Flying", ["Flying"])]
    assert MANA_BASELINE == "green_power_v1"
    np.testing.assert_allclose(
        forecast(MANA_BASELINE, rows, test),
        forecast("hybrid", rows, test, body="green_power", era=True),
    )
    with pytest.raises(ValueError, match="fixed"):
        forecast(MANA_BASELINE, rows, test, era=False)
    with pytest.raises(ValueError, match="fixed"):
        forecast(MANA_BASELINE, rows, test, body="equal")


def test_baseline_check_detects_score_and_sample_drift():
    from scripts.audit_mana_stats import check_baseline

    expected = {"all": {"cards": 2, "rps": 0.4, "mae": 0.5, "bias": -0.1}}
    check_baseline(expected, expected)
    for key in ("cards", "rps", "bias", "mae"):
        changed = {"all": {**expected["all"], key: 1}}
        with pytest.raises(ValueError, match="all"):
            check_baseline(changed, expected)
