import json
from pathlib import Path

import pytest

from models.budget_target import build, likeness, outlook, plan, shape_weights
from models.creature_size import CURRENT, SECOND, Sizes, pair_price, price, quote
from models.joint_affordability import allowed, compatible, reconcile, settle
from scripts.audit_pairs import compare
from scripts.audit_size import load

ROOT = Path(__file__).resolve().parents[1]
PRICES = json.loads((ROOT / "data/temporal_prices_v1.json").read_bytes())
DESIGNS = json.loads((ROOT / "data/vanilla_budget_v1.json").read_bytes())
STUDY = json.loads((ROOT / "data/ability_pairs_v1.json").read_bytes())
SLOT = {"mv": 3, "pips": "W", "rarity": "common"}
SIZES = Sizes(load()[1])
NOW = SIZES.fit(2026, CURRENT["half_life"], CURRENT["shrink"])


def slot(cost="{2}{W}", sizes=SIZES, **kwargs):
    query = {"rarity": "common", "family": "expansion", "year": 2026, **kwargs}
    return plan(PRICES, DESIGNS, cost=cost, sizes=sizes, **query)


# Which pairs are legal


def test_pairs_follow_the_generators_rules():
    assert compatible("flying+vigilance")
    assert not compatible("flying+reach")
    assert not compatible("defender+haste")
    assert not compatible("first strike+double strike")
    assert not compatible("flying+flying")
    assert allowed("flying+vigilance", "W")
    assert not allowed("flying+haste", "W")
    assert allowed("flying+haste", "RW")
    assert allowed("draw+flying", "U")


@pytest.mark.parametrize(
    ("mix", "message"),
    [
        ({"defender+vigilance": 1}, "do not work together"),
        ({"flying+haste": 1}, "outside this card's colours"),
        ({"flying+banding": 1}, "Unknown ability"),
        ({"flying+lifelink+vigilance": 1}, "Too many abilities"),
    ],
)
def test_a_mix_with_a_bad_pair_is_refused(mix, message):
    with pytest.raises(ValueError, match=message):
        slot(mix=mix)


def test_pairs_need_the_year_aware_model():
    with pytest.raises(ValueError, match="Too many abilities"):
        slot(sizes=None, mix={"flying+vigilance": 1})
    with pytest.raises(ValueError, match="Unknown ability"):
        slot(sizes=None, mix={"first strike": 1})
    assert slot(mix={"first strike": 1})["stats"]["first strike"]


def test_order_does_not_matter():
    one, other = (
        slot(mix=m) for m in ({"flying+vigilance": 1}, {"vigilance+flying": 1})
    )
    assert one["features"] == other["features"] == {"flying+vigilance": 1}
    both = slot(mix={"flying+vigilance": 1, "vigilance+flying": 1, "vanilla": 2})
    assert both["features"] == {"flying+vigilance": 0.5, "vanilla": 0.5}


# What a pair costs


def test_a_pair_costs_less_than_two_prices_but_not_less_than_one():
    for pair in ("flying+vigilance", "flying+lifelink", "first strike+flying"):
        p = pair_price(NOW, SLOT, 2026, pair)
        assert max(p["alone"].values()) <= p["price"] < sum(p["alone"].values())
        assert p["discount"] == pytest.approx(sum(p["alone"].values()) - p["price"])


def test_a_free_ability_never_pays_for_another():
    blue = {**SLOT, "mv": 1, "pips": "U"}
    assert price(NOW, blue, 2026, "flash") < 0
    p = pair_price(NOW, blue, 2026, "flash+flying")
    assert p["alone"]["flash"] == 0
    assert p["price"] == p["alone"]["flying"]
    assert p["raised_by_rule"] > 0


def test_defender_never_returns_more_in_a_pair():
    for mv in range(1, 7):
        green = {**SLOT, "mv": mv, "pips": "G"}
        p = pair_price(NOW, green, 2026, "defender+reach")
        assert p["price"] >= p["alone"]["defender"]


