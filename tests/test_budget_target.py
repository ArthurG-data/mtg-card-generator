import json
from collections import Counter
from pathlib import Path

import pytest

from models.budget_target import (
    build,
    outlook,
    plan,
    shape_weights,
    share_power,
    subtract,
)
from models.joint_affordability import invalid_body, reconcile

ROOT = Path(__file__).resolve().parents[1]
PRICES = json.loads((ROOT / "data/temporal_prices_v1.json").read_bytes())
DESIGNS = json.loads((ROOT / "data/vanilla_budget_v1.json").read_bytes())


def slot(cost="{1}{G}", **kwargs):
    query = {"rarity": "common", "family": "expansion", "year": 2026, **kwargs}
    return plan(PRICES, DESIGNS, cost=cost, **query)


def spent(card):
    ledger = card["ledger"]
    return ledger["power"] + ledger["toughness"] + sum(ledger["ability_costs"].values())


# One card


@pytest.mark.parametrize("cost", ["{1}{G}", "{B}", "{3}{W}", "{2}{U}", "{2}"])
def test_every_built_card_spends_its_whole_budget(cost):
    context = slot(cost)
    built = 0
    for seed in range(80):
        r = build(context, seed)
        assert json.dumps(r) == json.dumps(build(context, seed))
        if r["status"] != "built":
            assert r["card"] is None
            continue
        built += 1
        ledger = r["card"]["ledger"]
        reconcile(ledger)
        assert ledger["remainder"] == 0
        assert ledger["starting_allowance"] == r["budget"]["draw"]
        assert r["card"]["body"] == [ledger["power"], ledger["toughness"]]
        assert not invalid_body(r["card"]["feature"], r["card"]["body"])
    assert built > 40


def test_ability_is_chosen_before_the_budget_and_price_are_seen():
    cheap, dear = slot(mix={"draw": 1}), slot("{4}{G}", mix={"draw": 1})
    mixed = {"draw": 1, "vanilla": 1}
    for seed in range(30):
        assert build(cheap, seed)["feature"] == build(dear, seed)["feature"] == "draw"
        assert (
            build(slot(mix=mixed), seed)["feature"]
            == build(slot("{4}{G}", mix=mixed), seed)["feature"]
        )


def test_an_expensive_ability_buys_a_smaller_body():
    draw, plain = (outlook(slot(mix={f: 1}))["totals"][f] for f in ("draw", "vanilla"))
    size = [sum(k * p for k, p in t.items()) for t in (draw, plain)]
    assert size[0] == pytest.approx(size[1] - 2.7, abs=0.35)


def test_defender_credit_is_spent_on_the_body():
    context = slot("{1}{W}", mix={"defender": 1})
    credited = [
        r["card"]
        for s in range(60)
        if (r := build(context, s))["card"] and r["card"]["ledger"]["drawback_credits"]
    ]
    assert credited
    for card in credited:
        ledger = card["ledger"]
        assert sum(card["body"]) == ledger["starting_allowance"] + sum(
            ledger["drawback_credits"].values()
        )


def test_defenders_are_larger_but_less_aggressive_than_plain_creatures():
    # Red is left out. Its printed defenders, such as a 4/1 and a 5/2, do lean on power.
    for cost in ("{1}{W}", "{1}{U}"):
        wall, plain = (outlook(slot(cost, mix={f: 1})) for f in ("defender", "vanilla"))
        assert wall["mean_total"] > plain["mean_total"] + 1
        share = wall["mean_power"]["defender"] / wall["mean_total"]
        assert share < 0.85 * plain["mean_power"]["vanilla"] / plain["mean_total"]


def test_accepted_prices_match_quoted_prices_when_everything_can_be_paid():
    paid = outlook(slot("{4}{G}", mix={"draw": 1}))["mean_price"]["draw"]
    assert paid["paid"] == pytest.approx(paid["quoted"], abs=1e-3)


def test_an_ability_the_budget_cannot_pay_for_is_reported():
    context = slot("{G}", mix={"draw": 1})
    records = [build(context, s) for s in range(80)]
    failed = [r for r in records if r["status"] == "cannot_pay"]
    assert failed
    for r in failed:
        assert r["card"] is None
        price = r["price"]["draw"]["value"]
        assert r["budget"]["draw"] - price < 1


def test_missing_evidence_blocks_the_card_without_a_substitute():
    assert (
        build(slot(rarity="uncommon", mix={"flying": 1}, cost="{1}{W}"), 1)["status"]
        == "unpriced"
    )
    assert build(slot(rarity="rare"), 1)["status"] == "no_budget"
    blue = slot("{1}{U}")
    statuses = {
        r["feature"]: r["status"]
        for s in range(200)
        if (r := build(blue, s))["status"] == "unsupported"
    }
    assert statuses == {"flying_draw": "unsupported"}


def test_premium_raises_the_target_once():
    base, rare = slot(), slot(rarity="rare", premium=2)
    for seed in range(20):
        a, b = build(base, seed), build(rare, seed)
        assert a["feature"] == b["feature"]
        if a["card"] and b["card"]:
            assert spent(b["card"]) == spent(a["card"]) + 2


