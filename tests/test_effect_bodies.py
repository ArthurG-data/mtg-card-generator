import numpy as np
import pytest

from scripts.audit_effect_bodies import (
    METHODS,
    EffectPrior,
    brier,
    matched,
    shuffled,
)
from scripts.audit_effect_distributions import posterior


def row(pt=(2, 2), effect=None, **changes):
    return {
        "pt": pt,
        "pips": "B",
        "mv": 3,
        "rarity": "common",
        "year": 2023,
        "effect": effect,
        "keys": [],
        "stage": 2,
        "frame": "Creature",
        **changes,
    }


def train():
    return (
        [row(effect="draw")] * 4
        + [row((3, 1), "damage")] * 4
        + [row((4, 4))] * 4
        + [row((2, 4))] * 4
    )


def test_matching_controls_for_cost_color_rarity_and_optionally_symbols_and_keywords():
    sample = [
        row(effect="draw"),
        row((3, 4)),
        row((3, 2), pips="BB"),
        row((6, 6), mv=4),
        row((5, 5), pips="U"),
        row((1, 1), rarity="uncommon"),
        row((5, 2), keys=["flying"]),
        row((1, 3), effect="damage"),
    ]
    assert matched(sample)["draw"]["control"] == pytest.approx([11 / 3, 8 / 3, 1 / 3])
    assert matched(sample, True)["draw"]["control"] == pytest.approx([4, 3, 0.5])
    assert matched(sample, True, keywords=True)["draw"]["difference"] == [-1, -2, 0]
    assert matched([sample[0]]) == {}


def test_training_is_cost_blind_and_leaves_future_and_unsupported_bodies_out():
    base = EffectPrior(train(), 2024)
    changed = EffectPrior(
        [dict(r, mv=7) for r in train()]
        + [row((2, 2), "draw", year=2024), row((7, 8), "draw")],
        2024,
    )
    assert changed.excluded == 1
    assert changed.expected == base.expected and changed.observed == base.observed
    assert changed.availability.probabilities(
        "B", "common"
    ) == base.availability.probabilities("B", "common")


def test_priors_preserve_support_and_distinguish_shape_and_size():
    model = EffectPrior(train(), 2024)
    prior = model.availability.probabilities("B", "common")
    assert list(prior) == [(2, 2), (3, 1), (4, 4), (2, 4)]
    factors = dict(zip(METHODS, model.factors("draw", prior), strict=True))
    np.testing.assert_allclose(factors["baseline"], 1)
    assert factors["pair"][0] > 1 > factors["pair"][1]
    assert factors["size"][0] == factors["size"][1]
    assert factors["shape"][0] == factors["shape"][2]
    assert factors["power_only"][0] == factors["power_only"][3]
    assert factors["toughness_only"][2] == factors["toughness_only"][3]
    assert np.all(model.factors("damage", prior)[1] == factors["pooled"])
    assert np.all(model.factors(None, prior) == 1)
    assert np.all(model.factors("destroy", prior)[2:] == 1)
    assert model.factors("draw", {}).shape == (len(METHODS), 0)


def test_cost_is_applied_once_with_same_baseline_and_fixed_zero_likelihood():
    model = EffectPrior(train(), 2024)
    prior = {(2, 2): 0.4, (3, 1): 0.5, (4, 4): 0.1}
    cost = np.array([0.25, 0.4, 0])
    factors = model.factors("draw", prior)
    dist = posterior(prior, cost * factors)
    np.testing.assert_allclose(dist[0], [1 / 3, 2 / 3, 0])
    np.testing.assert_allclose(dist.sum(axis=1), 1)
    assert np.all(dist[:, 2] == 0)
    assert dist[2, 0] > dist[0, 0]
    assert brier(dist[0], np.array([False, False, False])) == pytest.approx(1 + 5 / 9)


def test_shuffle_refits_earlier_labels_and_respects_single_family_blocks():
    model = EffectPrior(train() + [row((1, 2), "exile", pips="W")] * 3, 2024)
    prior = model.availability.probabilities("B", "common")
    probs = posterior(prior, model.factors("draw", prior))
    truth = np.array([pt == (2, 2) for pt in prior])
    rec = {
        "row": row(effect="draw"),
        "prior": prior,
        "baseline": probs[0],
        "truth": truth,
        "brier": brier(probs, truth),
    }
    check = shuffled(model, [rec], draws=100)
    assert check["movable"] == 8
    assert check["actual"] < check["shuffled_mean"]
