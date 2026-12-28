import numpy as np
import pytest

from models.mana_layers import ability_text
from scripts.audit_entry_prices import classify, entry_policy, policies, select_weights


@pytest.mark.parametrize(
    "text,kind",
    [
        ("When this creature enters, you may draw a card.", "plain_entry"),
        ("When this creature enters, each opponent discards a card.", "plain_entry"),
        (
            "When this creature enters, you may pay {2}. If you do, draw a card.",
            "paid_entry",
        ),
        (
            "When this creature enters, you may discard a card. When you do, draw a card.",
            "paid_entry",
        ),
        (
            "As an additional cost to cast this spell, sacrifice a creature.\nFlying\nWhen this creature enters, draw a card.",
            "paid_entry",
        ),
        (
            "Morbid — When this creature enters, if a creature died this turn, draw a card.",
            "conditional_entry",
        ),
        (
            "When this creature enters, draw a card for each artifact you control.",
            "conditional_entry",
        ),
        (
            "When this creature enters, choose one —\n• Draw a card.\n• Gain X life.",
            "conditional_entry",
        ),
        (
            "When this creature enters, draw a card.\nWhenever this creature attacks, if you control an Island, draw a card.",
            "plain_entry",
        ),
        ("When another creature enters, draw a card.", "other"),
        ("Whenever this creature attacks, draw a card.", "other"),
        ("Max speed — This creature has lifelink.", "other_condition"),
        ("Whenever you commit a crime, draw a card.", "other_condition"),
        (
            "{T}: Draw a card. If you control an Island, draw two cards instead.",
            "activation",
        ),
        ("Flying (If it has flying, it can block.)", "other"),
        ("This creature enters with three +1/+1 counters on it.", "other"),
    ],
)
def test_classification_uses_only_residual_rules(text, kind):
    assert classify(ability_text(text)) == kind


def test_minimum_support_and_mana_guard_apply_separately():
    labels = np.array(["conditional_entry"] * 20 + ["paid_entry"] * 19)
    metrics = {
        "brier": np.tile([0.1, 0.2, 0.3, 0.4, 0.5], (len(labels), 1)),
        "rps": np.tile([1.1, 1, 1, 1, 1], (len(labels), 1)),
    }
    choices = select_weights(labels, metrics)
    assert choices == {
        "conditional_entry": 1,
        "plain_entry": 4,
        "paid_entry": 4,
        "other_condition": 4,
    }


def test_replay_uses_same_weights_and_keeps_controls():
    choices = {"plain_entry": 1, "conditional_entry": 2, "other_condition": 3}
    row = {}
    weights = entry_policy("When this creature enters, draw a card.", row, choices)
    assert row["kind"] == "plain_entry"
    assert weights == {
        "baseline": 4,
        "conditional": 4,
        "all_entry": 1,
        "outside_entry": 4,
    }
    assert policies("conditional_entry", choices)["conditional"] == 2
    assert policies("conditional_entry", choices)["outside_entry"] == 4
    assert policies("other_condition", choices)["outside_entry"] == 3
    assert set(policies("activation", choices).values()) == {4}


def test_shrink_probe_preserves_other_effects_and_ability_stage():
    from scripts.audit_entry_prices import without_shrink

    row = {
        "stage": 2,
        "facts": {
            "shrink enemy": 1,
            "enters: shrink enemy": 1,
            "once / shrink enemy": 1,
            "variable: shrink enemy": 1,
            "enters: mill": 1,
        },
    }
    assert without_shrink(row) == {"stage": 2, "facts": {"enters: mill": 1}}
    assert len(row["facts"]) == 5
