import json
import subprocess
import sys
from collections import Counter
from dataclasses import asdict, replace
from pathlib import Path

import pytest

from models.joint_affordability import (
    design,
    invalid_body,
    outlook,
    prepare,
    reconcile,
    settle,
)
from models.temporal_prices import Evidence, forecast

ROOT = Path(__file__).resolve().parents[1]
PRICES = json.loads((ROOT / "data/temporal_prices_v1.json").read_bytes())
DESIGNS = json.loads((ROOT / "data/vanilla_budget_v1.json").read_bytes())
GREEN = {"cost": "{1}{G}", "rarity": "common", "family": "expansion", "year": 2026}


def price(axis="stats", feature="flying", value=1, **kwargs):
    row = Evidence(
        axis,
        feature,
        "expansion",
        "common",
        "Creature",
        "2:U",
        "",
        f"SET {feature} {value}",
        2005,
        "REF Bear",
        2000,
        value,
    )
    return asdict(replace(row, **kwargs))


def body(pt=(2, 2)):
    return price("body", "vanilla", sum(pt), variant="REF Bear", reference="", body=pt)


def card(kind, pt, name=None, **kwargs):
    return {
        "kind": kind,
        "pt": list(pt),
        "year": 2005,
        "family": "expansion",
        "rarity": "common",
        "frame": "Creature",
        "mv": 2,
        "pips": "U",
        **kwargs,
    }


def world(evidence, cards, **kwargs):
    prices = {
        "version": 1,
        "test_start": 2020,
        "source": {"catalog_sha256": "x"},
        "fitted": {a: {"half_life": None} for a in ("body", "stats", "mana")},
        "evidence": evidence,
    }
    designs = {
        "version": 1,
        "source": {"catalog_sha256": "x"},
        "cards": {f"SET {i}": c for i, c in enumerate(cards)},
    }
    return prepare(
        prices,
        designs,
        **{
            "cost": "{1}{U}",
            "rarity": "common",
            "family": "expansion",
            "year": 2026,
            **kwargs,
        },
    )


# Ledger arithmetic


def test_ledger_charges_an_ability_once_and_shows_the_remainder():
    ledger = settle(5, "draw", 3, (1, 1))
    assert ledger["ability_costs"] == {"draw": 3}
    assert ledger["drawback_credits"] == {}
    assert ledger["remainder"] == 0
    reconcile(ledger)


def test_overspend_reconciles_as_a_negative_remainder():
    ledger = settle(4, "flying", 2, (2, 2))
    assert ledger["remainder"] == -2
    reconcile(ledger)


def test_defender_funds_the_body_as_one_credit():
    ledger = settle(4, "defender", -2, (0, 6))
    assert ledger["drawback_credits"] == {"defender": 2}
    assert ledger["ability_costs"] == {}
    assert ledger["remainder"] == 0
    reconcile(ledger)


def test_an_expensive_defender_is_charged_instead_of_credited():
    ledger = settle(4, "defender", 1, (0, 3))
    assert ledger["drawback_credits"] == {}
    assert ledger["ability_costs"] == {"defender": 1}


def test_negative_price_on_an_ordinary_ability_never_becomes_a_credit():
    ledger = settle(4, "reach", -1, (2, 2))
    assert ledger["drawback_credits"] == {}
    assert ledger["ability_costs"] == {"reach": 0}
    assert ledger["uncredited"] == {"reach": 1}
    assert ledger["remainder"] == 0
    reconcile(ledger)


@pytest.mark.parametrize("draw, whole, rounding", [(0.2, 4, 0.5), (0.7, 5, -0.5)])
def test_fractional_bonus_rounds_by_a_signed_visible_amount(draw, whole, rounding):
    ledger = settle(4, "vanilla", 0, (2, 2), bonus=0.5, draw=draw)
    assert ledger["designer_bonus"] == 0.5
    assert ledger["rounding"] == rounding
    assert ledger["remainder"] == whole - 4
    reconcile(ledger)


@pytest.mark.parametrize("field", ["remainder", "rounding", "power"])
def test_reconcile_rejects_an_altered_ledger(field):
    ledger = settle(5, "draw", 3, (1, 1))
    ledger[field] += 1
    with pytest.raises(ValueError, match="reconcile"):
        reconcile(ledger)


def test_reconcile_rejects_a_credit_from_an_ordinary_ability():
    ledger = settle(4, "reach", 0, (2, 2))
    ledger["drawback_credits"] = {"reach": 1}
    ledger["remainder"] += 1
    with pytest.raises(ValueError, match="drawback"):
        reconcile(ledger)


def test_body_rules_cover_toughness_power_and_idle_combat_keywords():
    assert invalid_body("vanilla", (1, 0))
    assert invalid_body("vanilla", (-1, 2))
    assert invalid_body("lifelink", (0, 3))
    assert not invalid_body("reach", (0, 3))
    assert not invalid_body("defender", (0, 5))


