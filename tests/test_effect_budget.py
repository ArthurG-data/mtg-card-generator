import json
from random import Random

import pandas as pd
import pytest

from generation.budget_builder import BudgetBuilder, choose
from generation.budget_trace import snapshot
from generation.effect_budget import EffectBudget
from generation.validators import validate_generated_set
from models.joint_affordability import reconcile
from models.rules_budget import RULES
from models.starting_size import counters

COUNTER = "When this creature enters, put a +1/+1 counter on this creature."
TOKEN = "When this creature enters, create a 1/1 green Saproling creature token."
DRAW = "When this creature enters, draw a card."


def card(text=COUNTER, tags=("counters",), cost="{2}{G}"):
    return {
        "oracle_text": text,
        "abilities": list(tags),
        "mana_cost": cost,
        "rarity_name": "common",
        "keywords": [],
        "colors": ["G"],
        "power": 2,
        "toughness": 2,
        "stats": 4,
        "color": "G",
        "kit_stat_cost": 0.0,
        "type_line": "Creature — Elf",
        "card_name": "Sprout",
        "cmc": 3,
        "primary_type": "Creature",
        "loyalty": None,
        "type_tags": [],
        "_stat_trace": None,
    }


@pytest.fixture(scope="module")
def pilot():
    return EffectBudget(2024)


def test_explicit_and_unrelated_effects_are_unchanged(pilot):
    baseline = BudgetBuilder(2024, setting=RULES)
    for c in [
        card(COUNTER, ("self_etb", "counters")),
        card("Flying", ()),
        card("Unrelated.", ("counters",)),
        card(cost="{X}{G}"),
    ]:
        assert pilot.build(c, "seed") == baseline.build(c, "seed")


@pytest.mark.parametrize(
    ("line", "payload"), [(DRAW, "draw"), (TOKEN, "tokens"), (COUNTER, "counters")]
)
def test_affordability_and_trace(pilot, line, payload):
    c = card(line, (payload,))
    found = set()
    for seed in range(40):
        r = pilot.build(c, seed)
        assert r == pilot.build(c, seed)
        assert r["attempts"] == 1
        pick = r["selection"]
        ledger = r["ledger"]
        reconcile(ledger)
        assert ledger["remainder"] == 0
        allowance = choose(
            pilot._budget(
                {
                    "mv": 3,
                    "pips": "G",
                    "rarity": "common",
                    "frame": "Creature",
                    "family": "expansion",
                }
            )["probabilities"],
            Random(seed),
        )
        assert ledger["starting_allowance"] == allowance == pick["allowance"]
        assert pick["proposed"] == [payload]
        assert pick["chosen"] in [
            item["name"] for item in pick["candidates"] if item["status"] == "built"
        ]
        assert counters(pick["text"]).on_entry(*r["body"]) == (
            ledger["power"],
            ledger["toughness"],
        )
        assert len(pick["tags"]) == len(set(pick["tags"]))
        assert json.dumps(r, allow_nan=False)
        found.add(pick["chosen"])
    assert any(payload in choice for choice in found)


def test_unrelated_lines_and_explicit_pair_survive(pilot):
    line = "When this creature dies, draw a card."
    c = card("Flying\n" + line + "\n" + TOKEN, ("dies", "draw", "tokens"), "{4}{G}")
    c["keywords"] = ["Flying"]
    for seed in range(8):
        pick = pilot.build(c, seed)["selection"]
        assert line in pick["text"].splitlines()
        assert pick["text"].startswith("Flying\n")
        assert {"dies", "draw"} <= set(pick["tags"])
        assert pick["proposed"] == ["tokens"]


def test_only_a_replacement_can_save_a_zero_zero():
    c = card("This creature enters with a +1/+1 counter on it.")
    c.update(power=0, toughness=0, stats=0)
    assert validate_generated_set(pd.DataFrame([c])).is_valid
    for text in (
        COUNTER,
        "This creature enters with a +1/+1 counter on it if you control a Forest.",
        "",
    ):
        assert not validate_generated_set(
            pd.DataFrame([{**c, "oracle_text": text}])
        ).is_valid


