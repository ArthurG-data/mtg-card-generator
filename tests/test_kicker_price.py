import json
from pathlib import Path

import pytest

from scripts import audit_kicker_price as audit
from scripts.kicker_figures import figures
from scripts.kicker_price import (
    FITS,
    KINDS,
    MINIMUM,
    Versions,
    forecasts,
    line,
    mana,
    plain_text,
    spell_price,
    spell_text,
    versions,
)

ROOT = Path(__file__).resolve().parents[1]
GROW = "if this creature was kicked, it enters with two +1/+1 counters on it."
STRANGE = (
    "kicker {2}\nif this creature was kicked, it enters with a +1/+1 counter"
    " on it and with a strange new rule."
)
ENTRY = "when this creature enters, if it was kicked, draw a card."


def card(text, kw=("Kicker",), power="2", toughness="2"):
    return {"text": text, "kw": list(kw), "power": power, "toughness": toughness}


@pytest.fixture(scope="module")
def saved():
    return json.loads((ROOT / "data/kicker_price_v1.json").read_bytes())


@pytest.mark.parametrize(
    ("cost", "expected"),
    [("{2}", 2), ("{1}{g}", 2), ("{g}{g}", 2), ("{2/u}", 1), ("{10}{r}", 11)],
)
def test_a_kicker_cost_counts_generic_mana_and_one_per_other_symbol(cost, expected):
    assert mana(cost) == expected


def test_a_kick_that_grows_the_body_moves_the_counters_onto_the_kicked_card():
    made = versions(card(f"kicker {{2}}{{g}}\n{GROW}"))

    assert isinstance(made, Versions)
    assert (made.cost, made.kind, made.effect) == (3, "body", None)
    assert made.plain["text"] == ""
    assert made.plain["kw"] == []
    assert (made.plain["power"], made.plain["toughness"]) == ("2", "2")
    assert made.kicked["text"] == ""
    assert (made.kicked["power"], made.kicked["toughness"]) == ("4", "4")


def test_a_keyword_granted_by_the_kick_joins_the_keyword_line():
    grown = (
        "if this creature was kicked, it enters with a +1/+1 counter on it"
        " and with flying."
    )
    made = versions(
        card(f"vigilance\nkicker {{3}}\n{grown}", kw=("Vigilance", "Kicker"))
    )
    alone = versions(card(f"kicker {{3}}\n{grown}"))

    assert made.plain["text"] == "vigilance"
    assert made.plain["kw"] == ["Vigilance"]
    assert made.kicked["text"] == "vigilance, flying"
    assert made.kicked["kw"] == ["Vigilance", "Flying"]
    assert (made.kicked["power"], made.kicked["toughness"]) == ("3", "3")
    assert alone.kicked["text"] == "flying"


def test_a_kicked_entry_effect_loses_its_condition_and_leaves_the_plain_card():
    made = versions(
        card(f"flying\nkicker {{1}}{{u}}\n{ENTRY}", kw=("Flying", "Kicker"))
    )

    assert (made.cost, made.kind, made.effect) == (2, "effect", "draw a card.")
    assert made.plain["text"] == "flying"
    assert made.kicked["text"] == "flying\nwhen this creature enters, draw a card."
    assert made.kicked["kw"] == ["Flying"]
    assert (made.kicked["power"], made.kicked["toughness"]) == ("2", "2")


def test_reminder_free_lines_with_uneven_spacing_are_still_read():
    made = versions(card(f"  kicker   {{2}}  \n\n  {ENTRY}  "))

    assert made.cost == 2
    assert made.effect == "draw a card."


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        (f"multikicker {{1}}{{g}}\n{GROW}", "multikicker"),
        (f"kicker {{1}}{{g}} and/or {{2}}{{u}}\n{ENTRY}", "two costs"),
        (f"kicker {{x}}\n{ENTRY}", "variable cost"),
        (f"kicker—sacrifice a land.\n{ENTRY}", "cost is not mana"),
        (
            "kicker {2}\nwhen you cast this spell, if it was kicked, draw a card.",
            "changes a cast trigger",
        ),
        (
            "kicker {2}\nas long as this creature was kicked, it has flying.",
            "kick not read",
        ),
        ("kicker {2}\nflying", "kick not read"),
        (
            STRANGE,
            "kick not read",
        ),
        (f"kicker {{2}}\n{GROW}\n{ENTRY}", "body and effect"),
    ],
)
def test_a_kicker_outside_the_sample_gives_its_reason(text, reason):
    assert versions(card(text)) == reason


