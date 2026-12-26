import json
from dataclasses import replace
from pathlib import Path

import pytest

from models.price_backtest import crps, evaluate, score, tune
from models.temporal_prices import Evidence, distribution, forecast, observations, quote
from models.vanilla_budget import Card, package_kind

ROOT = Path(__file__).resolve().parents[1]
DRAW = "when this creature enters, draw a card."


def creature(name, kind="vanilla", **kwargs):
    return replace(
        Card(
            name,
            "SET",
            2010,
            "expansion",
            "common",
            "{1}{U}",
            2,
            "U",
            "Creature",
            kind,
            (2, 2),
        ),
        **kwargs,
    )


def price(**kwargs):
    return replace(
        Evidence(
            "stats",
            "flying",
            "expansion",
            "common",
            "Creature",
            "2:U",
            "",
            "SET Flyer",
            2005,
            "REF Bear",
            2000,
            1,
        ),
        **kwargs,
    )


def test_packages_are_complete_and_order_independent():
    assert (
        package_kind("vigilance, flying", {"flying", "vigilance"}) == "flying+vigilance"
    )
    assert package_kind("flying\n" + DRAW, {"flying"}) == "draw+flying"
    assert package_kind(DRAW + "\nflying", {"flying"}) == "draw+flying"
    assert (
        package_kind("first strike, flash", {"first strike", "flash"})
        == "first strike+flash"
    )
    assert package_kind("flying, haste", {"flying"}) is None
    assert package_kind("flying\nflying", {"flying"}) is None
    assert package_kind("draw", set()) is None
    assert package_kind(DRAW + "\nother", set()) is None
    assert (
        package_kind("when this creature enters, you may draw a card.", set()) is None
    )


def test_only_one_feature_changes_and_stats_are_separate_from_mana():
    cards = [
        creature("Base"),
        creature("Fly", "flying", pt=(2, 1)),
        creature("Both", "draw+flying", pt=(1, 1)),
        creature("Small", "flying", pt=(1, 1), cost="{U}", mv=1),
        creature("Off colour", "flying", pips="G", cost="{1}{G}"),
        creature("Rare", "flying", rarity="rare"),
        creature("Core", "flying", family="core"),
        creature("Equal sum", "flying", pt=(0, 2), cost="{U}", mv=1),
    ]
    results = [r for r in observations(cards) if r.variant == "SET Both"]
    assert [(r.axis, r.feature, r.reference, r.value) for r in results] == [
        ("stats", "draw", "SET Fly", 1),
        ("mana", "draw", "SET Small", 1),
    ]
    assert all(r.background == "flying" for r in results)
    assert distribution([results[0]], 2025, packages=False) is None


def test_timing_requires_identical_spells_except_generic_mana():
    s = creature("Sorcery", "sorcery", pt=None, frame="spell", rules="draw two cards.")
    instant = replace(s, name="Instant", kind="instant", mv=1, cost="{U}")
    rows = list(
        observations(
            [s, instant, replace(s, rules="draw a card."), replace(s, pips="UU")]
        )
    )
    assert len(rows) == 1
    assert (rows[0].axis, rows[0].value) == ("timing", -1)


def test_newer_side_and_future_multiplicity_cannot_leak():
    a = price()
    b = price(year=2010, reference_year=2020, value=3)
    c = price(year=2020, reference_year=1990, value=4)
    assert distribution([a], 2005) is None
    assert distribution([a, b, c], 2020, 7) == distribution([a], 2020, 7)
    assert set(distribution([a, b, c], 2021, 7)[0]) == {1, 3, 4}
    with pytest.raises(ValueError, match="single"):
        distribution([a, price(rarity="rare")], 2020)
    with pytest.raises(ValueError, match="positive"):
        distribution([a], 2020, 0)