def test_trace_checks_both_body_and_rendered_counters(pilot, monkeypatch):
    from generation import effect_budget

    transfer = next(
        o for o in effect_budget.menu(["G"], 3, "common") if o.starting_counter
    )
    monkeypatch.setattr(effect_budget, "menu", lambda *args: [transfer])
    row = pilot.apply(pd.DataFrame([card()]), 3, trace=True).iloc[0].to_dict()
    trace = row["_stat_trace"]
    assert snapshot(row)["stat_model"] == trace
    assert trace["selection"]["entry_counters"] == 1
    assert "enters larger" not in trace["rules"]["items"]
    assert "dies: grow others" in trace["rules"]["items"]
    with pytest.raises(ValueError):
        snapshot({**row, "oracle_text": COUNTER})
    with pytest.raises(ValueError):
        snapshot({**row, "power": row["power"] + 1})


def test_decline_when_even_the_retained_abilities_do_not_fit(pilot, monkeypatch):
    monkeypatch.setattr(
        pilot, "_budget", lambda slot: {"probabilities": {1: 1.0}, "mean": 1}
    )
    c = card("Trample\n" + TOKEN, ("tokens",))
    c.update(keywords=["Trample"], _stat_trace={"previous": True})
    df = pd.DataFrame([c])
    r = pilot.apply(df, 4, trace=True).iloc[0]
    assert r.oracle_text == c["oracle_text"] and r.abilities == c["abilities"]
    assert r._stat_trace["kept_because"] == "cannot_pay"
    assert r._stat_trace["previous"]
    declined = r._stat_trace["declined_selection"]
    assert declined["allowance"] == 1
    assert all(t["status"] == "cannot_pay" for t in declined["candidates"])


def test_constraints_filter_the_entire_menu(pilot):
    c = card("Defender\n" + COUNTER)
    c.update(colors=["R"], mana_cost="{2}{R}", keywords=["Defender"])
    pick = pilot.build(c, "color")["selection"]
    assert all(
        "draw" not in b["name"] and "attack" not in b["name"]
        for b in pick["candidates"]
    )
    assert pick["effective_body"] == [
        pick["printed_body"][i] + pick["entry_counters"] for i in (0, 1)
    ]


def test_duplicate_fallback_and_rare_premium_keep_existing_behavior(pilot):
    base = BudgetBuilder(2024, setting=RULES)
    duplicated = card(COUNTER + "\n" + COUNTER)
    assert pilot.build(duplicated, 3) == base.build(duplicated, 3)
    rare = {**card(), "rarity_name": "rare"}
    assert EffectBudget(2024, {"rare": 2}).build(rare, "x") == BudgetBuilder(
        2024, {"rare": 2}, RULES
    ).build(rare, "x")


def test_audit_matches_by_original_or_final_text():
    from scripts.audit_effect_budget import distance, measure

    made = measure(
        "This creature enters with a +1/+1 counter on it.\n" + TOKEN, 0, 0, 3
    )
    assert made["board"] == 4 and made["body"] == 2
    assert measure(COUNTER, 0, 0, 2) is None
    made["original"] = "old"
    real = [{"cell": "old", "body": 2, "board": 2}] * 5 + [
        {"cell": made["cell"], "body": 4, "board": 4}
    ] * 5
    assert distance([made], real)["body"]["bias"] == 0
    assert distance([made], real, freeze=False)["body"]["bias"] == -2
    assert distance([made], []) == {"matched": 0}


def test_one_point_buys_only_a_body_even_with_multiple_proposals(pilot, monkeypatch):
    monkeypatch.setattr(
        pilot, "_budget", lambda slot: {"probabilities": {1: 1.0}, "mean": 1}
    )
    c = card(COUNTER + "\n" + DRAW + "\n" + TOKEN, ("counters", "draw", "tokens"))
    result = pilot.build(c, 1)
    pick = result["selection"]
    assert set(pick["proposed"]) == set(c["abilities"])
    assert pick["chosen"] == "body"
    assert pick["text"] == "" and pick["tags"] == []
    assert result["attempts"] == 1 and result["body"] == [0, 1]
    assert {o["name"] for o in pick["candidates"] if o["status"] == "built"} == {"body"}
