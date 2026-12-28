import json
from pathlib import Path

import numpy as np
import pytest

from scripts import audit_kicker_cost_colour as audit
from scripts.effect_lookup import STEPS, Lookup, by_amount, loose, skeleton
from scripts.kicker_colour_figures import figures

ROOT = Path(__file__).resolve().parents[1]
IN, SECOND = audit.GROUPS


def spell(text, mv, year=2005, group="AAA"):
    return {
        "text": text,
        "mv": mv,
        "year": year,
        "host": "Sorcery",
        "pips": "B",
        "set": group,
    }


def kick(name, cost, word, second, year=2021, period=2020, group="AAA", **more):
    return {
        "name": name,
        "set": group,
        "year": year,
        "period": period,
        "cost": cost,
        "second": second,
        "scored": year >= 2010,
        "forecast": {audit.WORD: word, audit.EXACT: word, **more},
    }


@pytest.fixture(scope="module")
def saved():
    return json.loads((ROOT / "data/kicker_cost_colour_v1.json").read_bytes())


@pytest.mark.parametrize(
    ("text", "marked", "amounts"),
    [
        (
            "Create two 1/1 white Soldier creature tokens.",
            "create # 1/1 creature token.",
            (2,),
        ),
        (
            "create a 1/1 colorless thopter artifact creature token with flying.",
            "create # 1/1 artifact creature token with flying.",
            (1,),
        ),
        (
            "draw three cards, then discard a card.",
            "draw # card, then discard # card.",
            (3, 1),
        ),
        (
            "target creature gets -3/-1 until end of turn.",
            "target creature gets -#/-# until end of turn.",
            (3, 1),
        ),
        (
            "put a +1/+1 counter on target creature.",
            "put # +#/+# counter on target creature.",
            (1, 1, 1),
        ),
        (
            "~ deals 2 damage to any target.",
            "source deals # damage to any target.",
            (2,),
        ),
        (
            "counter target spell unless its controller pays {2}.",
            "counter target spell unless its controller pays {#}.",
            (2,),
        ),
        (
            "sacrifice a creature. draw x cards.",
            "sacrifice a creature. draw x cards.",
            (),
        ),
    ],
)
def test_skeleton_marks_amounts_and_drops_token_colours(text, marked, amounts):
    assert skeleton(text) == (marked, amounts)


def test_skeleton_leaves_a_number_too_large_to_be_an_amount():
    marked, amounts = skeleton("target creature gets -0/-9999 until end of turn.")

    assert "9999" in marked
    assert amounts == ()


def test_loose_target_forgets_its_controller_and_its_non_word():
    marked, _ = skeleton("destroy target nonblack creature an opponent controls.")

    assert loose(marked) == "destroy target creature."
    assert loose("tap target creature you control.") == "tap target creature."
    assert loose("draw # card.") == "draw # card."


def test_same_amounts_come_before_a_line_on_the_total():
    members = [((2,), 2), ((2,), 4), ((4,), 5)]

    assert by_amount(members, (2,)) == ("amounts", 3.0)
    step, value = by_amount(members, (3,))
    assert step == "line"
    assert value == pytest.approx(4.0)


def test_a_line_needs_two_totals_and_never_goes_below_one_mana():
    assert by_amount([((2,), 2), ((2,), 4)], (1,)) is None
    assert by_amount([((3,), 3), ((5,), 5)], (0,)) == ("line", 1.0)


def test_lookup_takes_the_first_step_that_applies():
    look = Lookup(
        [
            spell("Draw two cards.", 3),
            spell("Draw two cards.", 4),
            spell("Draw two cards.", 4),
            spell("create two 1/1 white soldier creature tokens.", 2),
            spell("draw three cards.", 5),
            spell("tap target creature.", 1),
            spell("~ deals 2 damage to target creature you control.", 1),
            spell("~ deals 4 damage to target creature you control.", 3),
        ]
    )

    assert look.price("draw two cards.") == ("text", 4.0)
    assert look.price("create two 1/1 green saproling creature tokens.") == (
        "amounts",
        2.0,
    )
    step, value = look.price("draw four cards.")
    assert (step, round(value, 6)) == ("line", 6.333333)
    assert look.price("tap target creature an opponent controls.") == (
        "target amounts",
        1.0,
    )
    step, value = look.price("it deals 3 damage to target creature.")
    assert (step, round(value, 6)) == ("target line", 2.0)
    assert look.price("each opponent loses 2 life.") is None
    assert set(STEPS) == {"text", "amounts", "line", "target amounts", "target line"}


