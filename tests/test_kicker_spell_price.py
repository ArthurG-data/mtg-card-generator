import json
from pathlib import Path

import numpy as np
import pytest

from scripts import audit_kicker_spell_price as audit
from scripts.kicker_spell_figures import figures
from scripts.spell_price import (
    METHODS,
    NEAREST,
    Price,
    as_spell,
    controls,
    effects,
    paragraphs,
)

ROOT = Path(__file__).resolve().parents[1]


def spell(text, mv, year=2005, host="Sorcery", pips="B", group="AAA"):
    return {
        "text": text,
        "mv": mv,
        "year": year,
        "host": host,
        "pips": pips,
        "set": group,
    }


def library(year=2005):
    """Cheap draws and dear removal, enough of each for every method."""
    cheap = [spell("draw a card.", 1, year) for _ in range(NEAREST)]
    dear = [spell("destroy target creature.", 5, year) for _ in range(NEAREST)]
    return cheap + dear


@pytest.fixture(scope="module")
def saved():
    return json.loads((ROOT / "data/kicker_spell_price_v1.json").read_bytes())


def test_paragraphs_ignore_reminder_text_and_blank_lines():
    assert paragraphs("draw a card.\n\n(it comes from your library.)") == [
        "draw a card."
    ]
    assert len(paragraphs("draw a card.\ncycling {2}")) == 2


@pytest.mark.parametrize(
    ("effect", "expected"),
    [
        ("it gains haste until end of turn.", "target creature gains haste until"),
        ("this creature gets +1/+1 until end of turn.", "target creature gets +1/+1"),
        ("it deals 2 damage to any target.", "source deals 2 damage to any target."),
        ("draw two cards. (then smile.)", "draw two cards."),
    ],
)
def test_a_kicked_effect_is_worded_as_a_spell(effect, expected):
    assert as_spell(effect).startswith(expected)


def test_controls_know_speed_colours_and_year_but_not_the_number_of_symbols():
    one = controls(spell("x", 1, 2025, "Instant", "R"))

    assert one == {"instant": 1, "era": 1.0, "color R": 1.0}
    assert controls(spell("x", 1, 2025, "Instant", "RR")) == one
    assert controls(spell("x", 1, 2015, "Sorcery", "WU")) == {
        "instant": 0,
        "era": 0.0,
        "color U": 0.5,
        "color W": 0.5,
    }
    assert controls(spell("x", 1, 2015, pips=""))["color C"] == 1.0


def test_effects_count_each_effect_once_with_its_amount():
    found = effects("draw two cards.")

    assert found["draw"] == 1
    assert found["amount: draw"] == 2
    assert found["words"] == pytest.approx(np.log1p(3))
    assert not any(" / " in k or k.startswith("always") for k in found)
    assert effects("you gain 30 life.")["amount: gain life"] == 10


@pytest.mark.parametrize("method", METHODS)
def test_every_price_separates_cheap_text_from_dear_text(method):
    price = Price(method, library())

    draw, destroy = price.predict(
        [spell("draw a card.", 0, 2010), spell("destroy target creature.", 0, 2010)]
    )

    assert draw < 2
    assert destroy > 4


def test_the_nearest_price_is_the_mean_of_the_closest_spells():
    train = library() + [spell("draw a card.", 3) for _ in range(NEAREST)]

    [draw] = Price("nearest", train).predict([spell("draw a card.", 0)])

    # Ties keep the earliest spells: the ten that cost one mana.
    assert draw == pytest.approx(1.0)


def test_a_ridge_price_moves_with_speed_and_colour():
    train = [
        *library(),
        *(spell("draw a card.", 3, host="Instant", pips="U") for _ in range(NEAREST)),
    ]
    price = Price("words", train)

    slow, fast = price.predict(
        [spell("draw a card.", 0), spell("draw a card.", 0, host="Instant", pips="U")]
    )

    assert slow < fast


def test_a_price_needs_a_known_method_and_earlier_spells():
    with pytest.raises(ValueError, match="guess"):
        Price("guess", library())
    with pytest.raises(ValueError, match="No earlier spells"):
        Price("words", [])


def test_spells_keep_one_paragraph_instants_and_sorceries():
    eligible = [
        spell("draw a card.", 1, host="Instant"),
        spell("draw a card.\ncycling {2}", 2),
        spell("draw a card.", 3, host="Creature"),
    ]

    kept, counts = audit.spells(eligible)

    assert [r["mv"] for r in kept] == [1]
    assert counts == {
        "instants_and_sorceries": 2,
        "one_paragraph": 1,
        "by_speed": {"Instant": 1},
    }


