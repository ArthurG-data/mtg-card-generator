"""Fit and test the budget distribution, or show the budget for one mana cost."""

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from random import Random

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from models.budget_curve import (
    RARITIES,
    backtest,
    fit,
    forecast,
    tune,
    vanillas,
)
from models.joint_affordability import FEATURES, judge, outlook, prepare
from models.price_backtest import TEST_YEAR, TUNE_YEAR
from models.vanilla_budget import mana

PRICES = ROOT / "data/temporal_prices_v1.json"
DESIGNS = ROOT / "data/vanilla_budget_v1.json"
SUMMARY = ROOT / "data/budget_curve_v1.json"
YEAR = 2026
CEILING = 0.9
SEEDS = 1000
RESAMPLES = 500


def slot(cost, rarity="common", family="expansion"):
    mv, pips = mana(cost)
    return {
        "mv": mv,
        "pips": pips,
        "rarity": rarity,
        "family": family,
        "frame": "Creature" if pips else "Artifact Creature",
    }


def factors(cards, setting):
    """Resample whole sets, so cards from one set move together."""

    def effects(sample):
        c = fit(sample, YEAR, setting["spread"])["coef"]
        centre = sum(c[k] for k in "WUBRG") / 5
        return {
            "One more mana": c["mana"],
            "One more coloured pip": c["pips"],
            "Uncommon instead of common": c["rarity"],
            "Ten years newer": c["year"],
            **{k: c[k] - centre for k in "WUBRG"},
        }

    codes = sorted({c["code"] for c in cards})
    by_code = {code: [c for c in cards if c["code"] == code] for code in codes}
    rng = Random(0)
    draws = [
        effects([c for k in rng.choices(codes, k=len(codes)) for c in by_code[k]])
        for _ in range(RESAMPLES)
    ]
    result = {}
    for name, value in effects(cards).items():
        values = sorted(d[name] for d in draws)
        result[name] = {
            "value": value,
            "interval_90": [
                values[int(0.05 * RESAMPLES)],
                values[int(0.95 * RESAMPLES)],
            ],
        }
    return result


METHODS = {
    "one_vanilla": (False, None),
    "sampled_budget": (True, None),
    "budget_range": (True, CEILING),
}


def grid(prices, designs, setting):
    """Reuse the pilot's common costs and compare all three budget rules."""
    cells = []
    for colour in "WUBRG":
        for generic in range(5):
            cost = (f"{{{generic}}}" if generic else "") + f"{{{colour}}}"
            query = {
                "cost": cost,
                "rarity": "common",
                "family": "expansion",
                "year": YEAR,
            }
            contexts = {
                curve: prepare(
                    prices, designs, **query, budget=setting if curve else None
                )
                for curve in (False, True)
            }
            if not contexts[False]["body"]:
                continue
            cells.append(
                {
                    "cost": cost,
                    "budget_mean": contexts[True]["budget"]["mean"],
                    **{
                        name: outlook(contexts[curve], range(SEEDS), ceiling=ceiling)
                        for name, (curve, ceiling) in METHODS.items()
                    },
                }
            )
    return cells


def later(prices, designs, setting):
    """Judge commons printed from 2020 using only evidence from earlier years."""
    result = {name: Counter() for name in METHODS}
    skipped = Counter()
    for key, c in sorted(designs["cards"].items()):
        if c["kind"] not in (*FEATURES, "vanilla") or c["year"] < TEST_YEAR:
            continue
        if (c["rarity"], c["family"]) != ("common", "expansion"):
            continue
        query = {
            "cost": c["cost"],
            "rarity": "common",
            "family": "expansion",
            "frame": c["frame"],
            "year": c["year"],
        }
        old = prepare(prices, designs, **query)
        new = prepare(prices, designs, **query, budget=setting)
        if not old["body"]:
            skipped["no_vanilla"] += 1
            continue
        if c["kind"] != "vanilla" and not old["stats"].get(c["kind"]):
            skipped["unpriced"] += 1
            continue
        for name, (curve, ceiling) in METHODS.items():
            context = new if curve else old
            fails = sum(
                judge(context, s, c["kind"], c["pt"], ceiling=ceiling) == "overspend"
                for s in range(SEEDS)
            )
            random = outlook(context, range(SEEDS), ceiling=ceiling)["outcomes"]
            result[name].update(
                cards=1,
                printed=fails / SEEDS,
                random=random.get("overspend", 0),
            )
    return {
        "skipped": dict(skipped),
        **{
            name: {
                "cards": r["cards"],
                "printed": r["printed"] / r["cards"],
                "random": r["random"] / r["cards"],
            }
            for name, r in result.items()
        },
    }


EXAMPLES = ("{2}", "{1}{G}", "{G}{G}", "{1}{B}", "{1}{W}", "{B}", "{3}{G}")


def study(prices, designs):
    cards = vanillas(designs)
    tuning = tune(cards)
    setting = tuning["chosen"]
    curve_only = {
        shape: backtest(
            cards,
            {
                "shape": shape,
                "spread": 0 if shape == "poisson" else setting["spread"],
                "matches": 1e9,
            },
            TUNE_YEAR,
            TEST_YEAR,
        )
        for shape in ("poisson", "normal", "t5")
    }
    return {
        "version": 1,
        "source": designs["source"],
        "year": YEAR,
        "ceiling": CEILING,
        "seeds": SEEDS,
        "cards": len(cards),
        "tuning": tuning,
        "curve_only": curve_only,
        "test": backtest(cards, setting, TEST_YEAR, YEAR),
        "factors": factors(cards, setting),
        "examples": {
            cost: forecast(cards, slot(cost), YEAR, setting) for cost in EXAMPLES
        },
        "cells": grid(prices, designs, setting),
        "later": later(prices, designs, setting),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rebuild", action="store_true", help="Refit and retest")
    parser.add_argument("--graphs", type=Path)
    parser.add_argument("--cost", help="Show one budget, for example '{1}{G}'")
    parser.add_argument("--rarity", choices=RARITIES, default="common")
    parser.add_argument("--family", default="expansion")
    parser.add_argument("--year", type=int, default=YEAR)
    args = parser.parse_args()
    prices, designs = (json.loads(p.read_bytes()) for p in (PRICES, DESIGNS))
    if args.rebuild:
        SUMMARY.write_text(json.dumps(study(prices, designs), sort_keys=True) + "\n")
    data = json.loads(SUMMARY.read_bytes())
    if args.graphs:
        from scripts.budget_figures import figures

        figures(data, args.graphs)
    if args.cost:
        if args.year < TEST_YEAR:
            parser.error("The settings were chosen on earlier years. Use 2020 or later")
        chosen = data["tuning"]["chosen"]
        wanted = slot(args.cost, args.rarity, args.family)
        print(
            json.dumps(forecast(vanillas(designs), wanted, args.year, chosen), indent=2)
        )
    elif not (args.rebuild or args.graphs):
        parser.error("Choose --cost, --rebuild or --graphs")


if __name__ == "__main__":
    main()
