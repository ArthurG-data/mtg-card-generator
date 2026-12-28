import numpy as np
import pandas as pd
import pytest

from generation.text_synthesizer import _synthesize_creature_text
from scripts.audit_ability_distribution import (
    compare,
    measure,
    printed,
    record,
    synthetic,
    tags,
    trace,
)


def card(abilities, keywords=()):
    return {
        "abilities": abilities,
        "keywords": keywords,
        "type_tags": [],
        "rarity_name": "common",
        "type_line": "Creature",
        "mana_cost": "{1}{U}",
        "oracle_text": _synthesize_creature_text(
            ["U"], 2, "common", keywords, abilities, [], np.random.default_rng(21)
        ),
    }


def test_condition_collapses_to_same_pair_but_survives_in_rules():
    plain = "When this creature enters, draw a card."
    gated = "When ~ enters the battlefield, if you attacked this turn, draw a card."
    assert tags(plain) == tags(gated) == ["self_etb", "draw"]
    rows, probes = printed(
        [
            {
                "text": gated,
                "mv": 3,
                "pips": "U",
                "rarity": "common",
                "name": "Test",
                "set": "T",
            }
        ]
    )
    assert rows[0][2]["conditional"]
    assert probes[0]["draw_template"] == "unconditional"
    assert measure(plain)["unconditional"]
    assert measure("When this creature dies, draw a card.")["draw_tag_without_entry"]


def test_draw_mention_survives_a_different_primary_effect():
    v = measure(
        "Flying\nWhen this creature enters, destroy target creature.\nWhen this creature enters, draw a card."
    )
    assert v["multiple_entries"] and v["multiple_rules"] and v["classic_keyword"]
    assert v["entry_draw_mention"] and v["primary_destroy"] and not v["primary_draw"]


def test_entry_state_and_missing_tags_do_not_imply_blank_text():
    fixed = measure("This creature enters with two +1/+1 counters on it.")
    assert fixed["tag_counters"] and not fixed["entry"] and not fixed["blank"]
    assert measure("Flying")["classic_only"]
    assert measure("Creatures you control get +1/+1.")["rules_without_tags"]
    assert measure("")["blank"]


@pytest.mark.parametrize(
    "abilities,source,n",
    [
        (["self_etb", "draw"], "paired_entry", 1),
        (["self_etb", "dies"], "default_entry", 1),
        (["tokens", "draw"], "automatic_entry", 2),
        (["ramp"], "mana_activation", 1),
        (["attack", "draw"], "paired", 1),
    ],
)
def test_rendered_instruction_origins(abilities, source, n):
    c = card(abilities, ["Flying"])
    v = measure(c["oracle_text"])
    selected, origins = trace(c, v)
    assert origins[source] == n
    assert selected["selected_entry"] == ("self_etb" in abilities)
    assert selected["automatic_unconditional"] == ("tokens" in abilities)
    assert v["multiple_entries"] == (n == 2)


def test_trace_rejects_mismatched_timing():
    c = card(["self_etb", "draw"])
    c["oracle_text"] = "When this creature dies, draw a card."
    with pytest.raises(ValueError, match="timing"):
        trace(c, measure(c["oracle_text"]))


def test_budget_fallback_does_not_remove_an_observation():
    class Unsupported:
        def _prepare(self, card):
            return "unsupported_body"

    frame = pd.DataFrame([card(["draw"]), card([])])
    sample, origins = synthetic([frame], 361, Unsupported())
    assert len(sample) == 2 and origins["automatic_entry"] == 1
    assert sample[0][2]["fallback_unconditional"] and sample[1][2]["blank"]


def test_matching_weights_by_draft_exposure_preserves_clusters_and_pools_top_cost():
    def rows(group, mv, n, hit):
        return [record(group, mv, "UU", "common", {"entry": hit})] * n

    ref = rows("a", 2, 5, True) + rows("b", 6, 10, False) + rows("c", 3, 4, True)
    draft = rows(1, 2, 3, False) + rows(2, 8, 1, True) + rows(3, 3, 17, True)
    result = compare(ref, draft, 100)
    assert (result["cells"], result["generated"], result["printed"]) == (2, 4, 15)
    rate = result["rates"]["entry"]
    assert rate["printed"] == 75 and rate["generated"] == 25
    gap, lo, hi = rate["gap_90"]
    assert gap == -50 and lo < gap < hi
    assert result["gap_3plus_minus_1to2_90"]["entry"] == [200, 200, 200]
    assert result["slices"]["mana 6"]["rates"]["entry"] == [0, 100]
    assert compare(ref, draft, 100) == result
    with pytest.raises(ValueError, match="No shared cells"):
        compare(ref, rows(1, 3, 1, False))


def test_selected_entry_contrast_uses_all_printed_entries():
    ref = [record("A", 2, "U", "common", {"entry": True})] * 5
    draft = [record(1, 2, "U", "common", {"entry": True, "selected_entry": False})]
    result = compare(ref, draft, 10)
    assert result["rates"]["selected_entry"]["gap_90"] == [-100, -100, -100]
    assert result["gap_3plus_minus_1to2_90"] == {}
