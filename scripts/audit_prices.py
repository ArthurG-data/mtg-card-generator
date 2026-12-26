"""Rebuild or inspect the time-aware component price experiment."""

import argparse
import json
import sys
from collections import Counter
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from models.price_backtest import AXES, TEST_YEAR, TUNE_YEAR, evaluate, tune
from models.temporal_prices import forecast, observations
from models.vanilla_budget import classify
from scripts.audit_vanilla import development_sample

SUMMARY = ROOT / "data/temporal_prices_v1.json"


def historical(path):
    base, sample = development_sample(path)
    cards = [card for p, c in sample if (card := classify(p, c, packages=True))]
    if len({c.name for c in cards}) != len(cards):
        raise ValueError("Repeated original design")
    rows = list(observations(cards))
    fitted = tune(rows)
    eligible = Counter()
    for c in cards:
        if c.year < TEST_YEAR or c.kind == "sorcery":
            continue
        if c.kind == "vanilla":
            eligible["body"] += 1
        elif c.kind == "instant":
            eligible["timing"] += 1
        else:
            for axis in ("stats", "mana"):
                eligible[axis] += len(c.kind.split("+"))
    return {
        "version": 1,
        "source": base["source"],
        "development": base["split"]["development"],
        "tune_start": TUNE_YEAR,
        "test_start": TEST_YEAR,
        "eligible": dict(eligible),
        "fitted": fitted,
        "evaluation": evaluate(rows, fitted),
        "evidence": [asdict(r) for r in rows],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path)
    parser.add_argument("--summary", type=Path, default=SUMMARY)
    parser.add_argument("--graphs", type=Path)
    parser.add_argument("--axis", choices=AXES)
    parser.add_argument("--feature")
    parser.add_argument(
        "--plain", action="store_true", help="Exclude contrasts with existing abilities"
    )
    parser.add_argument("--cost")
    parser.add_argument("--family", default="expansion")
    parser.add_argument("--frame", default="Creature")
    parser.add_argument("--rarity", default="common")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--year", type=int, default=2026)
    args = parser.parse_args()
    if args.catalog:
        data = historical(args.catalog)
        args.summary.write_text(
            json.dumps(data, sort_keys=True, ensure_ascii=False) + "\n"
        )
    else:
        data = json.loads(args.summary.read_bytes())
    if args.graphs:
        from scripts.price_figures import figures

        figures(data, args.graphs)
    if args.axis:
        feature = args.feature or {"body": "vanilla", "timing": "instant"}.get(
            args.axis
        )
        if not feature or (args.axis == "body") != (args.cost is not None):
            parser.error("Give --cost for body or --feature for stats and mana")
        if args.year < data["test_start"]:
            parser.error("Fitted choices require a target year of 2020 or later")
        result = forecast(
            data,
            axis=args.axis,
            feature=feature,
            year=args.year,
            seed=args.seed,
            family=args.family,
            frame=args.frame,
            rarity=args.rarity,
            cost=args.cost,
            packages=not args.plain,
        )
        print(json.dumps(result, indent=2))
    else:
        for axis in AXES:
            r = data["evaluation"][axis]
            print(
                axis, data["fitted"][axis], {k: v for k, v in r.items() if k != "cases"}
            )


if __name__ == "__main__":
    main()