def test_selection_scores_later_spells_and_chooses_the_lowest_error():
    rows = library(2005) + [
        spell(text, mv, year, group=str(year))
        for year in (2012, 2021, 2024)
        for text, mv in (("draw a card.", 1), ("destroy target creature.", 5))
    ]

    found = audit.selection(rows)

    assert found["spells"] == 6
    assert set(found["by_period"]) == {"2010", "2020", "2024"}
    assert found["by_period"]["2020"]["train"] == 2 * NEAREST + 2
    assert found["squared_error"]["mean"] == pytest.approx(4.0)
    assert found["chosen"] in METHODS
    assert found["squared_error"][found["chosen"]] == min(
        found["squared_error"][m] for m in METHODS
    )
    assert found["vs_mean"][found["chosen"]][2] < 0


def test_forecasts_use_spells_from_before_the_design_and_the_creature_colours():
    def design(name, year, keys=()):
        return {
            "name": name,
            "year": year,
            "effect": "draw a card.",
            "plain": {"keys": list(keys), "pips": "U"},
        }

    rows = library(2005) + [spell("draw a card.", 9, 2015) for _ in range(NEAREST)]

    found = audit.forecasts([design("old", 2010), design("new", 2020, ["flash"])], rows)

    assert found["old"]["earlier_spells"] == 2 * NEAREST
    assert found["new"]["earlier_spells"] == 3 * NEAREST
    assert (found["old"]["speed"], found["new"]["speed"]) == ("Sorcery", "Instant")
    assert found["old"]["nearest"] == pytest.approx(1.0)
    assert found["old"]["words"] < found["new"]["words"]
    assert set(METHODS) <= set(found["old"])


def test_fit_reports_bias_correlation_and_rounded_hits():
    rows = [
        {"set": "AAA", "cost": 1, "forecast": {"p": 0.2}},
        {"set": "AAA", "cost": 2, "forecast": {"p": 2.4}},
        {"set": "BBB", "cost": 5, "forecast": {"p": 2.6}},
    ]

    found = audit.fit(rows, "p")

    assert found["mean_price"] == pytest.approx(1.7333)
    assert found["cost_minus_price"][0] == pytest.approx(0.9333)
    assert (found["rounded_exact"], found["rounded_within_one"]) == (2, 2)
    assert found["spearman"] == pytest.approx(1.0)


def test_by_cost_shows_the_mean_forecast_at_each_printed_cost():
    rows = [
        {"cost": 1, "forecast": {"p": 2.0}},
        {"cost": 1, "forecast": {"p": 3.0}},
        {"cost": 4, "forecast": {"p": 3.5}},
    ]

    assert audit.by_cost(rows, "p") == {
        "1": {"designs": 2, "mean_price": 2.5},
        "4": {"designs": 1, "mean_price": 3.5},
    }


def test_the_reference_for_every_design_leaves_its_own_set_out():
    everyone = [
        {"name": "a", "set": "AAA", "cost": 1},
        {"name": "b", "set": "AAA", "cost": 3},
        {"name": "c", "set": "BBB", "cost": 5},
    ]

    assert audit.others(everyone, everyone) == {"a": 5.0, "b": 5.0, "c": 2.0}


def test_tested_designs_carry_every_forecast_they_can_have():
    def design(name, group, kind="effect", scored=True, exact=None):
        return {
            "name": name,
            "set": group,
            "year": 2020,
            "cost": 2,
            "kind": kind,
            "effect": "draw a card." if kind == "effect" else None,
            "scored": scored,
            "spell_price": exact,
            "effect_price": 0.5,
            "mv": 4 if scored else 3,
            **({"forecast": {"one": 3.0}} if scored else {}),
        }

    saved = [
        design("exact", "AAA", exact=1.0),
        design("old", "BBB", scored=False),
        design("body", "BBB", kind="body"),
    ]
    prices = {
        n: {
            "spell_text": "draw a card.",
            "speed": "Sorcery",
            "earlier_spells": 9,
            "effects": 2.0,
            "words": 2.5,
            "nearest": 3.0,
        }
        for n in ("exact", "old")
    }

    exact, old = audit.tested(saved, prices, "words")

    assert [r["name"] for r in (exact, old)] == ["exact", "old"]
    assert exact["forecast"] == {
        "others": 2.0,
        "effects": 2.0,
        "words": 2.5,
        "nearest": 3.0,
        "creature": 0.5,
        audit.EXACT: 1.0,
        audit.HAND: 3.0,
        "one": 3.0,
        "exact": 1.0,
    }
    assert old["forecast"][audit.EXACT] == 2.5
    assert old["forecast"][audit.HAND] == 2.0
    assert "one" not in old["forecast"]
    assert "exact" not in old["forecast"]


