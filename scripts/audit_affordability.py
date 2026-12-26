"""Compare independent draws with joint selection, or inspect one card's ledger."""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from models.joint_affordability import MODEL, design, outlook, prepare
from models.vanilla_budget import RARITIES

PRICES = ROOT / "data/temporal_prices_v1.json"
DESIGNS = ROOT / "data/vanilla_budget_v1.json"
SUMMARY = ROOT / "data/joint_affordability_v1.json"
YEAR = 2026
CARDS = 1000
LIMITS = {"none": None, "one": 1, "zero": 0}


def cell(prices, designs, cost, rarity, *, cards=CARDS):
    context = prepare(
        prices, designs, cost=cost, rarity=rarity, family="expansion", year=YEAR
    )
    found = context["body"]
    result = {
        "cost": cost,
        "colour": context["inputs"]["pips"],
        "mana_value": context["inputs"]["mana_value"],
        "rarity": rarity,
        "references": found[0]["observations"] if found else 0,
        "bodies": len(context["bodies"]),
        "off_colour": context["off_colour"],
        "priced": [f for f, q in context["stats"].items() if q],
        "unpriced": [f for f, q in context["stats"].items() if not q],
        "outlook": None,
    }
    if found:
        result["outlook"] = {
            name: outlook(context, range(cards), max_remainder=limit)
            for name, limit in LIMITS.items()
        }
    return result


def study(prices, designs, *, cards=CARDS):
    return {
        "version": 1,
        "model": MODEL,
        "source": prices["source"],
        "year": YEAR,
        "family": "expansion",
        "cards_per_cell": cards,
        "unspent_limits": LIMITS,
        "cells": [
            cell(
                prices,
                designs,
                (f"{{{generic}}}" if generic else "") + f"{{{colour}}}",
                rarity,
                cards=cards,
            )
            for rarity in RARITIES
            for colour in "WUBRG"
            for generic in range(5)
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rebuild", action="store_true", help="Rerun the full grid")
    parser.add_argument("--graphs", type=Path)
    parser.add_argument("--cost", help="Inspect one card, for example '{1}{G}'")
    parser.add_argument("--rarity", choices=RARITIES, default="common")
    parser.add_argument("--family", default="expansion")
    parser.add_argument("--frame", default="Creature")
    parser.add_argument("--year", type=int, default=YEAR)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--premium",
        type=float,
        help="P+T added to a common reference in place of the slot's own rarity",
    )
    parser.add_argument(
        "--max-remainder", type=int, help="Reject cards leaving more P+T unspent"
    )
    args = parser.parse_args()
    prices, designs = (json.loads(p.read_bytes()) for p in (PRICES, DESIGNS))
    if args.rebuild:
        SUMMARY.write_text(json.dumps(study(prices, designs), sort_keys=True) + "\n")
    if args.graphs:
        from scripts.affordability_figures import figures

        figures(json.loads(SUMMARY.read_bytes()), prices, designs, args.graphs)
    if args.cost:
        context = prepare(
            prices,
            designs,
            cost=args.cost,
            rarity=args.rarity,
            family=args.family,
            frame=args.frame,
            year=args.year,
            premium=args.premium,
        )
        record = design(context, args.seed, max_remainder=args.max_remainder)
        print(json.dumps(record, indent=2))
    elif not (args.rebuild or args.graphs):
        parser.error("Choose --cost, --rebuild or --graphs")


if __name__ == "__main__":
    main()
