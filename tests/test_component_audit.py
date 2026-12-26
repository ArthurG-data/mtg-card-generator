import json
import sys

import numpy as np
import pytest

from generation.keyword_sampler import apply_stat_budget
from models.component_audit import audit_history, inspect_rules, split_products
from models.limited_atlas import load_atlas, training_pool
from scripts import audit_components, run_poc


def test_cost_target_duration_and_unparsed_tail():
    status, known, unknown, markers = inspect_rules(
        "{1}{G}, {T}: Target creature gets +2/+2 until end of turn.\nUnknown clause."
    )
    assert status == "partial"
    assert known == [
        {
            "effect": "pump",
            "cost": "{1}{g}, {t}",
            "target": "target creature",
            "power": "+2",
            "toughness": "+2",
            "duration": "until end of turn",
        }
    ]
    assert {"cost", "duration", "target"} <= markers
    assert unknown == ["unknown clause."]
    assert inspect_rules("Draw a card. Then do something else.")[0] == "marker_only"
    assert inspect_rules("Flying, first strike\nHaste")[0] == "matched"
    assert inspect_rules("Something entirely different.")[0] == "unknown"
    assert inspect_rules(" \n")[0] == "blank"
    status, known, *_ = inspect_rules(
        "When this creature enters, if you control an artifact, draw two cards."
    )
    assert status == "matched"
    assert known[0]["amount"] == 2 and known[0]["condition"] and known[0]["trigger"]


def test_historical_split_and_filters():
    pool = {
        k: {"release": f"202{i}-09-01", "family": "expansion"}
        for i, k in enumerate("ABC")
    }
    pool["D"] = {"release": "2022-01-02", "family": "masters"}
    split = split_products(pool, count=2)
    assert (
        split["development"] == ["A"]
        and split["holdout"] == ["B", "C"]
        and split["later_other"] == ["D"]
    )
    card = {
        "name": "One",
        "code": "A",
        "src": "A",
        "text": "Flying",
        "kw": ["Flying"],
        "color": "U",
        "front": ["Artifact", "Creature"],
        "mv": 3,
        "cost": "{1}{U}{U}",
        "rarity": "common",
        "power": "2",
        "toughness": "1",
        "layout": "normal",
        "nfaces": 1,
        "reprint": 0,
    }
    cards = [
        card,
        dict(card, name="Two", reprint=1),
        dict(card, name="Three", src="B"),
        dict(card, name="Four", nfaces=2),
        dict(card, name="Five", rarity="special"),
    ]
    # Holdout rows need not be present or decoded to build development statistics.
    result = audit_history(pool, {"A": cards}, split)
    assert result["counts"] == {
        "observed": 5,
        "included": 2,
        "insert": 1,
        "multiple_faces": 1,
        "other_rarity": 1,
    }
    assert result["bodies"]["U"]["flying_3"] == 1
    assert result["groups"]["pips"]["2"]["matched"] == 2
    assert result["groups"]["type"]["Creature"]["matched"] == 2
    with pytest.raises(ValueError, match="Duplicate"):
        audit_history(pool, {"A": [card, card]}, split)


def test_frozen_snapshot_denominators():
    summary = json.loads(audit_components.SUMMARY.read_bytes())
    split = summary["split"]
    assert split.pop("legacy_overlap") == ["EOE", "SPM", "TLA"]
    assert split == split_products(training_pool(load_atlas()))
    assert not set(split["development"]) & set(split["holdout"])
    for axis in summary["groups"].values():
        for status, n in summary["status"].items():
            assert sum(bucket.get(status, 0) for bucket in axis.values()) == n
    c = summary["counts"]
    assert c["included"] == sum(summary["status"].values())
    assert (
        c["observed"]
        == c["included"] + c["insert"] + c["other_rarity"] + c["multiple_faces"]
    )


def test_stat_trace_consumes_no_extra_randomness():
    cost = {
        "cmc_interaction_costs": {
            "Trample": {"low_cmc_max": 3, "low_cmc_cost": 5.5, "high_cmc_cost": -0.1}
        },
        "ability_cost_lookup": {"free": 0},
        "expected_feature_cost_by_rarity": {"common": 0.1},
    }
    args = (2, ["Trample"], ["free", "unpriced"], cost, "common", 3)
    left, right = np.random.default_rng(37), np.random.default_rng(37)
    trace = {}
    assert (
        apply_stat_budget(*args, rng=left, trace=trace)
        == apply_stat_budget(*args, rng=right)
        == (1, 5.5)
    )
    assert left.random() == right.random()
    assert trace["reference"] == "rarity"
    assert [t["cost"] for t in trace["terms"]] == [5.5, 0, None]
    assert (
        trace["limited_delta"] == -3 and trace["terms"][0]["source"] == "low_cmc_cost"
    )


@pytest.mark.parametrize(
    "args", [["--theme", "arrakis", "--profile-seed", "17"], ["--no-phase4"]]
)
def test_trace_matches_uninstrumented_export(tmp_path, monkeypatch, args):
    monkeypatch.chdir(tmp_path)
    cmd = [
        "run_poc",
        "--seed",
        "11",
        "--export-json",
        "cards.json",
        "--output",
        "set.csv",
        "--show-cards",
        "0",
        *args,
    ]
    monkeypatch.setattr(sys, "argv", cmd)
    assert run_poc.main() == 0
    baseline = [(tmp_path / p).read_bytes() for p in ("cards.json", "set.csv")]
    monkeypatch.setattr(sys, "argv", cmd + ["--budget-out", "trace.json"])
    assert run_poc.main() == 0
    assert baseline == [(tmp_path / p).read_bytes() for p in ("cards.json", "set.csv")]
    trace = json.loads((tmp_path / "trace.json").read_bytes())
    assert trace["changes"]["sample"] == len(trace["cards"]) == 249
    for card, export in zip(
        trace["cards"], json.loads(baseline[0])["data"], strict=True
    ):
        state = card["history"][-1]["design"]
        assert card["collector_number"] == export["collector_number"]
        assert (
            state["name"] == export["name"] and state["rules"] == export["oracle_text"]
        )
        assert card["available_budget"] is None and card["spent"] is None
        if state["authored"]:
            assert state["stat_model"] is None
    if "--theme" in args:
        assert trace["changes"]["refine"] > 0 and trace["changes"]["support"] > 0
        assert any(
            c["history"][0]["design"]["stat_model"]
            and c["history"][-1]["design"]["authored"]
            for c in trace["cards"]
        )
    summary = json.loads(audit_components.SUMMARY.read_bytes())
    trace["cards"][0]["history"][0]["design"]["rules"] = "</script><bad>"
    page = audit_components.review(summary, trace)
    assert "<bad>" not in page and "/*AUDIT_DATA*/" not in page
    item = next(
        c["history"][0]["design"]
        for c in trace["cards"]
        if c["history"][0]["design"]["stat_model"]
    )
    item["stat_model"]["adjusted"] += 1
    with pytest.raises(ValueError, match="does not reconcile"):
        audit_components.review(summary, trace)
