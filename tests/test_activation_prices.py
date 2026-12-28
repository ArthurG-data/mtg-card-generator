import numpy as np
import pytest

from scripts.audit_activation_prices import action, choose, matches, policies
from scripts.audit_activation_sets import draw


@pytest.mark.parametrize(
    "cost,group,n,tapped",
    [
        ("{2}{B}", "mana", 3, False),
        ("{T}", "tap", 0, True),
        ("{1}{U}, {T}", "mana_tap", 2, True),
        ("{T}, Sacrifice this creature", "self", 0, True),
        ("{2}, Sacrifice another creature", "other", 2, False),
    ],
)
def test_payment_types_keep_the_same_instructions(cost, group, n, tapped):
    entry = action("When this creature enters, draw a card.")
    activation = action(f"Flying (Reminder text.)\n{cost}: Draw a card.")
    assert entry["effect"] == activation["effect"]
    assert (activation["group"], activation["mana"], activation["tap"]) == (
        group,
        n,
        tapped,
    )


@pytest.mark.parametrize(
    "text",
    [
        "{X}: Draw a card.",
        "Discard a card: Draw a card.",
        "Ward {2}\n{T}: Draw a card.",
        "When this creature enters, draw a card.\n{T}: Draw a card.",
        "When this creature dies, draw a card.",
        "Flying",
    ],
)
def test_exclude_unmatched_payments_and_other_rules(text):
    assert action(text) is None


def item(text, extra, pt=(2, 2)):
    return {
        "action": action(text),
        "extra": extra,
        "pt": pt,
        "pips": "B",
        "keys": [],
        "frame": "Creature",
        "family": "expansion",
        "rarity": "common",
        "single": True,
    }


def test_same_effect_and_mana_slope_hold_other_costs_fixed():
    rows = [
        item("When this creature enters, draw a card.", 1),
        item("{1}: Draw a card.", 0.75),
        item("{3}: Draw a card.", 0.25),
        item("{3}, {T}: Draw a card.", 0),
        item("{3}, {T}, Sacrifice this creature: Draw a card.", -0.25),
        item("{3}: Draw two cards.", 4),
    ]
    d = matches(rows)
    assert d["activation_minus_entry"]["groups"] == 1
    assert d["exact_context"]["left"] == 4
    assert d["per_activation_mana"] == {"cards": 2, "groups": 1, "mana": -0.25}
    assert d["tap_minus_no_tap"]["mean"] == -0.25
    assert d["self_minus_no_sacrifice"]["mean"] == -0.25


def test_once_restriction_compares_only_same_cost_and_effect():
    ability = "This creature gets +2/+2 until end of turn."
    rows = [
        item("{2}: " + ability, 1),
        item("{2}: " + ability + " Activate only once each turn.", 0.4),
        item("{3}: " + ability, 5),
    ]
    result = matches(rows)["once_per_turn_minus_unlimited"]
    assert result["groups"] == 1 and result["mean"] == pytest.approx(-0.6)
    assert matches(rows)["activation_minus_entry"] == {"groups": 0}


def test_sparse_payment_uses_pooled_choice_and_entry_retains_full_price():
    mana = item("{1}: Draw a card.", 0)
    tap = item("{T}: Draw a card.", 0)
    entry = item("When this creature enters, draw a card.", 1)
    rows = [mana] * 20 + [tap, entry]
    metrics = {
        "rps": np.ones((22, 5)),
        "brier": np.tile([0.8, 0.79, 0.9, 1, 1], (22, 1)),
    }
    metrics["brier"][20, 0] = 0.0
    choices = choose(rows, metrics)
    assert choices == {"pooled": 0, "mana": 1}
    assert policies(tap, choices)["payment"] == 0
    assert policies(mana, choices)["payment"] == 1
    assert policies(entry, choices)["payment"] == 4
    assert policies(entry, choices)["combined"] == 3


def test_draw_reuses_the_same_seed_for_identical_prices_and_keeps_empty_slots():
    prior = {(2, 3): 0.4, (3, 2): 0.6}
    likelihood = np.array([[1, 0], [0, 1]])
    assert draw(prior, likelihood, 0, 7, 1) == (2, 3)
    assert draw(prior, likelihood, 4, 7, 1) == (3, 2)
    assert draw(prior, likelihood, 2, 7, 1) == draw(prior, likelihood, 2, 7, 1)
    assert draw({}, np.empty((2, 0)), 4, 7, 1) is None


def test_paired_policy_preserves_fallback_slots_and_production_draws(monkeypatch):
    from types import SimpleNamespace

    import pandas as pd

    from scripts import audit_activation_sets as study

    frame = pd.DataFrame(
        [
            {
                "rarity_name": "common",
                "type_line": "Creature",
                "mana_cost": "{1}{B}",
                "oracle_text": "{1}: Draw a card.",
                "power": 2,
                "toughness": 2,
                "stats": 4,
            }
        ]
        * 2
    )
    candidates = [
        (0, 0, {(1, 2): 0.5, (3, 2): 0.5}, 0, np.array([[1, 0], [0, 1]])),
        (1, 1, {}, 0, np.empty((2, 0))),
    ]
    checks = []

    def validate(made, require_synthesis):
        checks.append(list(made.stats))
        assert require_synthesis
        return SimpleNamespace(is_valid=True)

    monkeypatch.setattr(study, "validate_generated_set", validate)
    a, b = study.paired((241, frame, 11, candidates), {"pooled": 1, "mana": 0})
    assert a["baseline"] == (3, 2) and a["payment"] == (1, 2)
    assert b["fallback"] and b["payment"] == b["default"] == (2, 2)
    assert len(checks) == 5 and [3, 4] in checks and [5, 4] in checks
    assert frame.stats.tolist() == [4, 4]