def test_spell_text_drops_reminders_and_who_deals_the_damage():
    creature = "This creature deals 2 damage to any target. (It can hit players.)"
    spell = "this spell deals 2 damage  to any target."

    assert spell_text(creature) == "source deals 2 damage to any target."
    assert spell_text(creature) == spell_text(spell)
    assert spell_text("It deals 3 damage to it.") == "source deals 3 damage to it."
    assert spell_text("~ deals 2 damage to any target.") == spell_text(spell)
    assert spell_text("Draw a card. ~ deals 1 damage to you.") == (
        "draw a card. source deals 1 damage to you."
    )
    assert (
        spell_text("Target creature deals 2 damage.")
        == "target creature deals 2 damage."
    )


def test_the_spell_price_is_the_median_of_earlier_spells_with_the_same_text():
    spells = {
        "draw a card.": [
            {"mv": 1, "year": 2001},
            {"mv": 2, "year": 2005},
            {"mv": 4, "year": 2008},
            {"mv": 9, "year": 2012},
        ]
    }

    assert spell_price("Draw a card.", 2010, spells) == 2.0
    assert spell_price("draw a card.", 2006, spells) == 1.5
    assert spell_price("draw a card.", 2001, spells) is None
    assert spell_price("draw two cards.", 2010, spells) is None


def test_the_plain_text_drops_the_kicker_line_and_the_paragraph_it_buys():
    text = (
        "Flying\nKicker {1}{W}\n"
        "When this creature enters, if it was kicked, draw a card.\n"
        "{T}: Add {W}."
    )

    assert plain_text(text) == "Flying\n{T}: Add {W}."
    assert plain_text("\n".join(text.splitlines()[1:3])) == ""


def test_the_plain_text_refuses_a_kicker_that_is_not_tied_to_the_next_paragraph():
    with pytest.raises(ValueError, match="Kicker"):
        plain_text("Kicker {2}\nWhen this creature enters, draw a card.")


def test_the_line_waits_for_enough_earlier_designs():
    earlier = [{"effect_price": float(x), "cost": 2 * x + 1.0} for x in range(MINIMUM)]

    assert line(earlier[:-1]) == (0.0, 1.0)
    intercept, slope = line(earlier)
    assert intercept == pytest.approx(1.0)
    assert slope == pytest.approx(2.0)


def test_forecasts_give_one_cost_the_effect_price_and_the_rescaled_price():
    earlier = [{"effect_price": float(x), "cost": 2 * x + 1.0} for x in range(MINIMUM)]
    row = {"effect_price": 1.5}

    assert forecasts(row, [1, 2, 6], earlier) == pytest.approx((3.0, 1.5, 4.0))
    assert forecasts(row, [1, 2, 6], []) == pytest.approx((3.0, 1.5, 1.5))


def test_checks_compare_each_card_with_what_was_paid_for_it():
    rows = [
        {"set": "AAA", "mv": 2, "cost": 3, "plain_price": 1.5, "kicked_price": 4.0},
        {"set": "BBB", "mv": 4, "cost": 1, "plain_price": 4.5, "kicked_price": 6.0},
    ]

    found = audit.checks(rows)

    assert found["designs"] == 2
    assert found["plain"][0] == pytest.approx(0.0)
    assert found["kicked"][0] == pytest.approx(0.0)
    assert found["plain"][1] < 0 < found["plain"][2]
    assert found["kicked"][1] < 0 < found["kicked"][2]


def test_scores_compare_every_forecast_with_the_first():
    rows = [
        {"set": "AAA", "cost": 2, "forecast": {"one": 3.0, "effect": 2.0}},
        {"set": "BBB", "cost": 4, "forecast": {"one": 3.0, "effect": 2.0}},
    ]

    found = audit.scores(rows, ("one", "effect"))

    assert (found["designs"], found["sets"], found["mean_cost"]) == (2, 2, 3.0)
    assert found["squared_error"] == {"one": 1.0, "effect": 2.0}
    estimate, low, high = found["vs_one"]["effect"]
    assert estimate == pytest.approx(1.0)
    assert -1 <= low <= estimate <= high <= 3


def test_the_relation_rounds_the_effect_price_to_at_least_one_mana():
    rows = [
        {"cost": 1, "effect_price": 0.2},
        {"cost": 2, "effect_price": 2.4},
        {"cost": 5, "effect_price": 2.6},
    ]

    found = audit.relation(rows)

    assert found["mean_effect_price"] == pytest.approx(1.7333)
    assert (found["rounded_exact"], found["rounded_within_one"]) == (2, 2)
    assert 0 < found["pearson"] <= 1
    assert found["spearman"] == pytest.approx(1.0)


