from math import comb

import numpy as np
import pytest

from models.mana_layers import SUPPORT
from scripts.audit_mana_access import access, adjust, characteristics, predictors


def test_access_given_spell_on_play_and_no_double_counted_sources():
    assert access(1, 1, 0) == pytest.approx(1 - comb(30, 6) / comb(39, 6))
    assert access(2, 1, 1) == pytest.approx(
        1 - (comb(30, 7) + comb(31, 7) - comb(22, 7)) / comb(39, 7)
    )
    assert access(2, 2, 0) == pytest.approx(
        1 - (comb(30, 7) + 9 * comb(30, 6)) / comb(39, 7)
    )
    assert access(1, 2, 0) == 0
    assert access(18, 0, 0) == 0
    assert access(6, 0, 0) > access(6, 1, 0) > access(6, 2, 0)


def card(n, pips="G"):
    return {"pips": pips, "pt": (n, 3), "keys": [], "facts": {}}


def test_category_flags_distinguish_symbols_and_effects():
    rows = [
        card(2),
        card(3, "GG"),
        dict(card(4, "GU"), keys=["flying"], facts={"enters: draw": 1, "pay mana": 1}),
    ]
    assert characteristics(rows).tolist() == [
        [0, 0, 0, 0, 0],
        [1, 0, 0, 0, 0],
        [0, 1, 1, 1, 1],
    ]


def test_availability_uses_forecast_mass_and_never_printed_mana():
    rows = [card(2), card(2, "GG"), card(2, "GU")]
    dist = np.tile(np.eye(len(SUPPORT))[[2, 4]].mean(axis=0), (3, 1))
    x = predictors(rows, dist)
    changed = predictors([dict(r, mv=12) for r in rows], dist)
    for k in x:
        np.testing.assert_allclose(x[k], changed[k])
    for idx, need in enumerate([(1, 0), (2, 0), (1, 1)]):
        assert x["sources"][idx, -1] == pytest.approx(
            sum(access(k, *need) for k in (3, 5)) / 2
        )


def test_corrections_preserve_probability_and_floor_and_use_only_earlier_labels():
    dist = np.eye(len(SUPPORT))[[2, 2, 2, 2, 2, 2]]
    years = np.array([2011, 2012, 2020, 2022, 2024, 2025])
    low = np.array([1, 1, 1, 2, 1, 2])
    x = np.ones((6, 1))
    y = np.array([1, 1, 3, 3, 7, 7])
    pred = adjust(dist, x, years, y, low)
    np.testing.assert_allclose(pred[:2], dist[:2])
    assert pred[2, 0] == pytest.approx(1) and pred[3, 1] == pytest.approx(1)
    assert pred[4, 1] == pytest.approx(1)
    assert pred.min() >= 0 and np.allclose(pred.sum(axis=1), 1)
    y[4:] = 1
    np.testing.assert_allclose(adjust(dist, x, years, y, low), pred)


def test_adjusted_slope_and_interactions_on_known_prices():
    from scripts.audit_mana_access import slopes

    rng = np.random.default_rng(21)
    rows = []
    for i in range(900):
        p, t = map(int, rng.integers(1, 8, size=2))
        first, second = rng.choice(list("WUBRG"), size=2)
        pips = first if i % 3 == 0 else first + second
        r = card(p, pips)
        r["pt"] = (p, t)
        r["keys"] = [k for k in ("flying", "haste", "reach") if rng.random() < 0.25]
        r["facts"] = {
            k: 1
            for k in ("enters: draw", "enters: gain life", "pay mana")
            if rng.random() < 0.2
        }
        flags = characteristics([r])[0]
        shift = flags @ np.array([-0.10, -0.05, 0.12, 0.08, -0.02])
        cost = 1 + 0.6 * p + 0.4 * t - 0.2 * max(0, p + t - 8) + shift * (p + t - 8)
        rows.append(
            dict(
                r, frame="Creature", rarity="common", stage=2, mv=cost, set=str(i % 20)
            )
        )
    fit = slopes(rows)
    for key, expected in [
        ("change", -0.2),
        ("power_minus_toughness", 0.2),
        ("double", -0.10),
        ("split", -0.05),
        ("keyword", 0.12),
        ("entry", 0.08),
        ("payment", -0.02),
    ]:
        assert fit[key]["estimate"] == pytest.approx(expected)


def test_fractional_shift_splits_mass_and_appending_later_cards_cannot_change_outputs():
    dist = np.eye(len(SUPPORT))[[1, 1, 1, 2, 1, 2]]
    years = np.array([2011, 2012, 2020, 2022, 2024, 2025])
    y = np.array([2, 3, 2, 3, 3, 4])
    low = np.ones(len(years))
    x = np.column_stack((low, [0, 0, 1, 2, 3, 99]))
    pred = adjust(dist, x, years, y, low)
    np.testing.assert_allclose(pred[2, 1:3], [0.5, 0.5])
    np.testing.assert_allclose(pred.sum(axis=1), 1)
    np.testing.assert_allclose(
        pred[:-1], adjust(dist[:-1], x[:-1], years[:-1], y[:-1], low[:-1])
    )
