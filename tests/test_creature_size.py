import json
from pathlib import Path

import pytest

from models.budget_curve import vanillas
from models.budget_target import build, outlook, plan
from models.creature_size import (
    ABILITIES,
    FIRST,
    FROZEN,
    Sizes,
    describe,
    errors,
    forecast,
    price,
    quote,
    whole_points,
)
from models.joint_affordability import FEATURES, reconcile
from scripts.audit_size import RESERVED, load, scorer

ROOT = Path(__file__).resolve().parents[1]
PRICES = json.loads((ROOT / "data/temporal_prices_v1.json").read_bytes())
DESIGNS = json.loads((ROOT / "data/vanilla_budget_v1.json").read_bytes())
STUDY = json.loads((ROOT / "data/creature_size_study_v1.json").read_bytes())
DATA, CREATURES = load()
PLAIN = vanillas(DESIGNS)
BEAR = {
    "mv": 2,
    "pips": "G",
    "rarity": "common",
    "family": "expansion",
    "frame": "Creature",
}


@pytest.fixture(scope="module")
def sizes():
    return Sizes(CREATURES, FIRST)


def invented(change=0.0, start=2000, stop=2020):
    """Flying costs one point in 2000 and drifts by `change` a year. Plain size is flat."""
    out = []
    for year in range(start, stop):
        for mv in (1, 2, 3, 4, 5):
            for abilities in ([], ["flying"]):
                cost = (1 + change * (year - 2000)) if abilities else 0
                out.append(
                    {
                        "set": f"S{year}",
                        "year": year,
                        "mv": mv,
                        "pips": "U",
                        "uncommon": False,
                        "words": 0,
                        "abilities": abilities,
                        "pt": 2 * mv + 4 - cost,
                    }
                )
    return Sizes(out)


def catalogue(**change):
    card = {
        "code": "TST",
        "cost": "{1}{G}",
        "front": ["Creature"],
        "kw": [],
        "layout": "normal",
        "mv": 2,
        "name": "Test Bear",
        "power": "2",
        "rarity": "common",
        "reprint": False,
        "supers": [],
        "text": "",
        "toughness": "2",
    }
    return {**card, **change}


# Reading cards


def test_abilities_and_other_text_are_separated():
    text = (
        "Flying, vigilance\nWhen this creature enters, draw a card.\n{T}: Add one mana."
    )
    r = describe({"release": "2024-02-01"}, catalogue(text=text))
    assert r["abilities"] == ["draw", "flying", "vigilance"]
    assert r["words"] == 4
    assert (r["year"], r["mv"], r["pips"], r["pt"]) == (2024, 2, "G", 4)


@pytest.mark.parametrize(
    "change",
    [
        {"rarity": "rare"},
        {"reprint": True},
        {"layout": "transform"},
        {"supers": ["Legendary"]},
        {"cost": "{X}{G}"},
        {"power": "*"},
        {"toughness": "0"},
        {"front": ["Instant"]},
    ],
)
def test_cards_outside_the_sample_are_skipped(change):
    assert describe({"release": "2024-02-01"}, catalogue(**change)) is None


def test_reserved_sets_are_not_in_the_bundled_rows():
    split = json.loads((ROOT / "data/component_audit_v1.json").read_bytes())["split"]
    used = {r["set"] for r in CREATURES}
    assert used <= set(split["development"])
    assert not used & {*split["holdout"], *split["later_other"]}
    assert set(RESERVED) == set(split["legacy_overlap"])


# Prices by year


def test_a_price_follows_its_year():
    model = invented(change=0.1)
    early, late = (
        price(model.fit(2020, 5, 1, y), {**BEAR, "pips": "U"}, y, "flying")
        for y in (2003, 2018)
    )
    # The truth is 1.3 and 2.8. Averaging nearby years pulls both towards the middle.
    assert 1.3 < early < 1.7
    assert 2.2 < late < 2.8


def test_a_steady_price_stays_put():
    model = invented()
    for year in (2003, 2018):
        found = price(
            model.fit(2020, 5, 1, year), {**BEAR, "pips": "U"}, year, "flying"
        )
        assert found == pytest.approx(1, abs=0.1)


def test_later_cards_never_change_an_earlier_forecast(sizes):
    known = Sizes([r for r in CREATURES if r["year"] < 2022], FIRST)
    for f in ("flying", "lifelink"):
        assert (
            quote(sizes, BEAR, 2022, f, FIRST)[0]
            == quote(known, BEAR, 2022, f, FIRST)[0]
        )
    assert forecast(sizes, PLAIN, BEAR, 2022, FIRST) == forecast(
        known, PLAIN, BEAR, 2022, FIRST
    )


