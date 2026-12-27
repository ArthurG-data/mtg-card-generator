"""Test budgets used as targets, or build cards for one mana cost."""

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from models.budget_curve import forecast, vanillas
from models.budget_target import (
    BUDGET,
    MODEL,
    SHAPE,
    build,
    outlook,
    plan,
    shape_weights,
    shapes,
    share_power,
    subtract,
)
from models.creature_size import Sizes
from models.joint_affordability import FEATURES, invalid_body
from models.price_backtest import TEST_YEAR, TUNE_YEAR, crps, score
from models.temporal_prices import Evidence, lookup
from models.vanilla_budget import RARITIES

PRICES = ROOT / "data/temporal_prices_v1.json"
DESIGNS = ROOT / "data/vanilla_budget_v1.json"
PILOT = ROOT / "data/joint_affordability_v1.json"
SUMMARY = ROOT / "data/budget_target_v1.json"
YEAR = 2026
SHAPES = [
    {"matches": matches, "colour": colour, "size": size}
    for matches in (0.5, 1, 2)
    for colour in (0, 3)
    for size in (1, 2, 4)
]
SAMPLES = range(1, 7)


def normal(odds):
    kept = {k: p for k, p in odds.items() if k >= 1}
    total = sum(kept.values())
    return {k: p / total for k, p in kept.items()}


def size_cases(prices, designs, start, stop):
    """Forecast P+T for each printed card with one ability, from earlier years only."""
    plain, known = vanillas(designs), shapes(designs, YEAR)
    pools = defaultdict(list)
    for r in prices["evidence"]:
        if r["axis"] == "stats":
            pools[r["family"], r["rarity"], r["frame"], r["feature"]].append(
                Evidence(**r)
            )
    fields = ("mv", "pips", "rarity", "family", "frame")
    for c in known:
        if c["kind"] == "vanilla" or not start <= c["year"] < stop:
            continue
        price = lookup(
            pools[c["family"], c["rarity"], c["frame"], c["kind"]],
            year=c["year"],
            axis="stats",
            feature=c["kind"],
            family=c["family"],
            rarity=c["rarity"],
            frame=c["frame"],
            half_life=prices["fitted"]["stats"]["half_life"],
        )
        if price is None:
            continue
        budget = forecast(plain, c, c["year"], BUDGET)["probabilities"]
        peers = Counter(
            sum(o["pt"])
            for o in known
            if o["year"] < c["year"] and all(o[f] == c[f] for f in fields)
        )
        yield (
            c,
            {
                "same_cost": {k: n / peers.total() for k, n in peers.items()},
                "budget_only": budget,
                "budget_minus_price": normal(
                    subtract(budget, c["kind"], price[0]["probabilities"])
                ),
            },
        )


def sizes(prices, designs, start, stop):
    scores, errors, cases = defaultdict(list), defaultdict(list), 0
    alone = []
    for c, forecasts in size_cases(prices, designs, start, stop):
        actual = sum(c["pt"])
        cases += 1
        if not forecasts["same_cost"]:
            alone.append(score(forecasts["budget_minus_price"], [actual]))
            continue
        for name, odds in forecasts.items():
            scores[name].append(score(odds, [actual]))
            errors[name].append(actual - sum(k * p for k, p in odds.items()))
    return {
        "priced": cases,
        "compared": len(scores["same_cost"]),
        "without_peers": {
            "n": len(alone),
            "crps": mean(s["crps"] for s in alone) if alone else None,
        },
        **{
            name: {
                "crps": mean(s["crps"] for s in results),
                "coverage": mean(s["coverage"] for s in results),
                "mean_error": mean(errors[name]),
            }
            for name, results in scores.items()
        },
    }


def power_error(designs, setting, start, stop):
    """Given the true total, how well does the shape rule predict power?"""
    known = shapes(designs, YEAR)
    losses, uniform = [], []
    for c in known:
        total = sum(c["pt"])
        if not start <= c["year"] < stop or total < 2:
            continue
        earlier = [o for o in known if o["year"] < c["year"]]
        weights = shape_weights(earlier, c["kind"], c["pips"], total, setting)
        odds = Counter()
        for o, w in zip(earlier, weights, strict=True):
            body = share_power(o["pt"], total)
            if not invalid_body(c["kind"], body):
                odds[body[0]] += w
        mass = sum(odds.values())
        losses.append(crps({k: w / mass for k, w in odds.items()}, c["pt"][0]))
        uniform.append(crps(dict.fromkeys(range(total), 1 / total), c["pt"][0]))
    return {"n": len(losses), "crps": mean(losses), "uniform_crps": mean(uniform)}


def tune_shape(designs):
    tried = [
        {"setting": s, **power_error(designs, s, TUNE_YEAR, TEST_YEAR)} for s in SHAPES
    ]
    best = min(tried, key=lambda r: round(r["crps"], 4))
    return {"chosen": best["setting"], "candidates": tried}