def test_the_kicked_paragraph_and_its_cost_are_read_from_generated_text():
    text = (
        "Flying\nKicker {2}{B}\n"
        "When this creature enters, if it was kicked, each opponent loses 2 life."
    )

    assert audit.kicked(text) == (1, 3, "each opponent loses 2 life.")
    assert audit.shares([3, 2, 3]) == {"2": 1, "3": 2}


def test_saved_selection_chooses_the_lowest_error_on_spells(saved):
    chosen = saved["selection"]
    error = chosen["squared_error"]

    assert chosen["chosen"] == min(METHODS, key=error.get)
    assert chosen["spells"] == sum(p["spells"] for p in chosen["by_period"].values())
    assert saved["spells"]["one_paragraph"] == sum(saved["spells"]["by_speed"].values())
    assert chosen["spells"] < saved["spells"]["one_paragraph"]
    for name in METHODS:
        estimate, low, high = chosen["vs_mean"][name]
        assert estimate == pytest.approx(error[name] - error["mean"], abs=2e-4)
        assert low <= estimate <= high


def test_saved_designs_match_the_kicker_price_sample(saved):
    before = json.loads((ROOT / "data/kicker_price_v1.json").read_bytes())
    effect = {d["name"]: d for d in before["designs"] if d["kind"] == "effect"}
    designs = saved["designs"]

    assert {d["name"] for d in designs} == set(effect)
    assert saved["all"]["designs"] == len(designs)
    assert saved["scored"]["designs"] == sum(d["scored"] for d in designs)
    assert saved["matched"]["designs"] == before["spells"]["matched"]
    for d in designs:
        old = effect[d["name"]]
        made = d["forecast"]
        assert d["cost"] == old["cost"]
        assert set(METHODS) <= set(made)
        assert ("one" in made) == d["scored"]
        assert ("exact" in made) == (old["spell_price"] is not None)
        assert made[audit.EXACT] == made.get(
            "exact", made[saved["selection"]["chosen"]]
        )
        if d["scored"]:
            assert made["one"] == old["forecast"]["one"]
            assert made["creature"] == old["effect_price"]


def test_saved_decision_follows_the_planned_rule(saved):
    chosen = saved["selection"]["chosen"]
    scored = saved["scored"]

    assert saved["useful"] == (scored["vs_one"][chosen][2] < 0)
    assert (saved["replay"] is not None) == saved["useful"]
    for found in saved["against_hand"].values():
        assert set(found["vs_hand"]) == {chosen, audit.EXACT}
        assert found["squared_error"][audit.HAND] == pytest.approx(
            np.mean(
                [
                    (d["forecast"][audit.HAND] - d["cost"]) ** 2
                    for d in saved["designs"]
                    if d["scored"] or found["designs"] == len(saved["designs"])
                ]
            ),
            abs=1e-4,
        )
    assert (
        sum(c["designs"] for c in saved["by_cost"][chosen].values())
        == (scored["designs"])
    )
    for found in (saved["scored"], saved["all"], saved["matched"]):
        assert found["sets"] <= 8
        for name, value in found["squared_error"].items():
            assert value > 0, name


def test_saved_replay_changes_only_the_kicker_cost(saved):
    replay = saved["replay"]
    costs = replay["costs"]

    assert (
        replay["cards"] == sum(costs["hand"].values()) == sum(costs["spell"].values())
    )
    assert sum(costs["printed"].values()) == saved["all"]["designs"]
    assert replay["bodies_changed"] == 0
    assert replay["validated_sets"] == 2 * len(replay["seeds"])
    assert sum(e["cards"] for e in replay["effects"]) == replay["cards"]
    assert len(replay["effects"]) == replay["distinct_effects"]
    assert replay["effects_with_exact_spell"] == sum(
        e["exact"] is not None for e in replay["effects"]
    )
    assert min(map(int, costs["spell"])) >= 1
    for example in replay["examples"]:
        _, cost, effect = audit.kicked(example["text"])
        assert cost == example["spell"]
        assert effect == example["effect"]
        assert example["spell"] == max(1, int(np.rint(example["price"])))
    estimate, low, high = replay["spell_minus_hand"]
    assert estimate == pytest.approx(
        replay["mean_cost"]["spell"] - replay["mean_cost"]["hand"], abs=2e-3
    )
    assert low <= estimate <= high


def test_figures_are_reproducible_from_saved_results(tmp_path):
    made = figures(tmp_path)

    assert [path.name for path in made] == [
        "kicker-spell-forecasts.png",
        "kicker-spell-spread.png",
    ]
    for path in made:
        assert (
            path.read_bytes() == (ROOT / "docs/distributions" / path.name).read_bytes()
        )
