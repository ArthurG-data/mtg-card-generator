import json
from pathlib import Path

import pytest

from scripts import (
    audit_activation_sets,
    audit_color_generation,
    audit_creature_ability_counts,
    audit_effect_bodies,
    audit_entry_prices,
    audit_generator_budget,
    audit_linked_creature_effects,
)
from scripts import audit_pair_weights as paired
from scripts import audit_pair_weights_confirmation as audit
from scripts.pair_weights_confirmation_figures import figures, others

ROOT = Path(__file__).resolve().parents[1]
BOOST = "effect: pump itself"
TAP = "effect: tap enemy"
KEYWORD = "effect: gain keyword"
RARE = "effect: untap"


def kind(printed, bank, new, change=(0.0, -1.0, 1.0)):
    return {
        "printed": printed,
        "bank": bank,
        "paired": new,
        "bank_gap": [bank - printed, 0.0, 0.0],
        "paired_gap": [new - printed, 0.0, 0.0],
        "change": list(change),
    }


def results(boost, passed=True):
    return {
        "kinds": {
            BOOST: kind(8.0, 7.0, boost, (boost - 7.0, 1.0, 5.0)),
            TAP: kind(3.0, 13.0, 3.0, (-10.0, -11.0, -9.0)),
            KEYWORD: kind(10.0, 5.0, 12.0, (7.0, 6.0, 8.0)),
            RARE: kind(2.0, 2.0, 3.0),
        },
        "decision": {
            "targets": {TAP: {}},
            "steady": {"kind": KEYWORD},
            "criteria": {"no other kind moved away": passed, "targets closer": True},
        },
    }


@pytest.fixture(scope="module")
def saved():
    return json.loads((ROOT / "data/pair_weights_confirmation_v1.json").read_bytes())


@pytest.fixture(scope="module")
def first():
    return audit.first()


def test_away_is_positive_when_a_kind_ends_further_from_print():
    assert audit.away(kind(8.0, 7.0, 11.0)) == 2.0
    assert audit.away(kind(3.0, 13.0, 3.0)) == -10.0
    # An overshoot of the same size on the other side has not moved.
    assert audit.away(kind(8.0, 7.0, 9.0)) == 0.0


def test_judged_kinds_are_the_common_ones_the_targets_and_the_steady_one():
    found = audit.judged(results(11.0))

    assert found == {BOOST, TAP, KEYWORD}
    assert RARE not in found


def test_both_sets_of_drafts_stand_beside_each_other():
    old, new = results(10.9), results(11.4, passed=False)
    del new["kinds"][TAP]
    new["decision"]["targets"] = {}

    found = audit.beside(old, new)

    assert found[BOOST]["first"]["away"] == pytest.approx(1.9)
    assert found[BOOST]["second"]["away"] == pytest.approx(2.4)
    assert found[BOOST]["second"]["paired"] == 11.4
    assert found[BOOST]["second"]["gap"][0] == pytest.approx(3.4)
    assert set(found[TAP]) == {"first"}
    assert RARE not in found


def test_a_criterion_must_hold_on_both_sets_of_drafts():
    old = results(10.9)

    assert audit.confirmed(old, results(10.5))["confirmed"]
    found = audit.confirmed(old, results(11.4, passed=False))
    assert not found["confirmed"]
    assert found["failed"] == ["no other kind moved away"]
    assert found["criteria"]["no other kind moved away"] == {
        "first": True,
        "second": False,
    }


def test_the_weights_are_read_and_not_fitted(first):
    found = audit.weights(first)

    assert found["activated", "pump itself"] == 0.74
    assert found["pump itself"] == 0.689
    assert audit.saved(found) == first["weights"]["values"]


def test_no_earlier_audit_generated_the_new_drafts():
    used = [
        paired.SEEDS,
        paired.FIT_SEEDS,
        audit_activation_sets.SEEDS,
        audit_color_generation.SEEDS,
        audit_creature_ability_counts.SEEDS,
        audit_effect_bodies.SEEDS,
        audit_entry_prices.SEEDS,
        audit_generator_budget.SEEDS,
        audit_linked_creature_effects.SEEDS,
    ]

    assert audit.SEEDS == range(561, 601)
    assert max(max(seeds) for seeds in used) < audit.SEEDS.start


def test_saved_results_use_the_saved_weights_on_the_new_drafts(saved, first):
    assert saved["weights"] == {
        "source": audit.FIRST,
        "values": first["weights"]["values"],
    }
    assert saved["seeds"] == {"first": [521, 560], "second": [561, 600]}
    assert saved["samples"]["generated"]["seeds"] == len(audit.SEEDS)
    assert saved["samples"]["printed"] == first["samples"]["printed"]
    assert saved["unread"]["paired"] == 0
    for name, found in first["kinds"].items():
        if name in saved["kinds"]:
            assert saved["kinds"][name]["later"] == found["later"], name


def test_saved_decision_follows_the_saved_rates(saved, first):
    status = {"valid": True, "read back": saved["unread"]["paired"] == 0}

    again = paired.owned.decide(
        saved["kinds"],
        saved["repeated_text"]["change"],
        status,
        paired.PAIR,
        paired.TARGETS,
    )

    assert again == saved["decision"]
    assert saved["beside"] == audit.beside(first, saved)
    assert saved["confirmation"] == audit.confirmed(first, saved)
    assert saved["confirmation"]["confirmed"] == (
        first["decision"]["useful"] and saved["decision"]["useful"]
    )


def test_the_figure_lists_kinds_the_allowance_applies_to(saved):
    found = others(saved)

    assert found
    assert not set(found) & set(saved["decision"]["targets"])
    assert saved["decision"]["steady"]["kind"] not in found
    worst = [max(v["away"] for v in saved["beside"][k].values()) for k in found]
    assert worst == sorted(worst, reverse=True)


def test_figures_rebuild_from_the_saved_results(tmp_path):
    for made in figures(tmp_path):
        assert (
            made.read_bytes() == (ROOT / "docs/distributions" / made.name).read_bytes()
        )