def test_an_ability_nobody_has_printed_stays_unpriced():
    assert quote(invented(), BEAR, 2020, "reach", FIRST) is None
    with pytest.raises(ValueError, match="Unknown ability"):
        price(invented().fit(2020, 5, 1), BEAR, 2020, "banding")
    with pytest.raises(ValueError, match="predates"):
        invented().fit(1990, 5, 1)


@pytest.mark.parametrize("value", [-0.3, 0, 0.4, 1, 2.75])
def test_whole_points_keep_the_average(value):
    odds = whole_points(value)
    assert len(odds) <= 2
    assert sum(odds.values()) == pytest.approx(1)
    assert sum(k * p for k, p in odds.items()) == pytest.approx(value)


def test_budget_is_a_distribution_that_exact_matches_pull(sizes):
    f = forecast(sizes, PLAIN, BEAR, 2026, FIRST)
    assert sum(f["probabilities"].values()) == pytest.approx(1)
    assert min(f["probabilities"]) >= 1
    assert 0 < f["match_weight"] < 1
    assert forecast(sizes, [], BEAR, 2026, FIRST)["match_weight"] == 0
    assert forecast(sizes, PLAIN, {**BEAR, "rarity": "rare"}, 2026, FIRST) is None


# Building cards


def slot(sizes=None, cost="{1}{G}", **kwargs):
    query = {"rarity": "common", "family": "expansion", "year": 2026, **kwargs}
    return plan(PRICES, DESIGNS, cost=cost, sizes=sizes, **query)


@pytest.mark.parametrize("rarity", ["common", "uncommon"])
def test_cards_still_reconcile_and_spend_everything(sizes, rarity):
    context = slot(sizes, "{2}{W}", rarity=rarity)
    assert context["inputs"]["prices"] == "yearly"
    built = 0
    for seed in range(60):
        r = build(context, seed)
        assert json.dumps(r) == json.dumps(build(context, seed))
        if r["status"] == "built":
            built += 1
            reconcile(r["card"]["ledger"])
            assert r["card"]["ledger"]["remainder"] == 0
    assert built > 50


def test_yearly_prices_are_opt_in(sizes):
    assert "prices" not in slot()["inputs"]
    assert slot() == slot(None)
    with pytest.raises(ValueError, match="not both"):
        slot(sizes, budget={"shape": "t5", "spread": 0.25, "matches": 2})


def test_a_premium_uses_the_common_price(sizes):
    rare = slot(sizes, rarity="rare", premium=2)
    assert rare["budget"] == slot(sizes)["budget"]
    assert rare["stats"] == slot(sizes)["stats"]
    assert slot(sizes, rarity="rare")["budget"] is None
    assert outlook(slot(sizes, rarity="rare")) is None


# The bundled study


def test_settings_come_from_the_earlier_decade(sizes):
    tuning = STUDY["tuning"]
    assert tuning["chosen"] == FIRST
    assert min(tuning["years"], key=lambda r: r["error"])["half_life"] == 5
    assert min(tuning["finish"], key=lambda r: r["crps"])["matches"] == 8
    best = min(r["crps"] for r in tuning["finish"])
    assert scorer(sizes, DESIGNS)(FIRST, 2010, 2020) == pytest.approx(best)


def test_study_replays_from_the_bundled_rows(sizes):
    assert DATA["source"] == PRICES["source"] == STUDY["source"]
    assert len(CREATURES) == STUDY["creatures"]
    moving, frozen = (
        [e for _, e in errors(sizes, 5, s, 2020, 2026)] for s in (1, FROZEN)
    )
    gain = sum(frozen) / len(frozen) - sum(moving) / len(moving)
    saved = STUDY["gains"]["2020_onward"]["ability_prices_fixed"]
    assert gain == pytest.approx(saved["gain"])
    last = STUDY["prices"]["flying"]["price"][-1]
    slot = {**BEAR, "mv": 3}
    assert price(sizes.fit(2026, 5, 1, 2025), slot, 2025, "flying") == pytest.approx(
        last, abs=1e-3
    )
    assert set(FEATURES) <= set(ABILITIES)


def test_reserved_result_used_the_locked_model():
    tested = json.loads((ROOT / "data/creature_size_reserved_v1.json").read_bytes())
    assert tested["setting"] == FIRST
    assert tested["sets"] == list(RESERVED)
    assert tested["source"] == DATA["source"]
    assert tested["passed"] == {
        "ability_prices_move": tested["gains"]["ability_prices_fixed"]["gain"] > 0,
        "year_weights_help": tested["gains"]["everything_fixed"]["gain"] > 0,
        "average_miss": abs(tested["mean_miss"]) <= 0.3,
    }
