"""Compare whole generated sets with printed creatures, with and without budgets."""

import argparse
import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from generation.budget_builder import YEAR, BudgetBuilder
from generation.set_generator import sample_set_with_stats
from generation.validators import validate_generated_set
from models.budget_curve import RARITIES
from models.creature_size import SECOND, read_text
from models.rarity_model import RarityModel
from models.vanilla_budget import mana
from scripts.audit_size import load
from scripts.run_poc import load_poc_models

SUMMARY = ROOT / "data/generator_budget_v1.json"
SEEDS = range(1, 41)
SIZE = 249
MANA = range(1, 8)
MIN_PRINTED = 5
# A builder set to a year only knows cards printed before that year.
BUILDERS = {"current": None, "budget_2020": 2020, "budget_2024": 2024, "budget": YEAR}
METHODS = tuple(BUILDERS)
# Printed creatures from this year on, and the builder that has not seen them.
REFERENCES = {"2020": "budget_2020", "2024": "budget_2024"}
MAIN = "2024"


def lengths(words):
    return "none" if not words else "short" if words <= 12 else "long"


def cell(mv, flying, words):
    return f"{min(mv, 7)}|{'flying' if flying else 'ground'}|{lengths(words)}"


def printed(creatures, start):
    return [
        {
            "mv": r["mv"],
            "flying": "flying" in r["abilities"],
            "words": r["words"],
            "pt": r["pt"],
            "rarity": "uncommon" if r["uncommon"] else "common",
            "group": r["set"],
        }
        for r in creatures
        if r["year"] >= start
    ]


def generate(seeds, size=SIZE, builders=None):
    bundle = load_poc_models()
    counts = RarityModel().calculate_rarity_counts(size)
    builders = builders or {
        k: BudgetBuilder(y, setting=SECOND) if y else None for k, y in BUILDERS.items()
    }
    rows, status, same = {k: [] for k in builders}, Counter(), True
    for seed in seeds:
        frames = {}
        for name, builder in builders.items():
            frame = sample_set_with_stats(
                rarity_counts=counts,
                primary_model=bundle["primary_model"],
                combo_models=bundle["combo_model"],
                cmc_model=bundle["cmc_model"],
                stats_model=bundle["stat_model"],
                power_share_config=bundle["power_share_model"],
                keyword_model=bundle["keyword_model"],
                cost_model=bundle["cost_model"],
                color_model=bundle["color_model"],
                mana_cost_model=bundle["mana_cost_model"],
                rng=np.random.default_rng(seed),
                budget_builder=builder,
            )
            check = validate_generated_set(
                frame, expected_rarity_counts=counts, require_synthesis=True
            )
            status[f"{name}_{'valid' if check.is_valid else 'invalid'}"] += 1
            if name == "budget":
                for k, n in frame.attrs["creature_budget"].items():
                    status[f"budget_{k}"] += n
            frames[name] = frame
            for _, r in frame.iterrows():
                price = mana(r["mana_cost"] or "")
                if pd.isna(r["power"]) or r["rarity_name"] not in RARITIES or not price:
                    continue
                if not price[0]:
                    continue
                abilities, words = read_text(r["oracle_text"] or "", mixed=False)
                rows[name].append(
                    {
                        "mv": price[0],
                        "flying": "flying" in abilities,
                        "words": words,
                        "pt": int(r["power"]) + int(r["toughness"]),
                        "rarity": r["rarity_name"],
                        "group": seed,
                    }
                )
        fixed = ["card_name", "mana_cost", "type_line", "oracle_text", "keywords"]
        same &= all(frames["current"][fixed].equals(frames[k][fixed]) for k in builders)
    return rows, dict(status), bool(same)


def distance(a, b):
    """Average difference between two sets of sizes after sorting both."""
    grid = (np.arange(200) + 0.5) / 200
    # Sizes are whole numbers, so never interpolate between two cards.
    a, b = (np.quantile(x, grid, method="inverted_cdf") for x in (a, b))
    return float(np.mean(np.abs(a - b)))


def by_mana(rows):
    out = defaultdict(list)
    for r in rows:
        out[min(r["mv"], 7)].append(r["pt"])
    return out


def cells(rows):
    out = defaultdict(list)
    for r in rows:
        out[cell(r["mv"], r["flying"], r["words"])].append(r["pt"])
    return out


def matched_gap(rows, reference):
    """Compare like with like: same mana, flying or not, and amount of other text."""
    target = cells(reference)
    usable = {k: v for k, v in cells(rows).items() if len(target[k]) >= MIN_PRINTED}
    n = sum(map(len, usable.values()))

    def average(miss):
        return sum(len(v) * miss(v, target[k]) for k, v in usable.items()) / n

    return {
        "cards": n,
        "share": n / len(rows),
        "gap": average(lambda a, b: abs(mean(a) - mean(b))),
        "bias": average(lambda a, b: mean(a) - mean(b)),
        "distance": average(distance),
    }


