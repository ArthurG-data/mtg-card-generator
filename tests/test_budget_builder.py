import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from generation.budget_builder import MIN_CARDS, BudgetBuilder
from generation.budget_trace import snapshot
from generation.set_generator import sample_set_with_stats
from models.creature_size import read_text, text_price
from models.joint_affordability import reconcile
from models.rarity_model import RarityModel
from scripts.audit_generator_budget import distance, matched_gap
from scripts.run_poc import load_poc_models

ROOT = Path(__file__).resolve().parents[1]
STUDY = json.loads((ROOT / "data/generator_budget_v1.json").read_bytes())
BODY = {"power", "toughness", "stats", "kit_stat_cost", "_stat_trace"}


@pytest.fixture(scope="module")
def builder():
    return BudgetBuilder()


@pytest.fixture(scope="module")
def sampling():
    bundle = load_poc_models()
    return {
        "rarity_counts": RarityModel().calculate_rarity_counts(120),
        "primary_model": bundle["primary_model"],
        "combo_models": bundle["combo_model"],
        "cmc_model": bundle["cmc_model"],
        "stats_model": bundle["stat_model"],
        "power_share_config": bundle["power_share_model"],
        "keyword_model": bundle["keyword_model"],
        "cost_model": bundle["cost_model"],
        "color_model": bundle["color_model"],
        "mana_cost_model": bundle["mana_cost_model"],
        "trace_budget": True,
    }


def card(cost="{2}{G}", text="", rarity="common", abilities=()):
    return {
        "mana_cost": cost,
        "oracle_text": text,
        "rarity_name": rarity,
        "abilities": list(abilities),
    }


def test_only_bodies_change(sampling, builder):
    plain, first, again = (
        sample_set_with_stats(
            **sampling, rng=np.random.default_rng(7), budget_builder=b
        )
        for b in (None, builder, builder)
    )
    same = [c for c in plain if c not in BODY]
    pd.testing.assert_frame_equal(plain[same], first[same])
    pd.testing.assert_frame_equal(first, again)
    assert (plain["stats"].dropna() != first["stats"].dropna()).any()
    assert "creature_budget" not in plain.attrs
    built = 0
    for idx, r in first.iterrows():
        trace = r["_stat_trace"]
        if trace is not None and "ledger" in trace:
            built += 1
            reconcile(trace["ledger"])
            assert trace["ledger"]["remainder"] == 0
            assert trace["body"] == [r["power"], r["toughness"]]
            assert r["rarity_name"] in ("common", "uncommon")
        elif trace is not None:
            assert r["power"] == plain.at[idx, "power"]
            assert r["toughness"] == plain.at[idx, "toughness"]
            assert trace["kept_because"] in ("no_budget", "too_few_printed")
    assert built == first.attrs["creature_budget"]["built"] > 0


def test_a_ledger_must_match_the_printed_body(sampling, builder):
    frame = sample_set_with_stats(
        **sampling, rng=np.random.default_rng(7), budget_builder=builder
    )
    row = next(
        r
        for r in frame.to_dict("records")
        if r["_stat_trace"] is not None and "ledger" in r["_stat_trace"]
    )
    snapshot(row)
    with pytest.raises(ValueError, match="printed body"):
        snapshot({**row, "power": row["power"] + 1})


def test_budgets_need_finished_cards(sampling, builder):
    with pytest.raises(ValueError, match="rules text"):
        sample_set_with_stats(
            **sampling,
            rng=np.random.default_rng(7),
            synthesize_cards=False,
            budget_builder=builder,
        )


def test_rares_need_an_explicit_premium(builder):
    assert builder.build(card(rarity="rare"), "s") == {"status": "no_budget"}
    paid = BudgetBuilder(premiums={"rare": 2})
    rare, common = (
        [paid.build(card(rarity=r), str(i))["ledger"] for i in range(200)]
        for r in ("rare", "common")
    )
    assert {x["designer_bonus"] for x in rare} == {2}
    totals = [np.mean([x["power"] + x["toughness"] for x in y]) for y in (rare, common)]
    assert totals[0] - totals[1] == pytest.approx(2)
    assert paid.build(card(rarity="mythic"), "s") == {"status": "no_budget"}


