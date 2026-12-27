"""Why do printed creatures differ from their forecast size, and what helps?"""

import argparse
import itertools
import json
import random
import sys
from collections import defaultdict
from pathlib import Path
from statistics import mean

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from models.creature_size import CURRENT, FIRST, Sizes, tune
from scripts.audit_size import (
    DESIGNS,
    PERIODS,
    PRICES,
    RESERVED,
    YEAR,
    compare,
    load,
    scorer,
)

SUMMARY = ROOT / "data/size_gap_v1.json"
REUSED = ROOT / "data/size_gap_reused_v1.json"
VERSIONS = {"first": FIRST, "current": CURRENT}
MANA = {"1": (1, 1), "2": (2, 2), "3": (3, 3), "4": (4, 4), "5+": (5, 99)}
NEAR = 5


def misses(sizes, start, stop):
    """Printed minus forecast P+T for every creature, from strictly earlier years."""
    fitted = sizes.setting["half_life"], sizes.setting["shrink"]
    out = {}
    for year in range(start, stop):
        due = np.flatnonzero(sizes.year == year)
        if len(due):
            gap = sizes.y[due] - sizes.x[due] @ sizes.fit(year, *fitted)
            out |= dict(zip(due.tolist(), gap.tolist(), strict=True))
    return out


def ranged(creatures, gaps, ids, statistic, by="set"):
    """A statistic with a 90% range from resampling whole sets or years."""
    groups = defaultdict(list)
    for i in ids:
        groups[creatures[i][by]].append(i)
    keys, rng = sorted(groups), random.Random(1)
    draws = [
        statistic([i for k in rng.choices(keys, k=len(keys)) for i in groups[k]])
        for _ in range(1000)
    ]
    return {
        "cards": len(ids),
        "value": statistic(ids),
        "range_90": [float(np.quantile(draws, q)) for q in (0.05, 0.95)],
    }


def squared(gaps, weight):
    return lambda ids: float(np.mean([weight[i] * gaps[i] ** 2 for i in ids]))


def average(gaps):
    return lambda ids: float(np.mean([gaps[i] for i in ids]))


def typical(gaps, ids):
    return float(np.sqrt(np.mean([gaps[i] ** 2 for i in ids])))


def absolute(gaps, ids):
    return mean(abs(gaps[i]) for i in ids)


def period(creatures, gaps, weight):
    first, current = gaps["first"], gaps["current"]
    ids = sorted(first)

    def saved(some):
        return 1 - squared(current, weight)(some) / squared(first, weight)(some)

    def inside(lo, hi):
        return [i for i in ids if lo <= creatures[i]["mv"] <= hi]

    return {
        "error_removed": ranged(creatures, gaps, ids, saved),
        "average": {
            k: ranged(creatures, gaps, ids, average(g), "year") for k, g in gaps.items()
        },
        "by_mana": {
            mana: {
                k: ranged(creatures, gaps, inside(*span), average(g))
                for k, g in gaps.items()
            }
            for mana, span in MANA.items()
        },
        # Absolute, because one 12/8 for six mana would dominate a squared miss.
        "absolute_miss": {
            k: {
                "with_text": absolute(g, [i for i in ids if creatures[i]["words"]]),
                "without_text": absolute(
                    g, [i for i in ids if not creatures[i]["words"]]
                ),
            }
            for k, g in gaps.items()
        },
    }


def twins(creatures, gaps):
    """Printed cards with the same cost, rarity and abilities, and no other text.

    No rule based on these facts can tell them apart, so their spread is a floor.
    """
    groups = defaultdict(list)
    for i in gaps["current"]:
        r = creatures[i]
        if not r["words"]:
            key = r["mv"], r["pips"], r["uncommon"], tuple(r["abilities"])
            groups[key].append(i)
    pairs = [
        (a, b)
        for ids in groups.values()
        for a, b in itertools.combinations(ids, 2)
        if abs(creatures[a]["year"] - creatures[b]["year"]) <= NEAR
    ]
    ids = sorted({i for p in pairs for i in p})
    apart = [(creatures[a]["pt"] - creatures[b]["pt"]) ** 2 / 2 for a, b in pairs]
    return {
        "cards": len(ids),
        "pairs": len(pairs),
        "floor": float(np.sqrt(np.mean(apart))),
        **{k: typical(g, ids) for k, g in gaps.items()},
    }


