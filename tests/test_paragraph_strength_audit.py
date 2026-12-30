"""Tests on the saved paragraph-strength audit and its figures."""

import json
from pathlib import Path

import pytest

from scripts import audit_listed_effects as first
from scripts import audit_listed_sound as sound
from scripts import audit_pair_weights_confirmation as confirmation
from scripts import audit_paragraph_strength as audit
from scripts.paragraph_strength_figures import figures, rows

ROOT = Path(__file__).resolve().parents[1]
SAVED = "data/paragraph_strength_v1.json"


@pytest.fixture(scope="module")
def saved():
    return json.loads((ROOT / SAVED).read_bytes())


def test_agreed_requires_every_criterion_on_every_set():
    def bundle(near_ok, priced_ok, bounded_ok):
        return {
            "variants": {
                audit.NEAR_V: {"decision": {"criteria": {"c": near_ok}}},
                audit.PRICED: {"decision": {"criteria": {"c": priced_ok}}},
                audit.BOUNDED: {"decision": {"criteria": {"c": bounded_ok}}},
            }
        }

    found = audit.agreed(
        {"first": bundle(True, True, True), "second": bundle(False, True, True)}
    )
    assert not found[audit.NEAR_V]["useful"]
    assert found[audit.NEAR_V]["failed"] == ["c"]
    assert found[audit.PRICED]["useful"]
    assert found[audit.BOUNDED]["useful"]


def test_saved_verdict_only_bounded_passes(saved):
    near = saved["decision"][audit.NEAR_V]
    priced = saved["decision"][audit.PRICED]
    bounded = saved["decision"][audit.BOUNDED]

    assert bounded["useful"]
    assert bounded["failed"] == []

    assert not near["useful"]
    assert "no common kind moved away from wider by > 1" in near["failed"]
    assert "zero rewritten paragraphs priced above +0.75 at 1/1" in near["failed"]
    assert "listed creatures priced above +0.75 at 1/1 fell" in near["failed"]

    assert not priced["useful"]
    assert priced["failed"] == ["zero rewritten paragraphs printed above mv + 1"]


def test_saved_results_use_saved_weights_same_bank_and_fresh_drafts(saved):
    merged = confirmation.first()["weights"]["values"]
    assert saved["weights"] == {"source": confirmation.FIRST, "values": merged}
    assert {k: v["seeds"] for k, v in saved["sets"].items()} == {
        "first": [761, 800],
        "second": [801, 840],
    }
    earlier = json.loads((ROOT / "data/listed_effects_sound_v1.json").read_bytes())
    assert saved["printed_sharing"] == earlier["printed_sharing"]
    assert saved["bank"][audit.WIDER] == earlier["bank"][sound.WIDER]
    assert saved["bank"][audit.BOUNDED] == saved["bank"][audit.WIDER]


def test_both_sets_validate_read_back_and_account_for_every_paragraph(saved):
    for found in saved["sets"].values():
        assert found["generated"]["seeds"] == 40
        assert found["variants"][audit.WIDER]["decision"]["useful"]
        for variant in audit.LISTED:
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


def test_bounded_zeroes_both_rewritten_tails_and_lowers_all_listed_overshoots(saved):
    for found in saved["sets"].values():
        st = found["variants"][audit.BOUNDED]["strength"]
        assert st["rewritten_gt_mv1"][f"{audit.BOUNDED}_count"] == 0
        assert st["rewritten_gt_mv1"]["change"][2] < 0
        assert st["rewritten_gt_075"][f"{audit.BOUNDED}_count"] == 0
        assert st["rewritten_gt_075"]["change"][2] < 0
        assert st["rewritten_gt_100"][f"{audit.BOUNDED}_count"] == 0
        assert st["listed_11_gt_075"]["change"][2] < 0
        assert st["listed_11_gt_100"]["change"][2] < 0
        assert st["listed_actual_gt_100"]["change"][2] < 0

        drift = found["variants"][audit.BOUNDED]["decision"]["wider_drift"]
        assert drift["failed"] == []
        assert drift["furthest"]["moved_away"] < 1.0


def test_figures_are_rebuilt_from_saved_results(saved, tmp_path):
    found = rows(saved)
    assert len(found) == 8
    assert [seeds for _, _, seeds, *_ in found[:2]] == [[761, 800], [801, 840]]
    made = figures(tmp_path)
    assert [path.name for path in made] == [
        "paragraph-strength-bounds.png",
        "paragraph-strength-kinds.png",
    ]
    assert all(path.stat().st_size > 20_000 for path in made)