@pytest.mark.parametrize(
    "premiums", [{"common": 1}, {"rare": -1}, {"rare": float("nan")}]
)
def test_bad_premiums_are_rejected(premiums):
    with pytest.raises(ValueError):
        BudgetBuilder(premiums=premiums)


def test_costs_without_evidence_keep_their_body(builder):
    assert builder.printed[8] >= MIN_CARDS > builder.printed[9]
    assert builder.build(card("{7}{G}"), "s")["status"] == "built"
    assert builder.build(card("{8}{G}"), "s") == {"status": "too_few_printed"}
    for cost in ("{X}{G}", "", None):
        assert builder.build(card(cost), "s") == {"status": "unsupported_cost"}


def test_text_and_abilities_are_paid_for(builder):
    slot = {"mv": 3, "pips": "G", "rarity": "common"}

    def prices(text):
        return text_price(builder.coef, slot, builder.year, *read_text(text))

    assert prices("") == {}
    assert prices("Flying")["abilities"] > 0
    assert prices("Defender")["abilities"] < 0
    both, one = prices("Flying, vigilance"), prices("Flying")
    assert both["abilities"] >= one["abilities"]
    # Extra text never makes a body larger.
    long = " ".join(["word"] * 40)
    assert prices(long)["rules_text"] >= 0


def test_attackers_have_power(builder):
    for i in range(300):
        result = builder.build(
            card("{W}", "First strike", abilities=["first strike"]), str(i)
        )
        assert result["status"] != "built" or result["body"][0] >= 1


def test_command_line_options(tmp_path):
    def run(*args):
        return subprocess.run(
            [sys.executable, ROOT / "scripts/run_poc.py", "--size", "60", *args],
            capture_output=True,
            check=False,
            text=True,
            cwd=ROOT,
        )

    alone = run("--budget-premium", "rare=1")
    assert alone.returncode == 2 and "--creature-budget" in alone.stderr
    bad = run("--creature-budget", "--budget-premium", "common=1")
    assert bad.returncode == 2 and "rare or mythic" in bad.stderr
    out = tmp_path / "budget.json"
    good = run(
        "--creature-budget",
        "--budget-out",
        str(out),
        "--output",
        str(tmp_path / "set.csv"),
    )
    assert good.returncode == 0, good.stdout + good.stderr
    assert "Creature budgets built" in good.stdout
    report = json.loads(out.read_text())
    whole = [c for c in report["cards"] if c["coverage"] == "whole_card"]
    assert whole
    for c in whole:
        assert c["remaining"] == 0 and c["spent"] == c["available_budget"]


def test_matching_compares_like_with_like():
    def rows(pt, words):
        return [{"mv": 2, "flying": False, "words": words, "pt": pt}] * 6

    assert distance([2, 4], [3, 3]) == pytest.approx(1)
    printed = rows(4, 0) + rows(3, 20)
    assert matched_gap(rows(4, 0) + rows(3, 20), printed)["gap"] == 0
    # The averages agree, but each kind of card has the wrong size.
    assert matched_gap(rows(3, 0) + rows(4, 20), printed)["gap"] == 1


def test_published_comparison():
    assert STUDY["same_cards"]
    status = STUDY["status"]
    assert not any(k.endswith("invalid") for k in status)
    assert {k for k in status if k.startswith("budget_") and "valid" not in k} == {
        "budget_built",
        "budget_no_budget",
        "budget_too_few_printed",
    }
    late, early = (STUDY["advantage"][k]["distance"] for k in ("2024", "2020"))
    assert late["range_90"][0] > 0
    assert early["range_90"][0] < 0 < early["range_90"][1]
    flying = {k: v["value"] for k, v in STUDY["effects"]["flying"].items()}
    assert abs(flying["budget_2024"] - flying["printed"]) < 0.1
    assert flying["current"] - flying["printed"] > 0.3
