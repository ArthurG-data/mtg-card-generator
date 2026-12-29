import pytest

from generation.budget_builder import BudgetBuilder
from models.creature_size import CURRENT
from models.rules_budget import RULES


@pytest.fixture(scope="module")
def builder():
    return BudgetBuilder(setting=RULES)


def build(builder, text, color="U"):
    return builder.build(
        {
            "mana_cost": "{3}{" + color + "}",
            "oracle_text": text,
            "rarity_name": "common",
            "abilities": [],
        },
        "test",
    )


def test_reader_keeps_each_scry_and_does_not_price_reminder_text(builder):
    result = build(
        builder,
        "Flying (This creature can't be blocked except by creatures with flying or reach.)\nWhen this creature enters, scry 1, then scry 2, then scry 3.",
    )
    assert result["abilities"] == ["flying"]
    assert "rules" in result
    assert [
        (c["when"], c["effect"], c["amount"]) for c in result["rules"]["effects"]
    ] == [("enters", "scry", 1), ("enters", "scry", 2), ("enters", "scry", 3)]
    assert (
        build(builder, "Flying (This creature has flying.)")["prices"]
        == build(builder, "Flying")["prices"]
    )


def test_costs_are_bound_to_their_own_effect(builder):
    result = build(
        builder,
        "{2}, {T}, Discard a card: Draw two cards.\nSacrifice this creature: You gain 3 life.",
    )
    a, b = result["rules"]["effects"]
    assert (a["effect"], a["amount"], a["often"], a["pays"]) == (
        "draw",
        2,
        "repeat",
        {"mana": 2, "tap": 1, "discard": 1},
    )
    assert (b["effect"], b["amount"], b["often"], b["pays"]) == (
        "gain life",
        3,
        "once",
        {"sacrifice itself": 1},
    )


def test_ability_word_is_not_a_leveled_keyword(builder):
    rules = build(
        builder,
        "Toxic spores — At the beginning of your end step, each opponent loses 3 life.",
    )["rules"]
    assert not rules["keywords"]
    assert rules["effects"][0]["effect"] == "damage player"


def test_open_and_unread_text_are_visible(builder):
    rules = build(
        builder, "When this creature enters, scry X.\nWeave a constellation."
    )["rules"]
    assert rules["effects"][0]["variable"]
    assert rules["unread"] == ["weave a constellation."]
    assert "scry" in " ".join(rules["unpriced"])


@pytest.mark.parametrize(
    "lines",
    [
        ["Scry 1.", "Scry 2.", "Scry 3."],
        ["Draw a card.", "Draw two cards.", "Draw three cards."],
        ["You gain 1 life.", "You gain 3 life."],
        [
            "Create a 1/1 white Soldier creature token.",
            "Create a 4/4 white Soldier creature token.",
        ],
        ["Ward {1}", "Ward {2}", "Ward {3}"],
        ["Toxic 1", "Toxic 2"],
    ],
)
def test_more_never_costs_less(builder, lines):
    def quote(line):
        text = (
            "When this creature enters, " + line.lower() if line.endswith(".") else line
        )
        r = build(builder, text)
        assert "rules" in r
        return r["prices"]["rules_text"]

    prices = list(map(quote, lines))
    assert prices == sorted(prices)
    if lines[0].startswith(("Draw", "Create", "Scry")):
        assert prices[-1] > prices[0]


def test_token_size_includes_count(builder):
    a, b = [
        build(
            builder,
            "When this creature enters, create "
            + n
            + " white Soldier creature tokens.",
        )
        for n in ("two 1/1", "a 2/2")
    ]
    assert a["rules"]["effects"][0]["amount"] == 4
    assert a["prices"] == b["prices"]


def test_flying_price_varies_by_color_only_in_new_model(builder):
    def price(b, c):
        return build(b, "Flying", c)["prices"]["abilities"]

    old = BudgetBuilder(setting=CURRENT)
    assert price(old, "U") == pytest.approx(price(old, "B"))
    assert price(builder, "U") + 0.01 < price(builder, "B")


def test_keyword_payments_and_unknown_amounts_remain_distinct(builder):
    paid = build(builder, "Flying, ward—Pay 3 life.")["rules"]
    assert paid["keywords"][1]["pays"] == {"life": 3}
    assert paid["unpriced"]
    assert "amount: ward" not in paid["items"]
    for text in (
        "Ward {X}",
        "When this creature enters, create an X/X green Ooze creature token.",
    ):
        r = build(builder, text)["rules"]
        assert r["unpriced"] and not any(k.startswith("amount:") for k in r["items"])