def test_half_life_and_equal_group_mass():
    old = price(year=2000, reference_year=2000, value=0)
    new = price(year=2014, reference_year=2000, value=2, group="3:U")
    assert distribution([old, old, new], 2020)[0] == {0: 0.5, 2: 0.5}
    assert distribution([old, old, new], 2020, 7)[0] == pytest.approx(
        {0: 1 / 3, 2: 2 / 3}
    )
    assert distribution([old, new, replace(new, background="haste")], 2020)[
        0
    ] == pytest.approx({0: 1 / 3, 2: 2 / 3})


def test_cost_conditioning_reproducible_ledger_and_unknowns():
    rows = list(
        observations(
            [
                creature("Bear"),
                creature("New", year=2017, pt=(3, 2)),
                creature("Other", pips="UU", cost="{U}{U}", pt=(4, 6)),
            ]
        )
    )
    args = {
        "axis": "body",
        "cost": "{1}{U}",
        "feature": "vanilla",
        "family": "expansion",
        "rarity": "common",
        "year": 2020,
        "seed": 13,
        "half_life": 7,
    }
    result = quote(rows, **args)
    assert result == quote(rows, **args)
    assert result["observations"] == 2
    assert result["probabilities"] == pytest.approx({4: 1 / 3, 5: 2 / 3})
    assert result["draw"]["value"] == sum(result["draw"]["body"])
    assert quote(rows, **{**args, "rarity": "mythic"}) is None
    assert quote(rows, **{**args, "year": 2010}) is None
    with pytest.raises(ValueError):
        quote(rows, **{**args, "cost": "{X}"})


def test_crps_and_fractional_coverage():
    assert crps({2: 1}, -2) == 4
    assert crps({0: 0.5, 2: 0.5}, 1) == 0.5
    assert score({1: 1}, [1, 1, 2]) == pytest.approx(
        {"crps": 1 / 3, "coverage": 2 / 3, "width": 0}
    )


def test_only_past_years_in_tuning_and_one_vote_per_variant():
    past = [price(), price(year=2010, variant="B Bird", value=2)]
    future = [
        price(variant="C Bird", year=2020, value=3),
        price(variant="C Bird", year=2020, value=4),
        price(variant="D Another", year=2021, value=4, reference_year=2021),
    ]
    assert tune(past) == tune(past + future)
    fitted = tune(past)
    assert fitted["stats"]["half_life"] is None
    assert fitted["timing"]["half_life"] is None
    r = evaluate(past + future, fitted)["stats"]
    assert r["weighted"]["n"] == 1
    assert r["cases"][0]["values"] == [3, 4]
    assert r["weighted"]["crps"] == score({1: 0.5, 2: 0.5}, [3, 4])["crps"]
    assert r["decay_improvement_range"] is None


def test_replay_entire_backtest_and_original_price_pairs():
    data = json.loads((ROOT / "data/temporal_prices_v1.json").read_bytes())
    original = json.loads((ROOT / "data/vanilla_budget_v1.json").read_bytes())
    assert data["development"] == original["development"]
    rows = [Evidence(**r) for r in data["evidence"]]
    assert all(
        r.variant.split()[0] in data["development"]
        and (not r.reference or r.reference.split()[0] in data["development"])
        for r in rows
    )
    assert tune(rows) == data["fitted"]
    assert evaluate(rows, data["fitted"]) == data["evaluation"]
    for key, axis, feature in [
        ("draw_stats", "stats", "draw"),
        ("instant", "timing", "instant"),
        ("flying_mana", "mana", "flying"),
    ]:
        baseline = original["comparisons"][key]["same_family"]
        assert {(a, b, d) for g in baseline["matches"] for a, b, d in g} == {
            (r.reference, r.variant, r.value)
            for r in rows
            if r.axis == axis and r.feature == feature and not r.background
        }
    with pytest.raises(ValueError, match="predates"):
        forecast(data, axis="stats", year=2015)
    q = forecast(
        data,
        axis="timing",
        feature="instant",
        year=2020,
        seed=42,
        family="expansion",
        rarity="common",
    )
    assert q["latest_year"] < 2020 and sum(
        q["probabilities"].values()
    ) == pytest.approx(1)
