import json
from pathlib import Path

import numpy as np
import pytest

from scripts.audit_companion_mechanics import (
    MINIMUM,
    calibration,
    forecast,
    sample,
    support,
    tally,
)
from scripts.companion_figures import figures
from scripts.companion_mechanics import (
    FITS,
    METHODS,
    OUTCOMES,
    Companion,
    features,
    forecasts,
    observed,
    reading,
    rows,
    training,
)

ROOT = Path(__file__).resolve().parents[1]
DRAW = "When this creature enters, draw a card."
PLOT = "When this creature enters, you gain 3 life.\nPlot {3}{G}"
SADDLE = "Whenever this creature attacks while saddled, create a 1/1 white Sheep creature token.\nSaddle 2"
EXHAUST = "{G}: Target creature gains trample until end of turn.\nExhaust — {3}{G}: Put three +1/+1 counters on this creature."


@pytest.mark.parametrize(
    "text,route,relation",
    [
        ("Flying\n" + DRAW, "single", None),
        (
            DRAW + "\nWhenever this creature attacks, you gain 1 life.",
            "paragraphs",
            None,
        ),
        (PLOT, "mechanic", "apart"),
        (PLOT + "\nWhenever this creature attacks, scry 1.", "both", "apart"),
        (SADDLE, "mechanic", "linked"),
        (
            "Disguise {1}{W}\nWhen this creature is turned face up, draw a card.",
            "mechanic",
            "linked",
        ),
        ("Start your engines!\nMax speed — {T}: Add {R}{R}.", "mechanic", "linked"),
        (
            "Kicker {2}\nWhen this creature enters, if it was kicked, draw a card.",
            "mechanic",
            "linked",
        ),
        (EXHAUST, "mechanic", "carrier"),
    ],
)
def test_separate_paragraphs_from_named_mechanics_and_their_tie_to_the_effect(
    text, route, relation
):
    seen = reading(text)
    assert seen.effects and seen.route == route and seen.relation == relation
    assert observed(seen) == (
        relation is not None,
        route in ("paragraphs", "both"),
        route != "single",
    )


def test_token_text_and_evergreen_keywords_are_not_companions():
    token = reading(
        'Toxic 1\nWhen this creature dies, create a 1/1 colorless Phyrexian Mite artifact creature token with toxic 1 and "This token can\'t block."'
    )
    assert token.relation == "apart"
    assert not reading("Flying, ward {2}\n" + DRAW).mechanics


def test_fixed_starting_counters_stay_state_and_triggers_are_not_effects():
    assert not reading(
        "This creature enters with two +1/+1 counters on it.\nCycling {2}"
    ).effects
    both = "When this creature enters, put a +1/+1 counter on target creature and you gain 1 life."
    assert reading(both).compound and reading(both).route == "single"
    assert not reading(
        "Whenever you draw a card, put a +1/+1 counter on this creature."
    ).compound
    assert reading("When this creature enters, you may forage.\n" + DRAW).unread


def card(code, text, year=2021, pips="G", mv=3, rarity="common"):
    return {
        "name": f"{code} {text[:12]} {year} {pips} {mv}",
        "set": code,
        "text": text,
        "year": year,
        "pips": pips,
        "mv": mv,
        "rarity": rarity,
    }


def test_a_card_never_informs_its_own_set_inputs():
    plain = rows([card("A", DRAW), card("A", PLOT), card("A", PLOT), card("A", SADDLE)])
    marked = rows(
        [card("A", PLOT), card("A", PLOT), card("A", PLOT), card("A", SADDLE)]
    )
    # Changing the first card's own mechanic leaves its inputs unchanged.
    assert (plain[0]["listed"], plain[0]["density"]) == (
        marked[0]["listed"],
        marked[0]["density"],
    )
    # Two other cards share plot. Only this card has saddle.
    assert [r["listed"] for r in plain] == [2, 2, 2, 1]
    assert plain[0]["density"] > plain[3]["density"]
    assert np.isfinite(rows([card("B", DRAW)])[0]["density"])


def test_each_fit_sees_only_its_inputs_and_earlier_years():
    made = rows(
        [card("A", PLOT, 2015), card("B", "Flying", 2018), card("C", DRAW, 2019)]
        + [card("D", DRAW, 2020)]
    )
    assert set(features(made[0], "effect")) == {"effect"}
    assert set(features(made[0], "slot")) == {"effect", "mana", "rarity", "color"}
    assert set(features(made[0], "set")) == {"listed", "size", "density"}
    assert "density" not in features(made[0], "list")

    def years(fit, window):
        return [r["year"] for r in training(made, 2020, fit, window)]

    assert years("independent", "history") == [2015, 2018, 2019]
    assert years("pooled", "history") == [2015, 2019]
    assert years("independent", "recent") == [2018, 2019]
    assert years("set", "recent") == [2019]