def card(kicker, cost):
    return {"name": kicker, "cost": cost, "text": f"flying\nkicker {kicker}\nrest."}


@pytest.mark.parametrize(
    ("kicker", "cost", "expected"),
    [
        ("{1}{w}", "{2}{W}", False),
        ("{3}", "{2}{W}", False),
        ("{r}", "{2}{B}", True),
        ("{2}{g}", "{G}{U}", False),
        ("{u}{b}", "{1}{U}", True),
        ("{g}", "{3}", True),
    ],
)
def test_second_colour_is_a_colour_the_mana_cost_does_not_have(kicker, cost, expected):
    assert audit.second_colour(card(kicker, cost)) is expected


def test_payments_read_every_design_or_stop(monkeypatch):
    sample = [(None, card("{r}", "{2}{B}")), (None, card("{2}", "{2}{B}"))]
    monkeypatch.setattr(audit, "development_sample", lambda path: (None, sample))

    assert audit.payments(None, {"{r}", "{2}"}) == {"{r}": True, "{2}": False}
    with pytest.raises(ValueError, match="sample changed"):
        audit.payments(None, {"{r}", "missing"})


def library():
    cheap = [spell("draw a card.", 1) for _ in range(6)]
    dear = [spell("destroy target creature.", 5) for _ in range(6)]
    return cheap + dear


def test_steps_keep_only_what_beats_the_word_price_on_later_spells():
    later = [
        spell("draw a card.", 1, 2012, "BBB"),
        spell("destroy target creature.", 5, 2013, "CCC"),
        spell("each opponent loses 2 life.", 2, 2021, "DDD"),
        spell("draw a card.", 1, 2024, "EEE"),
    ]

    found = audit.steps(library() + later)

    assert found["spells"] == 4
    assert found["no_step"] == 1
    assert found["steps"]["text"]["spells"] == 3
    assert found["steps"]["text"][audit.LOOKUP] == 0
    assert found["steps"]["text"][audit.WORD] > 0
    assert found["steps"]["line"] == {"spells": 0}
    assert found["kept"] == ["text"]


def test_a_text_is_looked_up_in_spells_of_earlier_years_only():
    known = [spell("draw a card.", 1, 2005), spell("draw a card.", 3, 2015)]

    found = audit.looked(
        {"old": ("draw a card.", 2010), "new": ("draw a card.", 2020)}, known
    )

    assert found["old"] == ("text", 1.0)
    assert found["new"] == ("text", 2.0)
    assert audit.looked({"first": ("draw a card.", 2005)}, known) == {"first": None}


def test_lookup_forecasts_fall_back_to_the_word_price():
    rows = [kick(n, 2, 2.5, False) for n in ("exact", "lined", "none")]

    audit.with_lookup(
        rows, {"exact": ("text", 1.0), "lined": ("line", 4.0), "none": None}, ["text"]
    )

    assert [r["step"] for r in rows] == ["text", "line", None]
    assert [r["forecast"][audit.LOOKUP] for r in rows] == [1.0, 4.0, 2.5]
    assert [r["forecast"][audit.KEPT] for r in rows] == [1.0, 2.5, 2.5]


def test_the_discount_comes_from_earlier_second_colour_kicks_only():
    rows = [
        kick("old second", 2, 3.0, True, year=2000, period=2010),
        kick("old in", 4, 3.0, False, year=2005, period=2010),
        kick("second", 1, 2.5, True),
        kick("cheap second", 1, 1.4, True),
        kick("in", 3, 2.5, False),
        # A kick of the same period teaches nothing to the others.
        kick("late second", 9, 1.0, True),
    ]
    everyone = [dict(r, kind="effect") for r in rows] + [
        dict(kick("body", 6, 0, False, year=2001, period=2010), kind="body")
    ]

    audit.with_colour(rows, everyone)
    made = {r["name"]: r["forecast"] for r in rows}

    assert audit.DISCOUNT not in made["old second"]
    assert made["second"][audit.DISCOUNT] == pytest.approx(1.5)
    assert made["second"][audit.EXACT_DISCOUNT] == pytest.approx(1.5)
    assert made["cheap second"][audit.DISCOUNT] == 1.0
    assert made["in"][audit.DISCOUNT] == 2.5
    assert made["in"][audit.SHIFTED] == pytest.approx(3.5)
    assert made["second"][audit.SHIFTED] == pytest.approx(1.5)
    assert made["second"][audit.BY_COLOUR] == 2.0
    assert made["in"][audit.BY_COLOUR] == 5.0
    assert rows[2]["earlier_second_colour"] == 1
    assert rows[2]["earlier_gap"] == -1.0


