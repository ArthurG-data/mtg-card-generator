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
from scripts import audit_listed_effects as audit
from scripts import audit_pair_weights as paired
from scripts import audit_pair_weights_confirmation as confirmation
from scripts.listed_effects_figures import AGAIN, FIRST, figures, rows

ROOT = Path(__file__).resolve().parents[1]
KEYWORD = "effect: gain keyword"
STILL = "granting a keyword did not move away"
AWAY = "no other kind moved away"
COUNTER = "When this creature enters, put a +1/+1 counter on target creature."
DRAW = "When this creature dies, draw a card."


@pytest.fixture(scope="module")
def first():
    return json.loads((ROOT / FIRST).read_bytes())


@pytest.fixture(scope="module")
def again():
    return json.loads((ROOT / AGAIN).read_bytes())


def variants(**held):
    return {"variants": {v: {"decision": {"criteria": held}} for v in audit.NEW}}


def test_keyword_lines_are_not_paragraphs():
    assert audit.paragraphs(f"Flying, vigilance\n{COUNTER}\n") == {COUNTER.lower()}
    assert audit.paragraphs("Flying") == set()


def test_sharing_counts_creatures_with_a_paragraph_of_another_in_their_set():
    one = [f"Flying\n{COUNTER}", COUNTER, DRAW, "Trample", f"{DRAW[:-1]} twice."]
    two = [COUNTER, DRAW]

    assert audit.sharing([one, two]).tolist() == [[4.0, 2.0], [2.0, 0.0]]


def test_a_criterion_must_hold_on_every_set_of_drafts():
    found = audit.agreed(
        {
            "first": variants(**{STILL: True, AWAY: True}),
            "second": variants(**{STILL: False, AWAY: True}),
        }
    )

    for variant in audit.NEW:
        assert found[variant]["failed"] == [STILL]
        assert not found[variant]["useful"]
        assert found[variant]["criteria"][STILL] == {"first": True, "second": False}
    both = audit.agreed({"third": variants(**{AWAY: True})})
    assert all(found["useful"] for found in both.values())


def test_no_earlier_audit_generated_the_drafts_of_the_second_test():
    used = [
        *audit.SETS.values(),
        confirmation.SEEDS,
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

    assert audit.AGAIN == {"third": range(601, 641), "fourth": range(641, 681)}
    assert max(max(seeds) for seeds in used) < audit.AGAIN["third"].start


def test_the_paired_variant_is_the_merged_draw(first):
    """Its rates and intervals are those the two merged audits saved."""
    merged = {
        "first": json.loads((ROOT / confirmation.FIRST).read_bytes()),
        "second": json.loads(
            (ROOT / "data/pair_weights_confirmation_v1.json").read_bytes()
        ),
    }
    for key, source in merged.items():
        found = first["sets"][key]
        assert found["matched"] == source["samples"]["matched"]
        assert found["body_fallbacks"]["paired"] == source["body_fallbacks"]["paired"]
        for variant in audit.NEW:
            kinds = found["variants"][variant]["kinds"]
            shared = [name for name in source["kinds"] if name in kinds]
            assert len(shared) > 300
            for name in shared:
                assert kinds[name]["printed"] == source["kinds"][name]["printed"]
                assert kinds[name]["paired"] == source["kinds"][name]["paired"]
                assert kinds[name]["paired_gap"] == source["kinds"][name]["paired_gap"]


def test_saved_results_use_the_saved_weights(first, again):
    merged = confirmation.first()["weights"]["values"]
    for source in (first, again):
        assert source["weights"] == {"source": confirmation.FIRST, "values": merged}
        assert source["bank"] == first["bank"]
        assert source["printed_sharing"] == first["printed_sharing"]
    assert {k: v["seeds"] for k, v in first["sets"].items()} == {
        "first": [521, 560],
        "second": [561, 600],
    }
    assert {k: v["seeds"] for k, v in again["sets"].items()} == {
        "third": [601, 640],
        "fourth": [641, 680],
    }


def test_every_set_of_drafts_reads_back_and_shares_fewer_paragraphs(first, again):
    for source in (first, again):
        for found in source["sets"].values():
            assert found["generated"]["seeds"] == 40
            for variant in audit.NEW:
                made = found["variants"][variant]
                assert made["unread"] == 0
                assert made["sharing"]["change"][2] < 0
                assert made["repeated_text"]["change"][0] < 0
                for target in audit.TARGETS:
                    assert made["decision"]["targets"][target]["passed"]


def test_the_figures_are_rebuilt_from_the_saved_results(first, again, tmp_path):
    found = rows(first, again)

    assert len(found) == 12
    assert [seeds for _, seeds, *_ in found[:4]] == [
        [521, 560],
        [561, 600],
        [601, 640],
        [641, 680],
    ]
    made = figures(tmp_path)
    assert [path.name for path in made] == [
        "listed-effects-kinds.png",
        "listed-effects-targets.png",
    ]
    assert all(path.stat().st_size > 20_000 for path in made)
