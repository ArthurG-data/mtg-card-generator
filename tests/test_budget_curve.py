import json
from pathlib import Path

import pytest

from models.budget_curve import (
    HALF_LIFE,
    backtest,
    fit,
    forecast,
    mass,
    terms,
    tune,
    vanillas,
)
from models.joint_affordability import design, judge, outlook, prepare, reconcile
from models.temporal_prices import quantile

ROOT = Path(__file__).resolve().parents[1]
PRICES = json.loads((ROOT / "data/temporal_prices_v1.json").read_bytes())
DESIGNS = json.loads((ROOT / "data/vanilla_budget_v1.json").read_bytes())
CARDS = vanillas(DESIGNS)
SETTING = {"shape": "t5", "spread": 0.25, "matches": 2}
COMMON = {"rarity": "common", "family": "expansion", "year": 2026}


def slot(mv, pips, **kwargs):
    frame = "Creature" if pips else "Artifact Creature"
    return {
        "mv": mv,
        "pips": pips,
        "rarity": "common",
        "family": "expansion",
        "frame": frame,
        **kwargs,
    }


def card(pt, mv=2, pips="G", year=2010, **kwargs):
    return {**slot(mv, pips), "year": year, "pt": [pt - 1, 1], "source": "X", **kwargs}


def mean(m):
    return sum(k * p for k, p in m.items())


@pytest.mark.parametrize("shape", ["poisson", "normal", "t5"])
def test_every_shape_gives_whole_positive_budgets(shape):
    m = mass(5, 0.8, shape)
    assert sum(m.values()) == pytest.approx(1)
    assert all(isinstance(k, int) and k >= 1 for k in m)
    assert mean(m) == pytest.approx(5, abs=0.05)


def test_poisson_is_wider_than_the_rounded_bell_curves():
    def width(shape):
        m = mass(5, 0.8, shape)
        return quantile(m, 0.9) - quantile(m, 0.1)

    assert width("poisson") > 2 * width("t5")


def test_budget_rises_from_artifact_to_one_pip_to_two():
    for mv in (2, 3, 4, 5):
        means = [
            forecast(CARDS, slot(mv, pips), 2026, SETTING)["mean"]
            for pips in ("", "G", "GG")
        ]
        assert means == sorted(means)
        assert means[2] - means[0] > 1


def test_terms_add_up_to_the_curve_mean():
    curve = fit(CARDS, 2026, 0.25)
    parts = terms(curve, slot(2, "G"), 2026)
    assert set(parts) == {"base", "mana", "pips", "rarity", "year", "colour"}
    f = forecast(CARDS, slot(2, "G"), 2026, SETTING)
    assert f["terms"] == parts
    assert f["curve_mean"] == pytest.approx(sum(parts.values()))
    assert parts["rarity"] == 0


def test_exact_matches_gain_weight_and_disappear_when_absent():
    absent = forecast(CARDS, slot(1, "B"), 2026, SETTING)
    assert absent["match_weight"] == 0 and absent["matches"] == []
    few = forecast(CARDS, slot(2, "G"), 2026, SETTING)
    many = forecast(CARDS, slot(3, "G"), 2026, SETTING)
    assert 0 < few["match_weight"] < many["match_weight"] < 1
    assert len(few["matches"]) == 2


def test_later_cards_never_change_an_earlier_forecast():
    history = [c for c in CARDS if c["year"] < 2015]
    for s in (slot(2, "G"), slot(4, "RR")):
        assert forecast(CARDS, s, 2015, SETTING) == forecast(history, s, 2015, SETTING)


def test_rare_budgets_are_not_invented():
    assert {c["rarity"] for c in CARDS} == {"common", "uncommon"}
    assert forecast(CARDS, slot(2, "G", rarity="rare"), 2026, SETTING) is None


def test_colour_stays_small_without_evidence():
    neutral = [
        card(mv * 2 + len(p), mv, p, year)
        for mv in (1, 2, 3, 4)
        for p in ("W", "UU", "B")
        for year in (2000, 2010)
    ]
    once = fit([*neutral, card(8, 2, "G")], 2026, 0)["coef"]["G"]
    often = fit([*neutral, *[card(8, 2, "G")] * 12], 2026, 0)["coef"]["G"]
    assert 0 < once < often < 3