def test_without_an_earlier_kick_paid_the_same_way_nothing_is_added():
    rows = [
        kick("old in", 4, 3.0, False, year=2005, period=2010),
        kick("second", 1, 2.5, True),
    ]

    audit.with_colour(rows, rows)

    made = rows[1]["forecast"]
    assert made[audit.DISCOUNT] == made[audit.SHIFTED] == 2.5
    assert made[audit.BY_COLOUR] == 4.0
    assert audit.gap([], audit.WORD) == 0.0


def test_split_reports_each_way_of_paying_and_their_difference():
    rows = [
        kick("a", 3, 3.0, False, group="AAA"),
        kick("b", 4, 3.0, False, group="BBB"),
        kick("c", 1, 2.0, True, group="CCC"),
        kick("d", 1, 3.0, True, group="CCC"),
    ]

    found = audit.split(rows)

    assert found[IN]["designs"] == found[SECOND]["designs"] == 2
    assert found[IN]["cost_minus_price"][0] == pytest.approx(0.5)
    assert found[SECOND]["cost_minus_price"] == [-1.5, -1.5, -1.5]
    assert found[SECOND]["costs"] == {"1": 2}
    estimate, low, high = found["second_minus_in"]["cost_minus_price"]
    assert estimate == pytest.approx(-2.0)
    assert low <= estimate <= high
    assert found["second_minus_in"]["cost"][0] == pytest.approx(-2.5)
    with pytest.raises(ValueError, match="Both ways"):
        audit.split(rows[:2])


def test_sets_are_listed_by_year_with_their_way_of_paying():
    rows = [
        kick("a", 3, 2.0, False, year=2020, group="LATE"),
        kick("b", 1, 2.0, True, year=2012, group="MIX"),
        kick("c", 2, 2.0, False, year=2012, group="MIX"),
    ]

    found = audit.by_set(rows)

    assert [r["set"] for r in found] == ["MIX", "LATE"]
    assert [r["paid"] for r in found] == ["both", IN]
    assert found[0]["cost_minus_price"] == -0.5


def test_groups_score_each_forecast_within_each_way_of_paying():
    rows = [
        kick("a", 3, 2.0, False),
        kick("b", 1, 3.0, True),
        kick("c", 2, 3.0, True),
    ]

    found = audit.groups(rows, (audit.WORD,))

    assert found[IN]["squared_error"] == {audit.WORD: 1.0}
    assert found[SECOND]["squared_error"] == {audit.WORD: 2.5}
    assert found[SECOND]["cost_minus_price"] == {audit.WORD: -1.5}


def test_body_kicks_are_summarised_for_scored_designs_only():
    def body(cost, price, second, scored=True, kind="body"):
        return {
            "kind": kind,
            "scored": scored,
            "second": second,
            "cost": cost,
            "effect_price": price,
        }

    found = audit.bodies(
        [
            body(4, 3.0, False),
            body(2, 3.0, False),
            body(3, 2.5, True),
            body(9, 0.0, True, scored=False),
            body(9, 0.0, True, kind="effect"),
        ]
    )

    assert found[IN] == {"designs": 2, "mean_cost": 3.0, "cost_minus_price": 0.0}
    assert found[SECOND] == {"designs": 1, "mean_cost": 3.0, "cost_minus_price": 0.5}


def test_generated_costs_sit_beside_print_paid_each_way():
    replay = {
        "cards": 3,
        "costs": {"hand": {"2": 3}, "spell": {"2": 1, "3": 2}, "printed": {}},
        "mean_cost": {"hand": 2.0, "spell": 2.667, "printed": 9},
    }
    rows = [kick("a", 3, 2, False), kick("b", 1, 2, True), kick("c", 2, 2, True)]

    found = audit.generated(replay, rows)

    assert found["costs"] == {
        IN: {"3": 1},
        SECOND: {"1": 1, "2": 1},
        "hand": {"2": 3},
        "spell": {"2": 1, "3": 2},
    }
    assert found["mean_cost"] == {IN: 3.0, SECOND: 1.5, "hand": 2.0, "spell": 2.667}