# One card


def test_independent_draw_overspends_while_joint_selection_fits():
    context = world(
        [body(), price(value=2)],
        [card("vanilla", (2, 2)), card("flying", (1, 1))],
    )
    records = [design(context, seed) for seed in range(40)]
    failed = [r for r in records if r["independent"]["reason"] == "overspend"]
    assert failed
    for r in failed:
        assert r["independent"]["ledger"]["remainder"] < 0
        assert r["joint"]["ledger"]["remainder"] >= 0
        assert r["attempts"][0] == r["independent"]
        assert r["attempts"][-1] == r["joint"]
        assert all(a["reason"] for a in r["attempts"][:-1])


def test_both_methods_keep_the_same_reference_and_one_quote_per_ability():
    context = world(
        [body(), price(value=0), price(value=2, group="3:U")],
        [card("vanilla", (2, 2)), card("flying", (2, 2))],
    )
    drawn = set()
    for seed in range(60):
        r = design(context, seed)
        quoted = r["quotes"]["flying"]["draw"]["value"]
        drawn.add(quoted)
        paid = {
            a["ledger"]["ability_costs"]["flying"]
            for a in r["attempts"]
            if a["feature"] == "flying"
        }
        assert paid <= {quoted}
        ledgers = [a["ledger"] for a in r["attempts"] if a["ledger"]]
        assert {ledger["starting_allowance"] for ledger in ledgers} == {4}
    assert drawn == {0, 2}


def test_missing_price_stays_unknown_and_is_never_selected():
    context = world([body()], [card("vanilla", (2, 2)), card("flying", (1, 1))])
    records = [design(context, seed) for seed in range(60)]
    blocked = [r for r in records if r["independent"]["reason"] == "unpriced"]
    assert blocked
    assert all(r["independent"]["ledger"] is None for r in blocked)
    assert all(r["quotes"]["flying"] is None for r in records)
    assert {r["joint"]["feature"] for r in records} == {"vanilla"}


def test_two_effect_designs_are_reported_as_unsupported():
    context = world(
        [body(), price(value=0)],
        [card("flying_draw", (1, 1))] * 20 + [card("vanilla", (2, 2))],
    )
    reasons = {design(context, s)["independent"]["reason"] for s in range(40)}
    assert "unsupported" in reasons
    assert "flying_draw" not in design(context, 0)["quotes"]


def test_colour_pie_limits_proposals_and_keeps_unseen_legal_drawbacks():
    context = world(
        [body()],
        [card("vanilla", (2, 2)), card("trample", (3, 1)), card("haste", (2, 1))],
    )
    assert not {"trample", "haste", "reach", "lifelink"} & set(context["features"])
    assert context["features"]["defender"] > 0
    assert context["off_colour"] == 2
    assert sum(context["features"].values()) == pytest.approx(1)


def test_red_cannot_propose_entry_draw():
    red = prepare(PRICES, DESIGNS, **{**GREEN, "cost": "{1}{R}"})
    assert "draw" not in red["features"]
    assert "haste" in red["features"]


def test_no_reference_and_nothing_affordable_are_reported_without_a_card():
    missing = world([price()], [card("vanilla", (2, 2))])
    r = design(missing, 1)
    assert (r["status"], r["joint"], r["attempts"]) == ("no_reference", None, [])

    broke = world([body((1, 1))], [card("vanilla", (3, 3))])
    r = design(broke, 1)
    assert r["status"] == "nothing_affordable"
    assert r["joint"] is None
    assert r["attempts"] == [r["independent"]]


def test_unspent_limit_is_an_explicit_setting():
    context = world([body()], [card("vanilla", (1, 1)), card("vanilla", (2, 2))])
    assert any(
        design(context, s)["joint"]["ledger"]["remainder"] == 2 for s in range(20)
    )
    strict = [design(context, s, max_remainder=0) for s in range(20)]
    assert all(r["joint"]["ledger"]["remainder"] == 0 for r in strict)
    assert any(r["independent"]["reason"] == "underspend" for r in strict)


def test_premium_uses_common_evidence_and_counts_rarity_once():
    context = prepare(PRICES, DESIGNS, **{**GREEN, "rarity": "mythic"}, premium=1.5)
    common = prepare(PRICES, DESIGNS, **GREEN)
    r = design(context, 7)
    assert r["inputs"]["rarity"] == "mythic"
    assert r["inputs"]["evidence_rarity"] == "common"
    assert r["reference"] == design(common, 7)["reference"]
    assert r["quotes"] == design(common, 7)["quotes"]
    assert r["joint"]["ledger"]["designer_bonus"] == 1.5
    unassisted = prepare(PRICES, DESIGNS, **{**GREEN, "rarity": "mythic"})
    assert design(unassisted, 7)["status"] == "no_reference"
    with pytest.raises(ValueError, match="premium"):
        prepare(PRICES, DESIGNS, **GREEN, premium=-1)