def test_spells_score_only_designs_with_an_earlier_printed_spell():
    def row(name, group, cost, spell, forecast=None):
        made = {
            "name": name,
            "set": group,
            "kind": "effect",
            "cost": cost,
            "spell_price": spell,
        }
        return made | ({"forecast": forecast} if forecast else {})

    old = row("old", "AAA", 2, 1.0)
    new = row("new", "BBB", 3, 3.0, {"one": 2.0, "effect": 1.0, "line": 1.0})
    alone = row("alone", "BBB", 4, None, {"one": 2.0, "effect": 1.0, "line": 1.0})

    found = audit.spells([old, new, alone], [new, alone])

    assert (found["effect_designs"], found["matched"], found["sets"]) == (3, 2, 2)
    assert found["cost_minus_spell"][0] == pytest.approx(0.5)
    assert found["within_one"] == 2
    assert found["scored"]["designs"] == 1
    assert found["scored"]["squared_error"] == {"one": 1.0, "effect": 4.0, "spell": 0.0}
    assert new["forecast"]["spell"] == 3.0
    assert "spell" not in alone["forecast"]


def test_saved_sample_accounts_for_every_design(saved):
    sample = saved["sample"]
    designs = saved["designs"]

    assert sample["designs"] == len(designs)
    assert sum(sample["by_set"].values()) == len(designs)
    assert sum(sample["by_kind"].values()) == len(designs)
    assert set(sample["by_kind"]) == set(KINDS)
    assert sample["scored"] == sum(d["scored"] for d in designs)
    assert all(d["scored"] == (d["year"] >= saved["periods"][0]) for d in designs)
    assert all(d["period"] <= d["year"] or not d["scored"] for d in designs)
    assert all((d["effect"] is None) == (d["kind"] == "body") for d in designs)
    assert "not priced" not in sample["left_out"]


def test_saved_prices_and_forecasts_are_consistent(saved):
    for d in saved["designs"]:
        assert d["effect_price"] == pytest.approx(
            d["kicked_price"] - d["plain_price"], abs=2e-3
        )
        assert ("forecast" in d) == d["scored"]
        if d["scored"]:
            assert set(FITS) <= set(d["forecast"])
            assert d["forecast"]["effect"] == d["effect_price"]
            assert ("spell" in d["forecast"]) == (d["spell_price"] is not None)
        if d["kind"] == "body":
            assert d["spell_price"] is None


def test_saved_checks_and_scores_cover_the_scored_designs(saved):
    scored = [d for d in saved["designs"] if d["scored"]]
    checks = saved["checks"]
    cost = saved["cost"]

    assert checks["all"]["designs"] == cost["all"]["designs"] == len(scored)
    assert checks["body"]["designs"] + checks["effect"]["designs"] == len(scored)
    assert cost["body"]["designs"] + cost["effect"]["designs"] == len(scored)
    assert checks["before_2010_in_sample"]["designs"] == len(saved["designs"]) - len(
        scored
    )
    for found in (*checks.values(),):
        for name in ("plain", "kicked"):
            estimate, low, high = found[name]
            assert low <= estimate <= high
    for found in cost.values():
        assert set(found["squared_error"]) == set(FITS)
        assert set(found["vs_one"]) == set(FITS[1:])
    spells = saved["spells"]
    matched = [d for d in saved["designs"] if d["spell_price"] is not None]
    assert spells["matched"] == len(matched)
    assert spells["scored"]["designs"] == sum(d["scored"] for d in matched)
    assert spells["effect_designs"] == saved["sample"]["by_kind"]["effect"]


def test_saved_reference_covers_the_kicker_sets(saved):
    reference = saved["entry_reference"]
    sets = {d["set"] for d in saved["designs"] if d["scored"]}

    assert reference["kicker_sets"]["sets"] == len(sets)
    assert reference["kicker_sets"]["creatures"] < reference["all"]["creatures"]
    for found in reference.values():
        estimate, low, high = found["cost_minus_price"]
        assert low <= estimate <= high


def test_saved_replay_reproduces_the_merged_kicker_creatures(saved):
    replay = saved["replay"]
    merged = json.loads((ROOT / "data/set_mechanics_v1.json").read_bytes())
    before = merged["drafts"]["body_change"]["by_mechanic"]["kicker, tied"]
    mean = replay["mean_power_plus_toughness"]

    assert set(mean) == set(audit.RULES)
    assert replay["cards"] == before["cards"]
    assert replay["whole_minus_paragraphs"][0] == before["mean_change"][0]
    assert replay["plain_minus_whole"][0] == pytest.approx(
        mean["plain"] - mean["whole"], abs=2e-3
    )
    assert replay["plain_minus_paragraphs"][0] == pytest.approx(
        mean["plain"] - mean["paragraphs"], abs=2e-3
    )
    for example in replay["examples"]:
        assert example["seed"] in replay["seeds"]
        assert "Kicker " in example["text"]
        assert plain_text(example["text"]) != example["text"]


def test_figures_are_reproducible_from_saved_results(tmp_path):
    made = figures(tmp_path)

    assert [path.name for path in made] == ["kicker-costs.png", "kicker-checks.png"]
    for path in made:
        assert (
            path.read_bytes() == (ROOT / "docs/distributions" / path.name).read_bytes()
        )