def test_saved_lookup_keeps_only_steps_that_beat_the_word_price(saved):
    lookup = saved["lookup"]
    found = lookup["steps"]

    assert set(found) == set(STEPS)
    assert lookup["kept"] == [
        s for s in STEPS if found[s]["spells"] and found[s]["difference"][0] < 0
    ]
    assert lookup["spells"] == lookup["no_step"] + sum(
        v["spells"] for v in found.values()
    )
    for value in found.values():
        if value["spells"]:
            estimate, low, high = value["difference"]
            assert estimate == pytest.approx(
                value[audit.LOOKUP] - value[audit.WORD], abs=2e-4
            )
            assert low <= estimate <= high
    reach = lookup["reach"]
    assert sum(reach["printed"].values()) == len(saved["designs"])
    assert sum(reach["scored"].values()) == saved["scored"]["designs"]
    assert sum(reach["generated"].values()) == len(lookup["generated"])
    assert sum(e["cards"] for e in lookup["generated"]) == saved["generated"]["cards"]


def test_saved_designs_carry_the_spell_price_study_and_the_colour(saved):
    before = json.loads((ROOT / "data/kicker_spell_price_v1.json").read_bytes())
    old = {d["name"]: d for d in before["designs"]}
    designs = saved["designs"]
    colour = saved["colour"]

    assert {d["name"] for d in designs} == set(old)
    assert colour["all"][IN]["designs"] + colour["all"][SECOND]["designs"] == len(
        designs
    )
    assert colour["all"][SECOND]["designs"] == sum(d["second"] for d in designs)
    assert sum(colour["kicker_designs"].values()) == 67
    assert sum(r["designs"] for r in colour["by_set"]) == len(designs)
    kept = saved["lookup"]["kept"]
    for d in designs:
        made = d["forecast"]
        before = old[d["name"]]["forecast"]
        for name in (audit.WORD, audit.EXACT, audit.HAND):
            assert made[name] == before[name]
        assert (d["step"] is None) == (made[audit.LOOKUP] == made[audit.WORD])
        if d["step"] not in kept:
            assert made[audit.KEPT] == made[audit.WORD]
        assert (audit.DISCOUNT in made) == d["scored"]
        if not d["scored"]:
            continue
        if d["second"]:
            assert made[audit.DISCOUNT] == pytest.approx(
                max(1, made[audit.WORD] + d["earlier_gap"]), abs=2e-3
            )
            assert made[audit.DISCOUNT] <= made[audit.WORD]
        else:
            assert made[audit.DISCOUNT] == made[audit.WORD]
            assert made[audit.EXACT_DISCOUNT] == made[audit.EXACT]


def test_saved_decision_follows_the_planned_rule(saved):
    scored = saved["scored"]

    assert saved["useful"] == (
        scored["vs_one"][audit.DISCOUNT][2] < 0
        and scored["vs_hand"][audit.DISCOUNT][2] < 0
    )
    error = scored["squared_error"]
    for against in ("one", audit.HAND, audit.BY_COLOUR, audit.WORD):
        for name, (estimate, low, high) in scored[f"vs_{against}"].items():
            assert estimate == pytest.approx(error[name] - error[against], abs=2e-4)
            assert low <= estimate <= high
    groups = scored["groups"]
    assert groups[IN]["designs"] + groups[SECOND]["designs"] == scored["designs"]
    for name, value in error.items():
        assert value == pytest.approx(
            sum(g["designs"] * g["squared_error"][name] for g in groups.values())
            / scored["designs"],
            abs=2e-4,
        )
    # A kick paid in colour gets the word price itself.
    assert (
        groups[IN]["squared_error"][audit.DISCOUNT]
        == (groups[IN]["squared_error"][audit.WORD])
    )
    for found in saved["discounts"]:
        assert found["earlier_kicks"] > 0
        assert found["mana"] < 0


def test_saved_generated_costs_come_from_the_spell_price_replay(saved):
    replay = json.loads((ROOT / "data/kicker_spell_price_v1.json").read_bytes())[
        "replay"
    ]
    found = saved["generated"]

    assert found["cards"] == replay["cards"]
    for rule in ("hand", "spell"):
        assert found["costs"][rule] == replay["costs"][rule]
        assert found["mean_cost"][rule] == replay["mean_cost"][rule]
    for name in audit.GROUPS:
        assert found["costs"][name] == saved["colour"]["all"][name]["costs"]
        costs = found["costs"][name]
        assert found["mean_cost"][name] == pytest.approx(
            np.average([int(c) for c in costs], weights=list(costs.values())),
            abs=1e-3,
        )
    for where, designs in (("scored", 14), ("all", 24)):
        assert saved["in_colour"][where]["designs"] == designs


def test_figures_are_reproducible_from_saved_results(tmp_path):
    made = figures(tmp_path)

    assert [path.name for path in made] == [
        "kicker-colour-gap.png",
        "kicker-colour-forecasts.png",
    ]
    for path in made:
        assert (
            path.read_bytes() == (ROOT / "docs/distributions" / path.name).read_bytes()
        )