def history():
    """Set X uses plot on most creatures. Set Y uses no named mechanic."""
    cards = []
    for year in range(2014, 2022):
        for i in range(12):
            cards.append(
                card(f"X{year}", PLOT if i % 4 else DRAW, year, "GR"[i % 2], 2 + i % 3)
            )
            cards.append(card(f"Y{year}", DRAW, year, "GR"[i % 2], 2 + i % 3))
    return rows(cards)


def test_set_inputs_move_the_forecast_and_frequencies_stay_flat():
    made = history()
    train = training(made, 2020, "set", "history")
    pooled = Companion(train, "pooled", "mechanic").predict(made[:2])
    assert pooled[0] == pooled[1] == pytest.approx(0.375)
    by_set = Companion(train, "set", "mechanic")
    dense = next(r for r in made if r["set"] == "X2020")
    sparse = next(r for r in made if r["set"] == "Y2020")
    assert by_set.predict([dense])[0] > 0.5 > by_set.predict([sparse])[0]
    # One class only falls back to the observed frequency.
    none = [r for r in train if not r["seen"].mechanics]
    assert Companion(none, "set", "mechanic").predict([dense])[0] == 0


def test_forecast_report_scores_every_method_and_outcome():
    made = history()
    test, probs, truth = forecasts(made, 2020)
    assert probs.shape == (len(METHODS), len(OUTCOMES), len(test))
    assert truth.shape == (len(OUTCOMES), len(test))
    assert {r["year"] for r in test} == {2020, 2021}
    assert ((0 <= probs) & (probs <= 1)).all()
    report = forecast(made + rows([card("Z", PLOT, y) for y in (2022, 2024)]))
    overall = report["overall"]
    k = OUTCOMES.index("mechanic")
    assert (
        overall["brier"]["history"]["set"][k] < overall["brier"]["history"]["pooled"][k]
    )
    assert overall["vs_pooled"]["history"]["pooled"][k] == [0, 0, 0]
    assert set(overall["recent_vs_history"]) == set(FITS)
    low, high = overall["vs_pooled"]["history"]["set"][k][1:]
    assert low <= overall["vs_pooled"]["history"]["set"][k][0] <= high < 0
    assert (
        report["set_gap"]["history"]["set"][k]
        < report["set_gap"]["history"]["pooled"][k]
    )


def test_calibration_groups_and_examples_span_sets():
    probs = np.linspace(0, 1, 10)
    bins = calibration(probs, (probs > 0.5).astype(float))
    assert [b[2] for b in bins] == [2] * 5 and bins[0][:2] == [0.055556, 0]
    made = rows([card("A", PLOT), card("A", SADDLE), card("B", PLOT), card("C", DRAW)])
    counts = tally(made)
    assert counts["routes"] == {"single": 1, "paragraphs": 0, "both": 0, "mechanic": 3}
    assert counts["relation_when_needed"] == {"carrier": 0, "linked": 1, "apart": 2}
    picked = sample(made, lambda r: r["seen"].mechanics, size=2)
    assert picked["designs"] == 3
    assert [e["set"] for e in picked["examples"]] == ["A", "B"]


def test_support_marks_sparse_groups_and_new_mechanics():
    made = rows(
        [card("A", DRAW, 2021) for _ in range(MINIMUM)]
        + [card("A", "When this creature enters, you gain 2 life.", 2021)]
        + [card("B", PLOT, 2024), card("B", PLOT, 2024), card("C", PLOT, 2025)]
    )
    result = support(made)
    assert not result["fields"]["effect"]["draw"]["fallback"]
    assert result["fields"]["effect"]["lifegain"]["fallback"]
    assert result["fields"]["effect"]["draw"]["recent"] == [MINIMUM, 0, 0, 0]
    assert not result["mechanics"]["B"]["plot"]["earlier"]
    assert result["mechanics"]["C"]["plot"]["earlier"]
    assert result["mechanics"]["B"]["plot"]["with_effect"]["apart"] == 2
    assert result["coverage"][2024] == {"instances": 3, "shared": 2, "earlier": 1}


def test_saved_report_reconciles_with_the_count_study(tmp_path):
    saved = json.loads((ROOT / "data/companion_mechanics_v1.json").read_bytes())
    counts = json.loads((ROOT / "data/creature_ability_counts_v1.json").read_bytes())
    before = counts["printed"]["all"]["periods"]["2024"]["observed"]
    recent = saved["audit"]["periods"]["2024"]
    routes = recent["routes"]
    assert recent["creatures"] == before["cards"]
    assert sum(routes.values()) == recent["designs"]
    assert recent["designs"] - routes["single"] == before["multiple_with_payload"]
    assert routes["mechanic"] == before["payload_reaching_two_via_mechanic"]
    assert sum(recent["relation_when_needed"].values()) == routes["mechanic"]
    assert sum(recent["relation"].values()) == recent["mechanic"]
    assert sum(v["designs"] for v in saved["forecast"]["sets"].values()) == sum(
        p["designs"] for p in saved["forecast"]["periods"].values()
    )
    figures(tmp_path)
    assert len(list(tmp_path.glob("companion-*.png"))) == 3