def balance(prices, designs):
    """Power as a share of P+T for printed commons and for cards built at their costs."""
    printed, built = defaultdict(list), defaultdict(list)
    for c in shapes(designs, YEAR):
        if (c["rarity"], c["family"], c["frame"]) != (
            "common",
            "expansion",
            "Creature",
        ):
            continue
        slot = plan(
            prices,
            designs,
            cost=c["cost"],
            rarity="common",
            family="expansion",
            year=YEAR,
        )
        # Printed cards can sit outside the modern colour pie, so set the mix directly.
        kind = c["kind"]
        if kind not in slot["features"] or kind not in ("vanilla", *slot["stats"]):
            continue
        o = outlook({**slot, "features": {kind: 1}})
        if kind not in o["mean_power"]:
            continue
        printed[kind].append(c["pt"][0] / sum(c["pt"]))
        built[kind].append(o["mean_power"][kind] / o["mean_total"])
    return {
        kind: {
            "cards": len(printed[kind]),
            "printed": mean(printed[kind]),
            "built": mean(built[kind]),
        }
        for kind in sorted(printed)
    }


def study(prices, designs):
    pilot = {
        (c["cost"], c["rarity"]): c["outlook"]
        for c in json.loads(PILOT.read_bytes())["cells"]
    }
    cells = []
    for (cost, rarity), old in pilot.items():
        o = outlook(
            plan(
                prices,
                designs,
                cost=cost,
                rarity=rarity,
                family="expansion",
                year=YEAR,
            )
        )
        cells.append(
            {
                "cost": cost,
                "rarity": rarity,
                "target": o,
                "limit": old
                and {
                    "independent": old["none"]["independent"],
                    "joint": old["none"]["joint"],
                    "mean_charge": old["none"]["mean_charge"],
                },
            }
        )
    example = plan(
        prices, designs, cost="{1}{G}", rarity="common", family="expansion", year=YEAR
    )
    return {
        "version": 1,
        "model": MODEL,
        "source": designs["source"],
        "year": YEAR,
        "budget": BUDGET,
        "shape": tune_shape(designs),
        "shape_later": power_error(designs, SHAPE, TEST_YEAR, YEAR),
        "sizes": {
            "2010s": sizes(prices, designs, TUNE_YEAR, TEST_YEAR),
            "2020_onward": sizes(prices, designs, TEST_YEAR, YEAR),
        },
        "balance": balance(prices, designs),
        "cells": cells,
        "samples": [
            {
                "seed": seed,
                "status": r["status"],
                "feature": r["feature"],
                "budget": r["budget"]["draw"],
                "price": r["price"] and r["price"]["draw"]["value"],
                "card": r["card"],
            }
            for seed in SAMPLES
            for r in [build(example, seed)]
        ],
    }


def parse_mix(values):
    pairs = [v.split("=") for v in values]
    return {name: float(weight) for name, weight in pairs}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rebuild", action="store_true", help="Rerun the study")
    parser.add_argument("--graphs", type=Path)
    parser.add_argument("--cost", help="Build cards, for example '{1}{G}'")
    parser.add_argument("--rarity", choices=RARITIES, default="common")
    parser.add_argument("--family", default="expansion")
    parser.add_argument("--year", type=int, default=YEAR)
    parser.add_argument("--premium", type=float, help="P+T added to a common budget")
    parser.add_argument(
        "--mix",
        nargs="+",
        metavar="ABILITY=WEIGHT",
        help=f"Your ability mix. Choose from vanilla, {', '.join(FEATURES)}. "
        "With --yearly, join two abilities with a plus sign",
    )
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--count", type=int, default=1, help="Consecutive seeds")
    parser.add_argument(
        "--yearly",
        action="store_true",
        help="Take the budget and prices from the year-aware model",
    )
    parser.add_argument("--full", action="store_true", help="Print complete records")
    args = parser.parse_args()
    prices, designs = (json.loads(p.read_bytes()) for p in (PRICES, DESIGNS))
    if args.rebuild:
        SUMMARY.write_text(json.dumps(study(prices, designs), sort_keys=True) + "\n")
    if args.graphs:
        from scripts.target_figures import figures

        figures(json.loads(SUMMARY.read_bytes()), args.graphs)
    if args.cost:
        sizes = None
        if args.yearly:
            from scripts.audit_size import load

            sizes = Sizes(load()[1])
        context = plan(
            prices,
            designs,
            cost=args.cost,
            rarity=args.rarity,
            family=args.family,
            year=args.year,
            premium=args.premium,
            mix=parse_mix(args.mix) if args.mix else None,
            sizes=sizes,
        )
        for seed in range(args.seed, args.seed + args.count):
            r = build(context, seed)
            if args.full:
                print(json.dumps(r, indent=2))
                continue
            card = r["card"]
            body = f"{card['body'][0]}/{card['body'][1]}" if card else r["status"]
            budget = r["budget"]["draw"] if r["budget"] else "none"
            price = r["price"]["draw"]["value"] if r["price"] else 0
            print(f"{seed}: {body} {r['feature']} (budget {budget}, price {price})")
    elif not (args.rebuild or args.graphs):
        parser.error("Choose --cost, --rebuild or --graphs")


if __name__ == "__main__":
    main()
