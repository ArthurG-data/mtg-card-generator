import numpy as np
import pytest

from models.mana_layers import MANA_BASELINE, SUPPORT, forecast
from scripts.audit_recent_mana import estimate, split, summarize


def sample(year, stage, p=2, mv=3):
    return {
        "pt": (p, 2),
        "year": year,
        "set": str(year),
        "keys": ["flying"] if stage == 1 else [],
        "stage": stage,
        "mv": mv,
        "pips": "G",
        "frame": "Creature",
        "family": "expansion",
        "rarity": "common",
        "words": 0,
        "facts": {},
    }


def test_window_only_restricts_additional_rules():
    cards = [
        sample(y, k) for y in [2009, 2010, 2019, 2020, 2023, 2024] for k in range(3)
    ]
    before, after = split(cards, 2020, 2024, window=10)
    assert len(before) == 8 and all(r["year"] < 2020 for r in before)
    assert [r["stage"] for r in before if r["year"] == 2009] == [0, 1]
    assert {r["year"] for r in after} == {2020, 2023}


@pytest.mark.parametrize(
    "method",
    [
        "locked",
        "neighbors",
        "local_body",
        "local_body_green",
        "local_keyword",
        "recent_rules",
    ],
)
def test_frozen_earlier_stages_and_no_test_label_leakage(method):
    train = [
        sample(y, s, p, p + 1 + s)
        for y in [1999, 2019]
        for s in range(3)
        for p in range(1, 5)
    ]
    test = [sample(2020, s) for s in range(3)]
    pred = estimate(method, train, test)
    assert pred.shape == (3, 3, len(SUPPORT))
    assert np.allclose(pred.sum(axis=2), 1) and pred.min() >= 0
    assert np.allclose(pred, estimate(method, train, [dict(r, mv=9) for r in test]))
    baseline = forecast(MANA_BASELINE, train, test)
    if method in ("locked", "recent_rules"):
        np.testing.assert_allclose(pred, baseline)
    if method == "local_keyword":
        np.testing.assert_allclose(pred[0], baseline[0])
    if method == "local_body_green":
        np.testing.assert_allclose(
            pred[0], forecast("neighbors", train, test, body="green_power")[0]
        )
    if method == "local_body":
        np.testing.assert_allclose(pred[0], forecast("neighbors", train, test)[0])


def test_paired_scores_use_same_cards_and_correct_sign():
    truth = np.array([2, 3])
    exact = np.eye(len(SUPPORT))[[1, 2]]
    missed = np.eye(len(SUPPORT))[[1, 3]]
    result = summarize(
        {"locked": missed, "neighbors": exact}, truth, np.array(["A", "B"])
    )
    assert result["cards"] == 2
    assert result["locked"]["rps"] == 0.5
    assert result["neighbors"]["vs_locked"] == -0.5


def test_weights_use_only_earlier_forecasts_for_the_same_size():
    from scripts.audit_recent_mana import weighted_blend

    first = np.eye(len(SUPPORT))[[1] * 6]
    second = np.eye(len(SUPPORT))[[2] * 6]
    pts = np.array([3, 8] * 3)
    years = np.array([2012, 2012, 2021, 2021, 2025, 2025])
    values, weights = weighted_blend(
        first, second, np.array([2, 3, 3, 2, 2, 2]), pts, years
    )
    assert weights["2020"] == [1, 0.5, 0]
    np.testing.assert_allclose(values[:2], (first[:2] + second[:2]) / 2)
    np.testing.assert_allclose(values[2], first[2])
    np.testing.assert_allclose(values[3], second[3])
    assert weights["2024"] == [0.5, 0.5, 0.5]
    changed, _ = weighted_blend(first, second, np.array([2, 3, 3, 2, 1, 5]), pts, years)
    np.testing.assert_allclose(changed, values)


def test_exact_bodies_allow_a_nonlinear_green_discount():
    from scripts.audit_recent_mana import exact_bodies

    rows = []
    for y in (2010, 2011, 2012):
        for c in "WUBRG":
            for p, t in [(1, 1), (1, 2), (2, 1), (2, 2), (3, 3), (4, 4)]:
                cost = p + t - int(c == "G" and p == t == 3)
                rows.append(dict(sample(y, 0, mv=cost), pips=c, pt=(p, t)))
    result = exact_bodies(rows)
    assert result["body_2_2"]["estimate"] == pytest.approx(0)
    assert result["body_3_3"]["estimate"] == pytest.approx(-1)
    assert result["body_4_4"]["estimate"] == pytest.approx(0)