def test_cycling_goes_in_the_other_direction(builder):
    one, three = (
        build(builder, "Cycling {" + n + "}")["prices"]["rules_text"]
        for n in ("1", "3")
    )
    assert one > three >= 0


def test_unread_and_costs_reconcile(builder):
    for text in (
        "When this creature enters, draw two cards.",
        "Flying, ward {2}",
        "Weave a constellation.",
        "{T}: Add {G}.",
    ):
        r = build(builder, text)
        assert sum(r["rules"]["items"].values()) == pytest.approx(
            r["prices"]["rules_text"]
        )
        assert r["ledger"]["remainder"] == 0


def test_unseen_levels_report_lack_of_evidence(builder):
    r = build(builder, "Toxic 6")["rules"]
    assert r["evidence"]["amount: toxic"] == {"cards": 25, "exact": 1}
    early = build(BudgetBuilder(year=2020, setting=RULES), "Toxic 6")["rules"]
    assert "amount: toxic" in early["unpriced"]


def test_ward_without_a_supported_slope_still_pays_for_protection(builder):
    r = build(builder, "Ward {2}")
    assert r["prices"]["rules_text"] > 0
    assert r["rules"]["evidence"]["amount: ward"] == {"cards": 29, "exact": 20}
    if not r["rules"]["items"]["amount: ward"]:
        assert "amount: ward" in r["rules"]["unpriced"]


def test_a_higher_activation_cost_cannot_raise_the_price(builder):
    for effect in (
        "Draw two cards.",
        "You gain 3 life.",
        "Scry 2.",
        "Create a 1/1 white Soldier creature token.",
    ):
        cheap, expensive = [
            build(builder, "{" + n + "}, {T}: " + effect)["prices"]["rules_text"]
            for n in ("1", "5")
        ]
        assert expensive <= cheap


def test_a_conditional_payment_is_not_a_discard_effect(builder):
    paid = build(
        builder,
        "When this creature enters, you may discard a card. If you do, draw a card.",
    )["rules"]["effects"]
    assert len(paid) == 1 and paid[0]["pays"] == {"discard": 1}
    loot = build(
        builder, "When this creature enters, draw a card, then discard a card."
    )["rules"]["effects"]
    assert [c["effect"] for c in loot] == ["draw", "discard your own"]
    assert not loot[0]["pays"]


def test_an_investigation_is_not_an_immediate_card(builder):
    result = build(builder, "When this creature enters, investigate.")
    assert result["rules"]["effects"][0]["effect"] == "investigate"
    assert "amount: draw" not in result["rules"]["items"]


def test_bundled_rows_and_held_out_forecasts():
    import json

    from scripts.audit_rules import SUMMARY, backtest

    saved = json.loads(SUMMARY.read_bytes())
    actual = backtest()["2020_onward"]
    assert actual["all"]["cards"] == 2317
    for setting, loss in actual["all"]["error"].items():
        # The fit differs by about one part in a million between CI runners.
        assert loss == pytest.approx(
            saved["periods"]["2020_onward"]["all"]["error"][setting], rel=1e-5
        )
    assert actual["all"]["error"]["rules"] < actual["all"]["error"]["words"]
    assert saved["generated"]["same_cards"]
    assert saved["generated"]["status"]["rules_valid"] == 40


def test_reader_matches_catalogue_levels():
    import json

    from models.rules_budget import DATA

    table = json.loads(DATA.read_bytes())
    for name, n in (("toxic", 25), ("ward", 32), ("surveil", 42)):
        assert table["matches"][name] == {"catalogue": n, "read": n, "both": n}


def test_cli_keeps_previous_budget_and_exports_rule_details_only_on_request(tmp_path):
    import json
    import subprocess
    import sys
    from pathlib import Path

    assert BudgetBuilder().sizes.setting == CURRENT
    path = tmp_path / "budget.json"
    root = Path(__file__).resolve().parents[1]
    subprocess.run(
        [
            sys.executable,
            root / "scripts/run_poc.py",
            "--seed",
            "42",
            "--size",
            "60",
            "--rules-budget",
            "--budget-out",
            path,
        ],
        cwd=root,
        check=True,
        capture_output=True,
    )
    report = json.loads(path.read_bytes())
    assert report["settings"]["creature_budget"]["setting"] == RULES
    cards = [r for r in report["cards"] if r["coverage"] == "whole_card"]
    assert cards and all(c["remaining"] == 0 for c in cards)
    assert any(
        c["history"][-1]["design"]["stat_model"]["rules"]["effects"] for c in cards
    )
