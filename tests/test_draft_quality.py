import json
import sys

import pytest

from generation.draft_refinement import (
    assess,
    benchmarks,
    color_evidence,
    corrected_pool,
    load_plan,
    mark_redundant_spells,
)
from models.draft_quality import clean_rules, entry_stats
from models.limited_atlas import load_atlas
from scripts import run_poc
from scripts.color_evidence import compare
from scripts.fit_draft_quality import assess as assess_observed
from scripts.fit_draft_quality import opening_delta


def test_on_color_opportunities_and_sparse_homes():
    homes = ["WU", "UB", "UR", "UG"]
    counts = {(pair, 0): (1000, 120, 60, 30, 15) for pair in homes}
    assert assess_observed(counts, homes, 0)["low"]
    counts["UG", 0] = (20, 1, 0, 0, 0)
    assert assess_observed(counts, homes, 0) is None
    counts["UG", 0] = (300, 250, 125, 50, 25)
    result = assess_observed(counts, homes, 0)
    assert result["specialist"] and not result["low"] and result["preferred"] == ["UG"]
    # A meaningful preference can exist even below the absolute play threshold.
    counts["UG", 0] = (1000, 300, 150, 50, 25)
    result = assess_observed(counts, homes, 0)
    assert result["low"] and result["preferred"] == ["UG"]
    side = compare(counts, "U", "GU", 0)
    assert side["separated"] and side["gap_pp"] == 18
    assert compare(counts, "U", "GU", 1) is None


def test_opening_comparison_excludes_sparse_pairs():
    assert opening_delta({}, ["UB"]) is None
    counts = {("UB", 0): [1100, 1000, 520, 200, 120], ("WU", 0): [200, 100, 40, 10, 0]}
    assert opening_delta(counts, ["UB", "WU"]) == 10


def test_body_estimate_avoids_optional_pumps():
    assert entry_stats(
        "0", "0", "this creature enters with three +1/+1 counters on it."
    ) == (3, 3)
    assert entry_stats(
        1, 2, "if kicked, this creature enters with two +1/+1 counters on it."
    ) == (1, 2)
    assert entry_stats("*", "1", "") is None
    assert clean_rules("Scry 1. (Look (then decide).)") == "scry 1."


def test_calibration_and_historical_discount_do_not_mutate_controls():
    atlas = load_atlas()
    plan, data = load_plan("arrakis")
    corrected = corrected_pool(atlas, plan, data)
    assert sum(r[-1] for r in data["discounts"]) == data["metrics"]["discounted"]
    for code, rarity, t, mv, n in data["discounts"]:
        old = atlas[code]["types"][rarity][t][mv]
        assert 0 < corrected[code]["types"][rarity][t][mv] == old - 0.75 * n
        assert rarity in ["common", "uncommon"] and t != "Land"
    assert corrected["HOU"] == atlas["HOU"]
    b = benchmarks(atlas, plan, data)
    assert (
        "MKM" in b["products"]
        and "HOU" not in b["products"]
        and "MH3" not in b["products"]
    )
    assert b["by_rarity"]["common"]["words"] < b["by_rarity"]["rare"]["words"]
    ev = color_evidence(["LTR", "MKM", "HOU"])
    assert ev["LTR"]["pairs"]["GU"]["common_motifs"] == "Scry payoff"
    for side in ev["LTR"]["pairs"]["GU"]["evidence"]:
        assert side["owned"] >= 50 and side["other_owned"] >= 100
        assert side["rate"] == round(side["used"] / side["owned"], 5)
        assert side["other_rate"] == round(side["other_used"] / side["other_owned"], 5)
    assert ev["MKM"]["pairs"]["BR"]["common_motifs"] == "Suspect"
    assert not ev["HOU"]["draft_sample"]


def test_low_risk_threshold_alone_cannot_remove_specialists():
    plan, data = load_plan("arrakis")
    plan["risk_threshold"] = 0
    targets = benchmarks(load_atlas(), plan, data)["by_rarity"]
    row = {
        "primary_type": "Creature",
        "rarity_name": "common",
        "type_tags": [],
        "colors": ["U"],
        "power": 1,
        "toughness": 1,
        "oracle_text": "Whenever you scry, draw a card.",
        "cmc": 5,
    }
    report = assess(row, plan, data, targets)
    assert report["protected"] and report["high_risk"] and not report["retry"]
    row.update(oracle_text="", cmc=3)
    assert assess(row, plan, data, targets)["retry"]
    row.update(colors=["U", "B"])
    assert not assess(row, plan, data, targets)["retry"]
    row.update(colors=["U"], power=3, toughness=2, oracle_text="Flying")
    assert not assess(row, plan, data, targets)["retry"]


def test_more_restrictive_cost_or_speed_is_not_a_duplicate():
    cards = [
        {
            "primary_type": t,
            "cmc": mv,
            "mana_cost": cost,
            "oracle_text": "Draw two cards.",
        }
        for t, mv, cost in [
            ("Instant", 2, "{1}{U}"),
            ("Instant", 3, "{2}{U}"),
            ("Instant", 3, "{1}{U}{U}"),
            ("Sorcery", 3, "{2}{U}"),
        ]
    ]
    checks = [{"flags": [], "protected": False, "retry": False} for _ in cards]
    mark_redundant_spells(cards, checks)
    assert [c["retry"] for c in checks] == [False, True, False, False]


@pytest.mark.parametrize("phase4", [True, False])
def test_draft_plan_preserves_fixed_slots(tmp_path, monkeypatch, phase4):
    monkeypatch.chdir(tmp_path)
    argv = [
        "run_poc",
        "--draft-plan",
        "arrakis",
        "--seed",
        "42",
        "--profile-seed",
        "17",
        "--show-cards",
        "0",
        "--profile-out",
        "profile.json",
        "--export-json",
        "cards.json",
    ]
    if not phase4:
        argv.append("--no-phase4")
    monkeypatch.setattr(sys, "argv", argv)
    assert run_poc.main() == 0
    profile = json.loads((tmp_path / "profile.json").read_text())
    report = profile["draft_quality"]
    assert profile["valid"] and report["changes"]
    assert report["after"]["retry_slots"] < report["before"]["retry_slots"]
    assert report["after"]["risk_flags"] <= report["before"]["risk_flags"]
    assert len(report["color_evidence"]) == 3
    for change in report["changes"]:
        assert not change["before"]["protected"] and change["reason"]
        if "Cycling" in change["new_rules"]:
            assert change["original_rules"] in change["new_rules"]
    cards = json.loads((tmp_path / "cards.json").read_text())["data"]
    assert len(cards) == 249
    # A no-op callback isolates refinement from the change to historical priors.
    refine = run_poc.refine

    def control(df, plan, *args):
        return refine(df, {**plan, "avoid_draft_filler":False}, *args)

    monkeypatch.setattr(run_poc, "refine", control)
    assert run_poc.main() == 0
    baseline = json.loads((tmp_path / "cards.json").read_text())["data"]
    for candidate, control in zip(cards, baseline, strict=True):
        for field in (
            "name",
            "type_line",
            "mana_cost",
            "colors",
            "rarity",
            "collector_number",
            "is_signpost",
        ):
            assert candidate[field] == control[field]
