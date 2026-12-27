import pytest

from models.rules_budget import RULES, RuleSizes
from scripts import audit_counter_price as audit

COUNTER = "When this creature enters, put a +1/+1 counter on this creature."


def test_fixed_price_replaces_charge_and_preserves_other_rules():
    base = audit.BudgetBuilder(2024, setting=RULES)
    model = audit.FixedCounters(base.sizes.creatures)
    slot = {"mv": 3, "rarity": "common", "pips": "G"}
    for other in ("", "Flying", "When this creature enters, draw a card."):
        abilities, cost, _ = base.sizes.price_rules(slot, 2024, other)
        actual, new, trace = model.price_rules(slot, 2024, other + "\n" + COUNTER)
        assert abilities == actual
        assert sum(new.values()) == pytest.approx(sum(cost.values()) + 2)
        assert trace["items"]["fixed counter"] == 2
    later = "When this creature attacks, put a +1/+1 counter on this creature."
    assert model.price_rules(slot, 2024, later) == base.sizes.price_rules(
        slot, 2024, later
    )
    assert base.sizes.__class__ is RuleSizes


def test_matching_drops_sparse_groups_and_weights_by_generated_frequency():
    made = [
        {"cell": k, "words": 5, "rules": 4, "fixed": 3}
        for k in ("a", "a", "a", "b", "c")
    ]
    real = [
        {"cell": k, "pt": pt}
        for k, pt, n in [("a", 4, 5), ("b", 2, 10), ("c", 5, 4)]
        for _ in range(n)
    ]
    stats = audit.score(made, real)
    assert stats["n"] == 4
    assert stats["rules"]["bias"] == 0.5
    assert stats["rules"]["distance"] == 0.5
    assert stats["fixed"]["bias"] == -0.5
    assert stats["fixed"]["distance"] == 1
    assert audit.score(made, []) == {"n": 0}


def test_preserving_the_after_trigger_body_requires_a_valid_body_before_it():
    card = {"abilities": [], "keywords": []}
    assert audit.can_split(card, [2, 2])
    assert audit.can_split(card, [1, 2])
    assert not audit.can_split(card, [0, 3])
    assert not audit.can_split(card, [2, 1])
    assert not audit.can_split({**card, "abilities": ["attack"]}, [1, 2])


def test_paired_diagnostics_keep_failures_visible():
    r = {
        "extra": 2,
        "rules": 7,
        "fixed": 6,
        "control": 6,
        "comparable": True,
        "split": True,
        "rules_cost": 1.2,
        "fixed_cost": 2,
        "rules_status": "built",
        "fixed_status": "built",
        "fixed_attempts": 1,
        "rules_attempts": 1,
    }
    bad = {
        **r,
        "comparable": False,
        "split": False,
        "fixed_status": "cannot_pay",
        "fixed_attempts": 20,
        "rules": 20,
    }
    result = audit.paired([r, bad])
    assert result["matched"] == 1
    assert result["rules"]["extra_pt"] == 1
    assert result["fixed"]["extra_pt"] == 0
    assert result["fixed"]["cannot_pay"] == 1
    assert result["fixed"]["retried"] == 1
    assert result["split"] == 1


def test_split_reuses_the_control_size_only_where_feasible():
    keep = {"split": False, "control": 3, "rules": 4}
    change = {"split": True, "control": 4, "rules": 5}
    assert audit.split_size(keep) == 4
    assert audit.split_size(change) == 4
    assert audit.split_size({"rules": 6}) == 6


def test_shift_in_support_is_measured_on_the_same_survivors():
    made = [
        {"cell": "a", "adjusted": k, "words": 2, "rules": v, "fixed": 3}
        for k, v in [("b", 4), ("c", 8)]
    ]
    real = [
        {"cell": "a", "adjusted": k, "pt": v}
        for k, v in [("b", 4)] * 5 + [("d", 6)] * 5
    ]
    result = audit.common_support(made, real)
    assert result["original"]["n"] == result["adjusted"]["n"] == 1
    assert result["original"]["rules"]["bias"] == -1
    assert result["adjusted"]["rules"]["bias"] == 0


def test_token_accounting_adds_stats_on_both_sides_without_changing_card_match():
    made = [
        {
            "cell": "a",
            "mana": 3,
            "flying": False,
            "frame": "Artifact Creature",
            "cost": (3, ""),
            "uncommon": False,
            "adjusted": "a",
            "group": 1,
            "words": 4,
            "rules": 3,
            "fixed": 3,
            "extra": 0,
            "split_size": 3,
            "family": "token",
            "token_pt": 4,
        }
    ]
    real = [{**made[0], "pt": 4, "group": k, "token_pt": 2} for k in range(6)]
    result = audit.analyze(made, real)
    assert result["frame"]["Artifact Creature"]["rules"]["bias"] == -1
    assert result["by_frame_with_tokens"]["Artifact Creature"]["rules"]["bias"] == 1
    assert result["pooled"]["n"] == result["including_tokens"]["n"] == 1
    assert result["family_by_batch"]["1"]["token"]["n"] == 1
    assert len(result["drop_set"]) == 6


def test_entry_alternatives_keep_the_paid_ledger_and_other_effects():
    from models.joint_affordability import reconcile
    from models.starting_size import counters

    builder = audit.BudgetBuilder(2024, setting=RULES)
    card = {
        "oracle_text": "Flying",
        "abilities": [],
        "mana_cost": "{4}{U}",
        "rarity_name": "common",
    }
    control = builder.build(card, "entry")
    assert control["status"] == "built"
    ledger = control["ledger"].copy()
    choices = audit.entry_choices(control)
    assert len(choices) > 1
    for v in choices:
        assert counters(v.text).on_entry(*v.printed) == tuple(control["body"])
        assert (
            sum(v.printed) + 2 * v.counter_count
            == ledger["power"] + ledger["toughness"]
        )
    assert ledger == control["ledger"]
    assert "flying" in control["abilities"]
    reconcile(ledger)
    assert audit.entry_choices({"status": "cannot_pay"}) == ()
