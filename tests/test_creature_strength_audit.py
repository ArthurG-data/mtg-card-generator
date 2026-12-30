"""Tests on the saved creature-strength audit and its figures."""

import json
from pathlib import Path

import pytest

from scripts import audit_creature_strength as audit
from scripts import audit_listed_effects as first
from scripts import audit_pair_weights_confirmation as confirmation
from scripts import audit_paragraph_strength as ps
from scripts.creature_strength_figures import figures, rows

ROOT = Path(__file__).resolve().parents[1]
SAVED = "data/creature_strength_v1.json"


@pytest.fixture(scope="module")
def saved():
    return json.loads((ROOT / SAVED).read_bytes())


def test_agreed_requires_every_criterion_on_every_set():
    def bundle(mix_ok, rescued_ok, both_ok):
        return {
            "variants": {
                audit.MIX_BOUNDED: {"decision": {"criteria": {"c": mix_ok}}},
                audit.LISTED_RESCUED: {"decision": {"criteria": {"c": rescued_ok}}},
                audit.CREATURE_BOUNDED: {"decision": {"criteria": {"c": both_ok}}},
            }
        }

    found = audit.agreed(
        {"first": bundle(True, True, True), "second": bundle(False, True, True)}
    )
    assert not found[audit.MIX_BOUNDED]["useful"]
    assert found[audit.MIX_BOUNDED]["failed"] == ["c"]
    assert found[audit.LISTED_RESCUED]["useful"]
    assert found[audit.CREATURE_BOUNDED]["useful"]


def test_saved_verdict_only_creature_bounded_passes(saved):
    mix = saved["decision"][audit.MIX_BOUNDED]
    rescued = saved["decision"][audit.LISTED_RESCUED]
    both = saved["decision"][audit.CREATURE_BOUNDED]

    assert both["useful"]
    assert both["failed"] == []

    assert not mix["useful"]
    assert mix["failed"] == [
        "listed creatures priced above +0.75 at 1/1 fell against bounded"
    ]

    assert not rescued["useful"]
    assert rescued["failed"] == [
        "zero Mix-rewritten paragraphs printed above mv + 1 or priced above +0.75 at 1/1"
    ]


def test_saved_results_use_saved_weights_same_bank_and_fresh_drafts(saved):
    merged = confirmation.first()["weights"]["values"]
    assert saved["weights"] == {"source": confirmation.FIRST, "values": merged}
    assert {k: v["seeds"] for k, v in saved["sets"].items()} == {
        "first": [841, 880],
        "second": [881, 920],
    }
    earlier = json.loads((ROOT / "data/paragraph_strength_v1.json").read_bytes())
    assert saved["printed_sharing"] == earlier["printed_sharing"]
    assert saved["printed_price"] == earlier["printed_price"]
    assert saved["bank"][audit.BOUNDED] == earlier["bank"][ps.BOUNDED]


def test_both_sets_validate_read_back_and_account_for_every_paragraph(saved):
    for found in saved["sets"].values():
        assert found["generated"]["seeds"] == 40
        assert found["variants"][audit.BOUNDED]["decision"]["useful"]
        for variant in (audit.BOUNDED, *audit.CANDIDATES):
            made = found["variants"][variant]
            wrote = found["written"][variant]
            assert made["unread"] == 0
            assert made["sharing"]["change"][2] < 0
            assert made["repeated_text"]["change"][0] < 0
            for target in first.TARGETS:
                assert made["decision"]["targets"][target]["passed"]
            assert (
                wrote["rewritten"]
                + wrote["nothing kept does it"]
                + wrote["not read back"]
                == wrote["paragraphs"]
            )
            if variant in (audit.LISTED_RESCUED, audit.CREATURE_BOUNDED):
                assert wrote["rescued"] > 0
            else:
                assert wrote["rescued"] == 0


def test_creature_bounded_zeroes_rewritten_tails_and_lowers_all_overshoots(saved):
    for found in saved["sets"].values():
        st = found["variants"][audit.CREATURE_BOUNDED]["strength"]
        for zero_key in (
            "listed_rewritten_gt_mv1",
            "listed_rewritten_gt_075",
            "listed_rewritten_gt_100",
            "mix_rewritten_gt_mv1",
            "mix_rewritten_gt_075",
            "mix_rewritten_gt_100",
        ):
            assert st[zero_key][f"{audit.CREATURE_BOUNDED}_count"] == 0

        for fall_key in (
            "mix_rewritten_gt_075",
            "mix_rewritten_gt_100",
            "non_listed_11_gt_075",
            "non_listed_11_gt_100",
            "non_listed_actual_gt_100",
            "listed_11_gt_075",
            "listed_11_gt_100",
            "listed_actual_gt_100",
            "all_11_gt_075",
            "all_11_gt_100",
            "all_actual_gt_100",
        ):
            assert st[fall_key]["change"][2] < 0

        drift = found["variants"][audit.CREATURE_BOUNDED]["decision"]["bounded_drift"]
        assert drift["failed"] == []
        assert drift["furthest"]["moved_away"] < 1.0


def test_figures_are_rebuilt_from_saved_results(saved, tmp_path):
    found = rows(saved)
    assert len(found) == 8
    assert [seeds for _, _, seeds, *_ in found[:2]] == [[841, 880], [881, 920]]
    made = figures(tmp_path)
    assert [path.name for path in made] == [
        "creature-strength-bounds.png",
        "creature-strength-kinds.png",
    ]
    assert all(path.stat().st_size > 20_000 for path in made)