def test_newer_cards_cannot_enter_an_earlier_forecast():
    context = world(
        [body()],
        [card("vanilla", (2, 2)), card("vanilla", (9, 9), year=2026)],
    )
    assert [tuple(b["pt"]) for b in context["bodies"]] == [(2, 2)]
    with pytest.raises(ValueError, match="predates"):
        prepare(PRICES, DESIGNS, **{**GREEN, "year": 2015})


# Bundled evidence


def test_reference_matches_the_published_forecast_command():
    context = prepare(PRICES, DESIGNS, **GREEN)
    expected = forecast(
        PRICES,
        axis="body",
        feature="vanilla",
        cost="{1}{G}",
        family="expansion",
        rarity="common",
        year=2026,
        seed=42,
    )
    r = design(context, 42)
    assert r["reference"] == expected
    assert r["inputs"]["pips"] == "G"
    assert r["inputs"]["source"] == PRICES["source"]


def test_quotes_match_the_published_forecasts():
    r = design(prepare(PRICES, DESIGNS, **GREEN), 42)
    for feature, quoted in r["quotes"].items():
        assert quoted == forecast(
            PRICES,
            axis="stats",
            feature=feature,
            family="expansion",
            rarity="common",
            year=2026,
            seed=f"42:{feature}",
        )


def test_mana_estimate_stays_outside_the_ledger():
    context = prepare(PRICES, DESIGNS, **GREEN)
    r = next(
        r
        for s in range(200)
        if (r := design(context, s))["joint"]["feature"] == "trample"
    )
    assert r["extra_mana_comparison"]["axis"] == "mana"
    assert "mana" not in json.dumps(r["joint"]["ledger"])


@pytest.mark.parametrize("cost", ["{1}{G}", "{U}", "{3}{W}", "{2}{B}", "{2}{R}{R}"])
def test_every_ledger_reconciles_and_replays(cost):
    context = prepare(PRICES, DESIGNS, **{**GREEN, "cost": cost})
    for seed in range(50):
        r = design(context, seed)
        assert json.dumps(r) == json.dumps(design(context, seed))
        for a in r["attempts"]:
            if a["ledger"]:
                reconcile(a["ledger"])
        assert r["joint"]["reason"] is None


# Aggregates


def test_outlook_matches_the_sampler():
    context = prepare(PRICES, DESIGNS, **GREEN)
    n = 3000
    summary = outlook(context, range(n))
    records = [design(context, s) for s in range(n)]
    for method in ("independent", "joint"):
        seen = Counter(r[method]["feature"] for r in records)
        for feature, share in summary[method]["features"].items():
            assert seen[feature] / n == pytest.approx(share, abs=0.03)
    reasons = Counter(r["independent"]["reason"] or "accepted" for r in records)
    for reason, share in summary["outcomes"].items():
        assert reasons[reason] / n == pytest.approx(share, abs=0.03)
    assert sum(summary["outcomes"].values()) == pytest.approx(1)
    assert sum(summary["joint"]["features"].values()) == pytest.approx(1)


def test_outlook_counts_cards_with_nothing_affordable():
    broke = outlook(world([body((1, 1))], [card("vanilla", (3, 3))]), range(5))
    assert broke["cards"] == 5
    assert broke["nothing_affordable"] == 5
    assert broke["joint"]["features"] == {}


def test_default_generation_does_not_load_the_pilot():
    code = (
        "import sys, scripts.run_poc, generation.set_generator;"
        "sys.exit('models.joint_affordability' in sys.modules)"
    )
    subprocess.run([sys.executable, "-c", code], cwd=ROOT, check=True)


def test_study_replays_from_the_bundled_evidence():
    from scripts.audit_affordability import cell

    saved = json.loads((ROOT / "data/joint_affordability_v1.json").read_bytes())
    assert saved["source"] == PRICES["source"]
    keys = [(c["cost"], c["rarity"]) for c in saved["cells"]]
    assert len(keys) == len(set(keys)) == 100
    for want in (("{1}{G}", "common"), ("{U}", "common"), ("{1}{G}", "mythic")):
        old = saved["cells"][keys.index(want)]
        new = cell(PRICES, DESIGNS, *want, cards=saved["cards_per_cell"])
        assert json.loads(json.dumps(new)) == old


def test_outlook_measures_how_often_printed_pairs_would_fail():
    context = world(
        [body(), price(value=2)],
        [card("vanilla", (2, 2)), card("flying", (1, 1)), card("flying", (2, 2))],
    )
    summary = outlook(context, range(10))
    assert summary["printed"] == {
        "cards": 3,
        "outcomes": {
            "accepted": pytest.approx(2 / 3),
            "overspend": pytest.approx(1 / 3),
        },
    }