@pytest.mark.parametrize(
    "mix, message",
    [
        ({"flying": 1}, "colour"),
        ({"cascade": 1}, "Unknown"),
        ({"trample": -1}, "weights"),
        ({}, "weights"),
    ],
)
def test_designer_mix_is_validated(mix, message):
    with pytest.raises(ValueError, match=message):
        slot(mix=mix)


# Shape


def test_power_share_keeps_the_total_and_legal_stats():
    assert share_power((2, 2), 5) in {(2, 3), (3, 2)}
    assert share_power((0, 5), 7)[0] <= 1
    for pt in ((0, 1), (9, 1), (1, 9)):
        for total in range(1, 12):
            power, toughness = share_power(pt, total)
            assert power + toughness == total and power >= 0 and toughness >= 1
    assert share_power((2, 2), 8) == (4, 4)
    assert share_power((3, 2), 5) == (3, 2)
    assert share_power((1, 4), 5) == (1, 4)


def test_shapes_prefer_the_same_ability_colour_and_size():
    def card(kind="vanilla", pips="W", pt=(2, 2)):
        return {"kind": kind, "pips": pips, "pt": list(pt)}

    setting = {"matches": 1, "colour": 3, "size": 2}
    cards = [card(), card(pips="G"), card(pt=(5, 5)), card("reach")]
    one = shape_weights(cards, "reach", "G", 4, setting)
    plain, colour, large, ability = one
    assert colour > plain > large
    assert sum(one) == pytest.approx(1)
    many = shape_weights([*cards, *[card("reach")] * 9], "reach", "G", 4, setting)
    assert sum(many[3:]) > 2 * ability
    assert shape_weights([card()], "reach", "G", 4, setting) == [1]


def test_defenders_copy_only_defender_bodies():
    context = slot("{1}{W}", mix={"defender": 1})
    for seed in range(40):
        card = build(context, seed)["card"]
        assert DESIGNS["cards"][card["shape_source"]]["kind"] == "defender"


def test_recorded_shape_source_explains_the_body():
    r = next(r for s in range(50) if (r := build(slot(), s))["status"] == "built")
    source = DESIGNS["cards"][r["card"]["shape_source"]]
    total = sum(r["card"]["body"])
    assert tuple(r["card"]["body"]) == share_power(source["pt"], total)


# Aggregates


def test_subtract_combines_budget_and_price_exactly():
    assert subtract({4: 0.5, 5: 0.5}, "draw", {1: 0.5, 3: 0.5}) == pytest.approx(
        {1: 0.25, 2: 0.25, 3: 0.25, 4: 0.25}
    )
    assert subtract({4: 1}, "defender", {-2: 1}) == {6: 1}
    assert subtract({4: 1}, "reach", {-1: 1}) == {4: 1}


def test_outlook_matches_the_sampler():
    context = slot("{U}")
    n = 4000
    summary = outlook(context)
    records = [build(context, s) for s in range(n)]
    status = Counter(r["status"] for r in records)
    for name, share in summary["status"].items():
        assert status[name] / n == pytest.approx(share, abs=0.03)
    built = [r["card"] for r in records if r["card"]]
    mix = Counter(c["feature"] for c in built)
    for feature, share in summary["built_mix"].items():
        assert mix[feature] / len(built) == pytest.approx(share, abs=0.03)
    total = sum(sum(c["body"]) for c in built) / len(built)
    assert total == pytest.approx(summary["mean_total"], abs=0.08)
    assert sum(summary["status"].values()) == pytest.approx(1)


def test_requested_mix_survives_at_an_ordinary_cost():
    wanted = {"vanilla": 0.4, "draw": 0.2, "trample": 0.2, "reach": 0.2}
    summary = outlook(slot("{2}{G}", mix=wanted))
    assert summary["requested_mix"] == pytest.approx(wanted)
    for feature, share in wanted.items():
        assert summary["built_mix"][feature] == pytest.approx(share, abs=0.02)


def test_later_cards_never_change_an_earlier_plan():
    early = {
        **DESIGNS,
        "cards": {k: c for k, c in DESIGNS["cards"].items() if c["year"] < 2021},
    }
    query = {
        "cost": "{2}{G}",
        "rarity": "common",
        "family": "expansion",
        "year": 2021,
    }
    for seed in range(20):
        assert build(plan(PRICES, DESIGNS, **query), seed) == build(
            plan(PRICES, early, **query), seed
        )


def test_study_replays_from_the_bundled_evidence():
    from scripts.audit_target import SUMMARY, study

    saved = json.loads(SUMMARY.read_bytes())
    fresh = json.loads(json.dumps(study(PRICES, DESIGNS)))

    def compare(a, b):
        assert type(a) is type(b)
        if isinstance(a, dict):
            assert a.keys() == b.keys()
            for k in a:
                compare(a[k], b[k])
        elif isinstance(a, list):
            assert len(a) == len(b)
            for x, y in zip(a, b, strict=True):
                compare(x, y)
        else:
            assert a == (pytest.approx(b, abs=1e-6) if isinstance(b, float) else b)

    compare(saved, fresh)
