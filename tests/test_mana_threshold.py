import numpy as np
import pytest

from scripts.audit_mana_threshold import (
    conditional_prices,
    curves,
    gains,
    marginal_prices,
    predict,
    prices,
    profile,
    reference_cost,
)
from scripts.audit_mana_tiers import forecast


def card(cost, edition, pt, pips="G"):
    return {
        "set": str(edition),
        "year": 2000 + edition,
        "family": "expansion",
        "pips": pips,
        "rarity": "common",
        "frame": "Creature",
        "stage": 0,
        "mv": cost,
        "pt": pt,
        "keys": [],
        "facts": {},
        "words": 0,
    }


def test_low_and_high_slopes_leave_the_bridge_out():
    v = gains()
    curve = np.array([1, 2, 3, 7, 9, 11, 13])
    for key, value in [
        ("low", 1),
        ("bridge", 4),
        ("high", 2),
        ("change", 1),
        ("change_to_six", 1),
    ]:
        assert v[key] @ curve == pytest.approx(value)
    assert v["excess_at_four"] @ np.arange(1, 8) ** 2 == pytest.approx(0)


@pytest.mark.parametrize("historical", [True, False])
def test_shared_set_effect_cancels_and_total_change_adds(historical):
    data = [
        card(m, s, (m + s, m + max(m - 4, 0))) for m in range(1, 8) for s in range(4)
    ]
    result = profile(data, historical)
    assert result["power"]["change"]["estimate"] == pytest.approx(0)
    assert result["toughness"]["change"]["estimate"] == pytest.approx(1)
    assert result["total"]["change"]["estimate"] == pytest.approx(1)
    assert result["difference"]["change"]["estimate"] == pytest.approx(-1)


@pytest.mark.parametrize(
    "method",
    ["bend3", "bend4", "bend5", "split4", "step4", "linear", "quadratic", "slots"],
)
def test_predict_both_stats_and_reproduce_original_total_without_query_stats(method):
    data = [card(m, s, (0, 0)) for s in range(4) for m in range(1, 8)]
    matrix = curves(data)[method]
    y = matrix @ np.arange(1, 2 * matrix.shape[1] + 1).reshape(-1, 2)
    for r, pt in zip(data, y, strict=True):
        r["pt"] = tuple(pt)
    test = [{k: v for k, v in r.items() if k != "pt"} for r in data[:7]]
    fitted = predict(data, test, 2004)[method]
    np.testing.assert_allclose(fitted, y[:7], atol=1e-7)
    if method in ("linear", "quadratic", "slots"):
        reference = forecast(data, test, "adjusted", 2004)[method]
        np.testing.assert_allclose(fitted.sum(axis=1), reference, atol=1e-7)


def test_reject_same_year_training():
    with pytest.raises(ValueError, match="precede"):
        predict([card(4, 3, (2, 3))], [], 2003)


def test_inverse_prices_separate_stats_green_and_nonconstant_increments():
    data = [
        card(2 * p - max(p - 3, 0) + t + (c == "G") * p + s, s, (p, t), c)
        for s in range(3)
        for c in ("R", "G")
        for p in range(1, 7)
        for t in range(1, 7)
    ]
    fit = prices(data, 3)
    assert fit["power"]["low"]["estimate"] == pytest.approx(2.5)
    assert fit["power"]["high"]["estimate"] == pytest.approx(1.5)
    assert fit["toughness"]["change"]["estimate"] == pytest.approx(0)
    for exact in (True, False):
        levels = marginal_prices(data, 0, exact)
        np.testing.assert_allclose(
            [r["estimate"] for r in levels["steps"]], [2.5, 2.5, 1.5, 1.5, 1.5]
        )
        assert levels["after_three"]["estimate"] == pytest.approx(-1)
        assert levels["fourth_vs_third"]["estimate"] == pytest.approx(-1)


def test_reference_estimate_never_uses_target_mana_or_power():
    train = [card(m, s, (m, m)) for s in range(4) for m in range(1, 8)]
    targets = [card(1, 5, (1, 3)), card(7, 5, (5, 3)), card(6, 5, (3, 6))]
    del targets[0]["mv"]
    costs = reference_cost(train, targets, 2004)
    assert costs[0] == pytest.approx(costs[1])
    assert costs[0] < costs[2]
    with pytest.raises(ValueError, match="precede"):
        reference_cost(train, targets, 2003)


def test_reference_groups_recover_separate_power_increments():
    rows = []
    estimates = []
    for s in range(3):
        for p in (2, 3, 4):
            for c in ("R", "G"):
                for high in (False, True):
                    rows.append(card((p if high else 2 * p) + s, s, (p, 2), c))
                    estimates.append(4 if high else 3)
    result = conditional_prices(rows, np.array(estimates), 4)
    assert result["counts"] == [[6, 6, 6], [6, 6, 6]]
    for pair in ("2_to_3", "3_to_4", "2_to_4"):
        assert result[pair]["change"]["estimate"] == pytest.approx(-1)
