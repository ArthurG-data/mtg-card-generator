import json
import sys
from copy import deepcopy

import pandas as pd
import pytest

from generation import draft_feedback as feedback
from generation.archetype_planner import GUILD_PAIRS
from generation.arrakis import as_slot
from generation.draft_simulation import Pool, run
from scripts import run_poc


def _summary(gu):
    return {
        pair: {
            "seats": 200,
            "independent_plan": gu if pair == "GU" else 0.80,
            "stranded_deck": 0.20,
            "no_payoff": 0.10,
            "short_pool": 0.01,
            "mana_ready": 0.75,
        }
        for pair in (*GUILD_PAIRS, "all")
    }


def _pool():
    design = json.loads(feedback.EXTRA.read_bytes())[0]
    slot = as_slot(dict(design, name="Filler", oracle_text=""))
    slot.update(rarity_name="common", reserved=False)
    df = pd.DataFrame([slot], index=[27])
    return df, {"support": []}, {"pairs": {}, "balance": {"after": {"unchanged": True}}}


@pytest.mark.parametrize(
    "pair,metric,value,reason",
    [
        ("GU", "independent_plan", 0.606, "GU_insufficient_gain"),
        ("BR", "independent_plan", 0.74, "BR_regression"),
        ("BG", "seats", 160, "BG_seat_loss"),
        ("GU", "seats", 20, "insufficient_seats"),
        ("all", "mana_ready", 0.74, "overall_mana_ready"),
        ("all", "short_pool", 0.02, "overall_short_pool"),
        ("all", "stranded_deck", 0.22, "overall_stranded_deck"),
        ("all", "independent_plan", 0.79, "overall_independent_plan"),
    ],
)
def test_regressions_veto_a_swap(pair, metric, value, reason):
    proposed = _summary(0.72)
    proposed[pair][metric] = value
    assert feedback._reject(_summary(0.60), proposed, {"GU"}, 0.7) == reason


@pytest.mark.parametrize("outcome", ["accepted", "rejected"])
def test_honest_validation_and_atomic_changes(monkeypatch, outcome):
    df, plan, profile = _pool()
    original = deepcopy(df)
    calls = []

    def simulate(rows, signs, pods, seed):
        name = rows[0]["card_name"]
        calls.append((name, pods, seed))
        rate = 0.55 if name == "Filler" else 0.75
        if pods == 400 and name != "Filler":
            rate = 0.69 if outcome == "accepted" else 0.54
        return _summary(rate), {name: 0.5}

    monkeypatch.setattr(feedback, "_draft", simulate)
    result = feedback.balance(df, plan, profile, 42, pods=100)
    report = profile["feedback"]
    validation = report["validation"]
    assert report["stop"] == "target_met"
    assert validation["seed"] != report["seed"]
    assert all(c[1:] == (100, report["seed"]) for c in calls[:-2])
    assert calls[-2:] == [
        ("Filler", 400, validation["seed"]),
        (report["rounds"][0]["proposed"]["added"], 400, validation["seed"]),
    ]
    pd.testing.assert_frame_equal(df, original)
    assert validation["final_below_target"] == ["GU"]
    if outcome == "rejected":
        assert not report["accepted"] and not report["changes"]
        assert validation["rejected"] == "GU_insufficient_gain"
        assert result is df and not plan["support"]
        assert profile["balance"]["after"] == {"unchanged": True}
    else:
        assert report["accepted"] and len(report["changes"]) == 1
        assert result.at[27, "card_name"] == plan["support"][0]["name"]
        assert profile["balance"]["after"]["pairs"]["GU"]["enabler"]["count"] == 1


@pytest.mark.parametrize(
    "mode,reason",
    [
        ("locked", "no_safe_improvement"),
        ("sparse", "insufficient_seats"),
        ("healthy", "target_met"),
        ("interaction", "no_safe_improvement"),
    ],
)
def test_no_swaps_leave_original_pool(monkeypatch, mode, reason):
    df, plan, profile = _pool()
    summary = _summary(0.80 if mode == "healthy" else 0.50)
    if mode == "sparse":
        summary["BR"].update(seats=0, independent_plan=None)
    if mode == "locked":
        df.at[27, "reserved"] = True
    if mode == "interaction":
        df.at[27, "oracle_text"] = "When this creature enters, destroy target creature."
    monkeypatch.setattr(feedback, "_draft", lambda *args: (summary, {"Filler": 0.5}))
    assert feedback.balance(df, plan, profile, 42) is df
    assert profile["feedback"]["stop"] == reason
    assert "validation" not in profile["feedback"]


@pytest.mark.parametrize(
    "args",
    [
        ["--balance-pods", "512"],
        ["--auto-balance"],
        ["--theme", "arrakis", "--auto-balance", "--no-phase4"],
        ["--theme", "arrakis", "--auto-balance", "--balance-target", "1.2"],
    ],
)
def test_invalid_cli(monkeypatch, args):
    monkeypatch.setattr(sys, "argv", ["run_poc", *args])
    with pytest.raises(SystemExit) as exc:
        run_poc.main()
    assert exc.value.code == 2


def test_export_replays_accepted_drafts(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "run_poc",
            "--theme",
            "arrakis",
            "--seed",
            "42",
            "--profile-seed",
            "17",
            "--auto-balance",
            "--balance-pods",
            "256",
            "--balance-rounds",
            "1",
            "--profile-out",
            "profile.json",
            "--export-json",
            "cards.json",
            "--show-cards",
            "0",
        ],
    )
    assert run_poc.main() == 0
    profile = json.loads((tmp_path / "profile.json").read_text())
    cards = json.loads((tmp_path / "cards.json").read_text())["data"]
    routes = profile["arrakis"]
    report = routes["feedback"]
    assert profile["valid"] and report["accepted"]
    assert len(report["changes"]) == len(report["rounds"]) == 1
    check = report["validation"]
    assert check["pods"] == 1024
    actual = run(Pool(cards), check["pods"], check["seed"])["summary"]
    for pair, metrics in check["proposed"].items():
        assert {k: actual[pair][k] for k in metrics} == metrics
    audit = routes["balance"]["after"]
    assert not audit["shortages"] and not audit["spice_deviation"]
    final = {c["name"]: c for c in cards}
    assert len(final) == 249
    assert all(c["added"] in final for c in routes["balance"]["changes"])
    assert all(r["card"] in final for r in profile["draft_quality"]["review"])
    swap = report["changes"][0]
    assert swap["removed"] not in final and final[swap["added"]]["art_prompt"]
    assert swap["added"] in audit["pairs"][swap["pair"]][swap["roles"][0]]["cards"]
