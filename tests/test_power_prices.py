import numpy as np
import pytest

from models.mana_layers import MANA_BASELINE, features, forecast
from scripts.audit_power_prices import (
    CANDIDATES,
    SMOOTH,
    TAIL,
    replay_fold,
    select,
    transform,
    vanilla,
)


def card(p, stage, symbols="G"):
    return {
        "year": 2020,
        "stage": stage,
        "pt": (p, 3),
        "frame": "Creature",
        "family": "expansion",
        "rarity": "common",
        "pips": symbols,
        "keys": ["flying"] if stage == 1 else [],
        "facts": {"draw": 1} if stage == 2 else {},
        "words": 5,
    }


@pytest.mark.parametrize("name", CANDIDATES)
def test_power_is_increasing_with_diminishing_increments(name):
    values = np.array([transform(p, name) for p in range(13)])
    assert (np.diff(values) > 0).all()
    assert (np.diff(values, 2) <= 1e-10).all()
    assert values[2] == pytest.approx(2)
    if name in SMOOTH:
        assert values[3] - values[1] == pytest.approx(2)
    if name in TAIL:
        knot, _ = TAIL[name]
        np.testing.assert_allclose(values[: knot + 1], np.arange(knot + 1))


@pytest.mark.parametrize("name", CANDIDATES)
def test_only_power_and_its_green_adjustment_change(name):
    r = card(6, 0, "GR")
    ref = features(r, 0, "student", body="green_power")
    changed = vanilla(r, name)
    assert {k for k in changed if ref[k] != changed[k]} == {"power", "power G"}
    assert changed["power G"] == pytest.approx((changed["power"] - 2) / 2)
    assert r["pt"] == (6, 3)


@pytest.mark.parametrize("name", ("locked", *CANDIDATES))
def test_replay_is_blind_to_query_prices_and_respects_mana_floor(name):
    train = [dict(card(i, s), mv=i + s) for i in range(1, 6) for s in range(3)]
    test = [card(5, s, "GG") for s in range(3)]
    values = replay_fold(train, test, name)
    assert values.shape == (3, 3, 20)
    assert np.isfinite(values).all() and (values >= 0).all()
    assert np.allclose(values.sum(axis=2), 1)
    assert not values[:, :, 0].any()
    if name == "locked":
        np.testing.assert_allclose(values, forecast(MANA_BASELINE, train, test))


def test_selection_uses_only_earlier_full_card_scores():
    results = {"2020": {n: {"rps": i} for i, n in enumerate(CANDIDATES)}}
    results["2020"]["locked"] = {"rps": -1}
    results["2024"] = {n: {"rps": -i} for i, n in enumerate(CANDIDATES)}
    assert select(results) == CANDIDATES[0]


@pytest.mark.parametrize(("curve", "knot"), [("fixed_two", 2), ("fixed_three", 3)])
def test_fixed_vanilla_fit_retains_prices_through_cutoff(curve, knot):
    train = [dict(card(i, s), mv=i + s) for i in range(1, 7) for s in range(3)]
    test = [card(i, 0) for i in range(7)]
    locked = replay_fold(train, test, "locked")
    fixed = replay_fold(train, test, curve)
    np.testing.assert_allclose(fixed[:, : knot + 1], locked[:, : knot + 1])
    assert not np.allclose(fixed[:, knot + 1 :], locked[:, knot + 1 :])