def floor(rows, reference, draws=100):
    """The gap a perfect generator would show, from the few printed cards alone."""
    target, mine, rng = cells(reference), cells(rows), random.Random(1)
    usable = [k for k in mine if len(target[k]) >= MIN_PRINTED]
    n = sum(len(mine[k]) for k in usable)
    out = defaultdict(list)
    for _ in range(draws):
        gap = far = 0
        for k in usable:
            sample = rng.choices(target[k], k=len(target[k]))
            gap += len(mine[k]) * abs(mean(sample) - mean(target[k]))
            far += len(mine[k]) * distance(sample, target[k])
        out["gap"].append(gap / n)
        out["distance"].append(far / n)
    return {k: mean(v) for k, v in out.items()}


def ranged(rows, statistic):
    groups = defaultdict(list)
    for r in rows:
        groups[r["group"]].append(r)
    keys, rng = sorted(groups), random.Random(1)
    draws = [
        statistic([r for k in rng.choices(keys, k=len(keys)) for r in groups[k]])
        for _ in range(300)
    ]
    return [float(np.quantile(draws, q)) for q in (0.05, 0.95)]


def advantage(rows, reference, name, measure):
    """How much closer than the current method. Resamples sets, printed and made."""

    def grouped(some):
        out = defaultdict(list)
        for r in some:
            out[r["group"]].append(r)
        return out

    def closer(current, other, target):
        a, b = (matched_gap(x, target)[measure] for x in (current, other))
        return a - b

    current, other, target = map(grouped, (rows["current"], rows[name], reference))
    seeds, sets, rng = sorted(current), sorted(target), random.Random(1)
    draws = []
    for _ in range(300):
        some = rng.choices(seeds, k=len(seeds))
        cards = [r for k in rng.choices(sets, k=len(sets)) for r in target[k]]
        draws.append(
            closer(
                [r for k in some for r in current[k]],
                [r for k in some for r in other[k]],
                cards,
            )
        )
    return {
        "value": closer(rows["current"], rows[name], reference),
        "range_90": [float(np.quantile(draws, q)) for q in (0.05, 0.95)],
    }


def difference(rows, test, base):
    """Average P+T difference at the same mana value, from two to five mana."""
    yes, no = defaultdict(list), defaultdict(list)
    for r in rows:
        if 2 <= r["mv"] <= 5:
            if test(r):
                yes[r["mv"]].append(r["pt"])
            elif base(r):
                no[r["mv"]].append(r["pt"])
    usable = [mv for mv in yes if mv in no]
    gaps = [mean(yes[mv]) - mean(no[mv]) for mv in usable]
    return float(np.average(gaps, weights=[len(yes[mv]) for mv in usable]))


EFFECTS = {
    "flying": (lambda r: r["flying"], lambda r: not r["flying"]),
    "long_text": (lambda r: r["words"] > 12, lambda r: 0 < r["words"] <= 12),
}


def mix(rows):
    return {
        "cards": len(rows),
        "words": mean(r["words"] for r in rows),
        "flying": mean(r["flying"] for r in rows),
        "no_text": mean(not r["words"] for r in rows),
    }


def study(creatures):
    rows, status, same = generate(SEEDS)
    printed_rows = {k: printed(creatures, int(k)) for k in REFERENCES}
    main_reference = printed_rows[MAIN]
    target = by_mana(main_reference)
    everything = {"printed": main_reference, **rows}
    return {
        "version": 1,
        "seeds": len(SEEDS),
        "size": SIZE,
        "main": MAIN,
        "status": status,
        "same_cards": same,
        "mix": {name: mix(some) for name, some in everything.items()},
        "mana": {
            name: {
                mv: {
                    "cards": len(v),
                    "mean": mean(v),
                    "low": float(np.quantile(v, 0.1)),
                    "high": float(np.quantile(v, 0.9)),
                    "distance": distance(v, target[mv]),
                }
                for mv, v in sorted(by_mana(some).items())
            }
            for name, some in everything.items()
        },
        "matched": {
            start: {
                "floor": floor(rows["current"], reference),
                **{
                    name: {
                        **matched_gap(some, reference),
                        "range_90": ranged(
                            some, lambda x, t=reference: matched_gap(x, t)["gap"]
                        ),
                    }
                    for name, some in rows.items()
                },
            }
            for start, reference in printed_rows.items()
        },
        "advantage": {
            start: {
                measure: advantage(rows, printed_rows[start], builder, measure)
                for measure in ("gap", "distance")
            }
            for start, builder in REFERENCES.items()
        },
        "effects": {
            effect: {
                name: {
                    "value": difference(some, *tests),
                    "range_90": ranged(some, lambda x, t=tests: difference(x, *t)),
                }
                for name, some in everything.items()
            }
            for effect, tests in EFFECTS.items()
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--rebuild", action="store_true", help="Generate every set again"
    )
    parser.add_argument("--graphs", type=Path)
    args = parser.parse_args()
    if not (args.rebuild or args.graphs):
        parser.error("Choose --rebuild or --graphs")
    if args.rebuild:
        SUMMARY.write_text(json.dumps(study(load()[1]), sort_keys=True) + "\n")
    if args.graphs:
        from scripts.generator_budget_figures import figures

        figures(json.loads(SUMMARY.read_bytes()), args.graphs)


if __name__ == "__main__":
    main()