def test_tuning_ignores_the_later_test_period():
    grid = [SETTING, {**SETTING, "shape": "poisson"}]
    early = [c for c in CARDS if c["year"] < 2020]
    assert tune(CARDS, grid) == tune(early, grid)
    assert tune(CARDS, grid)["chosen"] == SETTING


def test_backtest_counts_exact_and_unmatched_cards():
    r = backtest(CARDS, SETTING, 2010, 2020)
    assert r["n"] == 137
    assert r["matched"]["n"] == 102
    assert r["matched"]["exact_crps"] == pytest.approx(
        next(
            c["crps"]
            for c in PRICES["fitted"]["body"]["candidates"]
            if c["half_life"] == HALF_LIFE
        ),
        abs=1e-3,
    )
    assert PRICES["fitted"]["body"]["half_life"] == HALF_LIFE


# Joint selection


def curve_context(cost="{1}{G}", **kwargs):
    return prepare(PRICES, DESIGNS, cost=cost, budget=SETTING, **{**COMMON, **kwargs})


def test_curve_budget_is_sampled_recorded_and_reconciled():
    context = curve_context()
    drawn = set()
    for seed in range(60):
        r = design(context, seed)
        assert json.dumps(r) == json.dumps(design(context, seed))
        assert r["inputs"]["budget"] == SETTING
        allowance = r["reference"]["draw"]
        drawn.add(allowance)
        for a in r["attempts"]:
            if a["ledger"]:
                assert a["ledger"]["starting_allowance"] == allowance
                reconcile(a["ledger"])
    assert len(drawn) > 2


def test_default_budget_is_still_the_single_vanilla():
    r = design(prepare(PRICES, DESIGNS, cost="{1}{G}", **COMMON), 42)
    assert r["reference"]["draw"]["variant"] == "DFT Jibbirik Omnivore"
    assert r["inputs"]["budget"] is None


def test_curve_fills_costs_without_a_vanilla_but_not_rare():
    assert design(curve_context("{B}"), 1)["reference"] is not None
    assert design(curve_context(rarity="rare"), 1)["status"] == "no_reference"
    r = design(curve_context(rarity="rare", premium=2), 1)
    assert r["attempts"][0]["ledger"]["designer_bonus"] == 2


def test_ceiling_judges_against_the_range_instead_of_one_draw():
    context = curve_context()
    top = quantile(context["budget"]["probabilities"], 0.9)
    seen = set()
    for seed in range(300):
        for a in design(context, seed, ceiling=0.9)["attempts"]:
            ledger = a["ledger"]
            if not ledger or a["reason"] == "invalid_body":
                continue
            spent = (
                ledger["power"]
                + ledger["toughness"]
                + sum(ledger["ability_costs"].values())
                - sum(ledger["drawback_credits"].values())
            )
            assert (a["reason"] == "overspend") == (spent > top)
            seen.add(a["reason"])
            reconcile(ledger)
    assert seen == {None, "overspend"}
    with pytest.raises(ValueError, match="ceiling"):
        design(prepare(PRICES, DESIGNS, cost="{1}{G}", **COMMON), 1, ceiling=0.9)


def test_range_check_separates_printed_from_random_cards_better():
    context = curve_context("{2}{G}")
    drawn = outlook(context, range(300))
    ranged = outlook(context, range(300), ceiling=0.9)

    def rate(o, who):
        outcomes = o["printed"]["outcomes"] if who == "printed" else o["outcomes"]
        return outcomes.get("overspend", 0)

    assert rate(ranged, "printed") < rate(drawn, "printed")
    assert rate(ranged, "printed") < rate(ranged, "random")


def test_judge_checks_one_named_design_against_the_same_budget():
    context = curve_context()
    r = design(context, 5)
    first = r["attempts"][0]
    assert judge(context, 5, first["feature"], first["body"]) == first["reason"]
    assert judge(context, 5, "vanilla", (9, 9), ceiling=0.9) == "overspend"


def test_study_replays_from_the_bundled_evidence():
    from scripts.audit_budget import SUMMARY, study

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
    assert saved["tuning"]["chosen"] == SETTING