def test_a_pair_needs_evidence_for_both_abilities():
    known = Sizes([r for r in SIZES.creatures if "prowess" not in r["abilities"]])
    blue = {**SLOT, "pips": "U"}
    assert quote(known, blue, 2026, "flying+prowess", CURRENT) is None
    assert quote(known, blue, 2026, "flying", CURRENT)
    # The exact pair may be new as long as each ability is known.
    new = quote(SIZES, blue, 2026, "defender+prowess", CURRENT)[0]
    assert new["cards"] == 0
    assert new["latest_year"] is None
    with pytest.raises(ValueError, match="two different"):
        price(NOW, SLOT, 2026, "flying+flying")


# Building cards


@pytest.mark.parametrize(
    ("cost", "pair"),
    [("{2}{W}", "flying+vigilance"), ("{2}{G}", "defender+reach")],
)
def test_pair_cards_spend_the_whole_budget(cost, pair):
    context = slot(cost, mix={pair: 1})
    built = [r for s in range(60) if (r := build(context, s))["status"] == "built"]
    assert len(built) > 50
    for r in built:
        ledger = r["card"]["ledger"]
        reconcile(ledger)
        assert ledger["remainder"] == 0
        assert set(ledger["drawback_credits"]) <= {"defender"}
        assert r["feature"] == pair
        assert set(r["price"]["alone"]) == set(pair.split("+"))


def test_credit_is_named_after_the_drawback_and_counted_once():
    ledger = settle(5, "defender+reach", -1, (1, 5))
    assert ledger["drawback_credits"] == {"defender": 1}
    assert ledger["ability_costs"] == {}
    reconcile(ledger)
    assert settle(5, "haste+trample", -1, (3, 2))["drawback_credits"] == {}


def test_exact_shares_match_the_sampler():
    context = slot(mix={"flying+lifelink": 1, "vanilla": 1})
    o = outlook(context)
    totals = [
        sum(r["card"]["body"])
        for s in range(3000)
        if (r := build(context, s))["status"] == "built"
        and r["feature"] == "flying+lifelink"
    ]
    exact = sum(k * p for k, p in o["totals"]["flying+lifelink"].items())
    assert sum(totals) / len(totals) == pytest.approx(exact, abs=0.12)


def test_historical_mix_includes_legal_pairs_only():
    features = slot()["features"]
    pairs = [f for f in features if "+" in f]
    assert "flying+vigilance" in pairs
    assert all(allowed(f, "W") for f in features if f != "vanilla")
    assert sum(features.values()) == pytest.approx(1)


# Shapes


def test_shapes_prefer_cards_that_share_abilities():
    assert likeness("flying+vigilance", "flying+vigilance") == 1
    assert likeness("flying", "flying+vigilance") == 0.5
    assert likeness("vanilla", "flying+vigilance") == 0
    assert likeness("reach", "defender+reach") == 0
    assert likeness("defender", "defender+reach") == 0.5
    cards = [
        {"kind": k, "pt": [2, 2], "pips": "W"}
        for k in ("flying+vigilance", "flying", "vanilla")
    ]
    setting = {"matches": 1, "colour": 3, "size": 1}
    weights = shape_weights(cards, "flying+vigilance", "W", 4, setting)
    assert weights[0] > weights[1] > weights[2] > 0
    assert sum(weights) == pytest.approx(1)


# The bundled study


def test_study_replays_from_the_bundled_rows():
    assert STUDY["source"] == PRICES["source"]
    replay = compare(Sizes(load()[1], SECOND), DESIGNS, 2020, 2026)
    saved = STUDY["comparison"]["2020_onward"]
    assert replay["n"] == saved["n"]
    for method in ("copy", "sum", "pair"):
        assert replay[method]["crps"] == pytest.approx(saved[method]["crps"])