def by_year(creatures, gaps):
    out = {}
    for year in range(2010, YEAR):
        ids = [i for i in gaps["current"] if creatures[i]["year"] == year]
        out[year] = {
            "cards": len(ids),
            **{k: average(g)(ids) for k, g in gaps.items()},
        }
    return out


def study(prices, designs, data, creatures):
    sizes = {k: Sizes(creatures, v) for k, v in VERSIONS.items()}
    weight = sizes["first"].weight
    every = {k: misses(s, 2010, YEAR) for k, s in sizes.items()}
    tuned = tune(sizes["current"], scorer(sizes["current"], designs))
    return {
        "version": 1,
        "source": data["source"],
        "settings": VERSIONS,
        "tuning": tuned,
        "periods": {
            name: period(
                creatures,
                {
                    k: {i: v for i, v in g.items() if a <= creatures[i]["year"] < z}
                    for k, g in every.items()
                },
                weight,
            )
            for name, (a, z) in PERIODS.items()
        },
        "years": by_year(creatures, every),
        "twins": twins(creatures, every),
        "simple_cards": {
            k: {
                name: compare(sizes[k], prices, designs, v, *p)
                for name, p in PERIODS.items()
            }
            for k, v in VERSIONS.items()
        },
    }


def reused(path, creatures):
    """Score the three sets opened in the earlier test. They are no longer untouched."""
    from scripts.audit_size import reserved_rows

    base, new = reserved_rows(path)
    everything = creatures + new
    start, stop = min(r["year"] for r in new), max(r["year"] for r in new) + 1
    gaps = {}
    for k, setting in VERSIONS.items():
        found = misses(Sizes(everything, setting), start, stop)
        gaps[k] = {i: v for i, v in found.items() if i >= len(creatures)}
    ids = sorted(gaps["current"])
    weight = Sizes(everything).weight
    first, current = (squared(gaps[k], weight) for k in ("first", "current"))
    return {
        "version": 1,
        "source": base["source"],
        "sets": list(RESERVED),
        "settings": VERSIONS,
        "cards": len(ids),
        "error_removed": 1 - current(ids) / first(ids),
        "error_removed_by_set": {
            s: 1 - current(some) / first(some)
            for s in RESERVED
            for some in [[i for i in ids if everything[i]["set"] == s]]
        },
        "average": {k: average(g)(ids) for k, g in gaps.items()},
        "by_mana": {
            mana: {
                "cards": len(some),
                **{k: average(g)(some) for k, g in gaps.items()},
            }
            for mana, (lo, hi) in MANA.items()
            for some in [[i for i in ids if lo <= everything[i]["mv"] <= hi]]
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rebuild", action="store_true", help="Rerun the study")
    parser.add_argument("--reused", type=Path, help="Score the three opened sets")
    parser.add_argument("--graphs", type=Path)
    args = parser.parse_args()
    if not (args.rebuild or args.reused or args.graphs):
        parser.error("Choose --rebuild, --reused or --graphs")
    data, creatures = load()
    if args.rebuild:
        prices, designs = (json.loads(p.read_bytes()) for p in (PRICES, DESIGNS))
        result = study(prices, designs, data, creatures)
        SUMMARY.write_text(json.dumps(result, sort_keys=True) + "\n")
    if args.reused:
        result = reused(args.reused, creatures)
        REUSED.write_text(json.dumps(result, sort_keys=True) + "\n")
    if args.graphs:
        from scripts.gap_figures import figures

        figures(
            json.loads(SUMMARY.read_bytes()),
            json.loads(REUSED.read_bytes()),
            args.graphs,
        )


if __name__ == "__main__":
    main()
