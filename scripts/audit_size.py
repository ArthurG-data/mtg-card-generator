"""Fit budget and ability prices by year, or show the prices for one mana cost."""

import argparse
import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from models.budget_curve import forecast as curve_forecast
from models.budget_curve import vanillas
from models.budget_target import BUDGET, outlook, plan, shapes, subtract
from models.creature_size import (
    ABILITIES,
    CURRENT,
    FIELDS,
    FIRST,
    FROZEN,
    Sizes,
    describe,
    errors,
    finished_score,
    forecast,
    price,
    quote,
    tune,
)
from models.joint_affordability import FEATURES
from models.price_backtest import TEST_YEAR, TUNE_YEAR
from models.temporal_prices import Evidence, lookup
from models.vanilla_budget import RARITIES, mana

PRICES = ROOT / "data/temporal_prices_v1.json"
DESIGNS = ROOT / "data/vanilla_budget_v1.json"
CREATURES = ROOT / "data/creature_size_v1.json"
TESTED = ROOT / "data/creature_size_reserved_v1.json"
STUDY = ROOT / "data/creature_size_study_v1.json"
YEAR = 2026
EXAMPLE = {"mv": 3, "pips": "G", "rarity": "common"}
SHOWN = range(2000, YEAR)
PERIODS = {"2010s": (TUNE_YEAR, TEST_YEAR), "2020_onward": (TEST_YEAR, YEAR)}


# The earliest three of the ten reserved sets. An earlier study already touched them.
RESERVED = ("EOE", "SPM", "TLA")


def load(path=CREATURES):
    data = json.loads(path.read_bytes())
    return data, [dict(zip(data["fields"], r, strict=True)) for r in data["rows"]]


def extract(path):
    """Read development products only, through the loader every study shares."""
    from scripts.audit_vanilla import development_sample

    base, sample = development_sample(path)
    rows = [r for p, c in sample if (r := describe(p, c))]
    return {
        "version": 1,
        "source": base["source"],
        "fields": FIELDS,
        "rows": [[r[f] for f in FIELDS] for r in rows],
    }


def reserved_rows(path):
    """Read the three opened sets with the same filters as the development sets."""
    import hashlib

    from models.component_audit import development_cards
    from models.limited_atlas import load_atlas, training_pool

    base = json.loads((ROOT / "data/component_audit_v1.json").read_bytes())
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != base["source"]["catalog_sha256"]:
        raise ValueError("Use the catalog pinned by the component audit")
    if not set(RESERVED) <= set(base["split"]["holdout"]):
        raise ValueError("Test on reserved sets only")
    sample = development_cards(
        training_pool(load_atlas()),
        json.loads(raw),
        {"development": list(RESERVED)},
        Counter(),
    )
    new = [r for p, c in sample if (r := describe(p, c))]
    return base, new


def reserved_test(path, creatures, setting=FIRST):
    """Run once, after the model is committed. Report the result without retuning.

    1. Moving ability prices should beat fixed ones on creatures with an ability.
    2. The year-aware model should beat the same model without year weights.
    3. The average miss should stay within 0.3 P+T.
    """
    base, new = reserved_rows(path)
    years = {r["year"] for r in new}
    sizes = Sizes(creatures + new, setting)
    start, stop = min(years), max(years) + 1
    result = gains(sizes, setting, start, stop, RESERVED)
    misses = defaultdict(list)
    for i in range(len(creatures), len(sizes.creatures)):
        r = sizes.creatures[i]
        if r["abilities"]:
            coef = sizes.fit(r["year"], setting["half_life"], setting["shrink"])
            misses[r["set"]].append(float(sizes.y[i] - sizes.x[i] @ coef))
    every = [m for v in misses.values() for m in v]
    return {
        "version": 1,
        "source": base["source"],
        "sets": list(RESERVED),
        "setting": setting,
        "creatures": len(new),
        "without_other_text": sum(not r["words"] for r in new),
        "gains": result,
        "mean_miss": mean(every),
        "standard_error": float(np.std(every, ddof=1) / len(every) ** 0.5),
        "mean_miss_by_set": {k: mean(v) for k, v in sorted(misses.items())},
        "passed": {
            "ability_prices_move": result["ability_prices_fixed"]["gain"] > 0,
            "year_weights_help": result["everything_fixed"]["gain"] > 0,
            "average_miss": abs(mean(every)) <= 0.3,
        },
    }


def normal(odds):
    kept = {k: p for k, p in odds.items() if k >= 1}
    total = sum(kept.values())
    return {k: p / total for k, p in kept.items()}


def year_aware(sizes, plain, c, setting):
    """Forecast one printed card from strictly earlier years."""
    budget = forecast(sizes, plain, c, c["year"], setting)["probabilities"]
    if c["kind"] == "vanilla":
        return budget
    found = quote(sizes, c, c["year"], c["kind"], setting)
    return found and normal(subtract(budget, c["kind"], found[0]["probabilities"]))


def scorer(sizes, designs):
    plain, known = vanillas(designs), shapes(designs, YEAR)

    def simple(setting, start, stop):
        """Vanilla and one-ability cards count equally, whichever are more common."""
        groups = defaultdict(list)
        for c in known:
            if start <= c["year"] < stop:
                odds = year_aware(sizes, plain, c, setting)
                if odds:
                    groups[c["kind"] == "vanilla"].append(
                        finished_score(odds, sum(c["pt"]))["crps"]
                    )
        return mean(mean(g) for g in groups.values())

    return simple


def compare(sizes, prices, designs, setting, start, stop):
    """Score every method on the same printed cards."""
    plain, known = vanillas(designs), shapes(designs, YEAR)
    pools = defaultdict(list)
    for r in prices["evidence"]:
        if r["axis"] == "stats":
            pools[r["family"], r["rarity"], r["frame"], r["feature"]].append(
                Evidence(**r)
            )
    fields = ("mv", "pips", "rarity", "family", "frame")
    scores = {"plain": defaultdict(list), "ability": defaultdict(list)}
    alone = []
    for c in known:
        if not start <= c["year"] < stop:
            continue
        earlier = [o for o in known if o["year"] < c["year"]]
        peers = Counter(
            sum(o["pt"]) for o in earlier if all(o[f] == c[f] for f in fields)
        )
        curve = curve_forecast(plain, c, c["year"], BUDGET)["probabilities"]
        group = "plain"
        if c["kind"] != "vanilla":
            group = "ability"
            found = lookup(
                pools[c["family"], c["rarity"], c["frame"], c["kind"]],
                year=c["year"],
                axis="stats",
                feature=c["kind"],
                family=c["family"],
                rarity=c["rarity"],
                frame=c["frame"],
                half_life=prices["fitted"]["stats"]["half_life"],
            )
            curve = found and normal(
                subtract(curve, c["kind"], found[0]["probabilities"])
            )
        new = year_aware(sizes, plain, c, setting)
        actual = sum(c["pt"])
        if not peers or curve is None:
            alone.append(finished_score(new, actual))
            continue
        copy = {k: n / peers.total() for k, n in peers.items()}
        for name, odds in (("copy", copy), ("fixed", curve), ("yearly", new)):
            scores[group][name].append(finished_score(odds, actual))

    def average(results):
        return {k: mean(r[k] for r in results) for k in results[0]}

    return {
        **{
            group: {
                "n": len(by["copy"]),
                **{name: average(results) for name, results in by.items()},
            }
            for group, by in scores.items()
        },
        "previously_unscored": {"n": len(alone), **average(alone)},
    }


def by_set(sizes, better, worse):
    groups = defaultdict(list)
    for (i, a), (j, b) in zip(better, worse, strict=True):
        assert i == j
        groups[sizes.creatures[i]["set"]].append(a - b)
    return [(sum(v), len(v)) for v in groups.values()]


def pooled(groups):
    return sum(s for s, _ in groups) / sum(n for _, n in groups)


def rivals(sizes, setting, start, stop):
    """Losses for the chosen model and for two versions that ignore part of the year."""
    half, shrink = setting["half_life"], setting["shrink"]
    chosen = errors(sizes, half, shrink, start, stop)
    return chosen, {
        "ability_prices_fixed": errors(sizes, half, FROZEN, start, stop),
        "everything_fixed": errors(sizes, None, shrink, start, stop),
    }


def gains(sizes, setting, start, stop, codes=None):
    """Error saved by the chosen model, with ranges from resampling sets."""

    def keep(losses):
        return [
            (i, e)
            for i, e in losses
            if codes is None or sizes.creatures[i]["set"] in codes
        ]

    chosen, others = rivals(sizes, setting, start, stop)
    chosen = keep(chosen)
    out = {"cards": len(chosen), "error": mean(e for _, e in chosen)}
    for name, losses in others.items():
        losses = keep(losses)
        groups = by_set(sizes, chosen, losses)
        rng = random.Random(1)
        draws = [pooled(rng.choices(groups, k=len(groups))) for _ in range(1000)]
        out["sets"] = len(groups)
        out[name] = {
            "error": mean(e for _, e in losses),
            "gain": -pooled(groups),
            "range_90": [-float(np.quantile(draws, q)) for q in (0.95, 0.05)],
        }
    return out


def reserved_power(sizes, setting):
    """If the gain since 2020 is real, how often would a few new sets show one?"""
    chosen, others = rivals(sizes, setting, *PERIODS["2020_onward"])
    out = {}
    for name, losses in others.items():
        groups, rng = by_set(sizes, chosen, losses), random.Random(2)
        out[name] = {
            n: mean(pooled(rng.choices(groups, k=n)) < 0 for _ in range(4000))
            for n in (3, 10)
        }
    return out


def price_paths(sizes, setting):
    """Price at a green three-drop by year, with ranges from resampling sets."""
    half, shrink = setting["half_life"], setting["shrink"]

    def path(model):
        fits = {y: model.fit(YEAR, half, shrink, y) for y in SHOWN}
        return np.array(
            [[price(fits[y], EXAMPLE, y, f) for y in SHOWN] for f in FEATURES]
        )

    sets = defaultdict(list)
    for r in sizes.creatures:
        sets[r["set"]].append(r)
    codes, rng = sorted(sets), random.Random(1)
    draws = np.array(
        [
            path(
                Sizes(
                    [r for s in rng.choices(codes, k=len(codes)) for r in sets[s]],
                    FIRST,
                )
            )
            for _ in range(200)
        ]
    )
    low, high = np.quantile(draws, [0.05, 0.95], axis=0)
    change = draws[:, :, -1] - draws[:, :, SHOWN.index(2005)]
    centre = path(sizes)
    return {
        f: {
            "cards": sum(f in r["abilities"] for r in sizes.creatures),
            "price": [round(v, 3) for v in centre[i].tolist()],
            "low": [round(v, 3) for v in low[i].tolist()],
            "high": [round(v, 3) for v in high[i].tolist()],
            "change_since_2005": round(
                float(centre[i][-1] - centre[i][SHOWN.index(2005)]), 3
            ),
            "change_range_90": [
                round(float(np.quantile(change[:, i], q)), 3) for q in (0.05, 0.95)
            ],
        }
        for i, f in enumerate(FEATURES)
    }


def coverage(prices, designs, sizes):
    """Share of cards the builder can finish, before and after, at the same costs."""
    costs = [
        (c["cost"], c["rarity"])
        for c in json.loads((ROOT / "data/budget_target_v1.json").read_bytes())["cells"]
        if c["rarity"] in ("common", "uncommon")
    ]
    built = defaultdict(lambda: defaultdict(list))
    for cost, rarity in costs:
        slot = {"cost": cost, "rarity": rarity, "family": "expansion", "year": YEAR}
        for name, model in (("fixed", None), ("yearly", sizes)):
            o = outlook(plan(prices, designs, **slot, sizes=model))
            built[rarity][name].append(o["status"].get("built", 0) if o else 0)
    return {r: {k: mean(v) for k, v in by.items()} for r, by in built.items()}


def study(prices, designs, data, creatures):
    if not data["source"] == prices["source"] == designs["source"]:
        raise ValueError("Creatures, prices and designs come from different catalogues")
    sizes = Sizes(creatures, FIRST)
    tuned = tune(sizes, scorer(sizes, designs))
    setting = tuned["chosen"]
    recent = [r for r in creatures if r["year"] >= 2023]
    sets = len({r["set"] for r in recent})
    one = [
        c
        for c in shapes(designs, YEAR)
        if c["year"] >= 2023 and c["kind"] != "vanilla" and c["family"] == "expansion"
    ]
    return {
        "version": 1,
        "source": data["source"],
        "year": YEAR,
        "creatures": len(creatures),
        "tuning": tuned,
        "gains": {name: gains(sizes, setting, *p) for name, p in PERIODS.items()},
        "reserved_power": reserved_power(sizes, setting),
        "recent_sets": {
            "sets": sets,
            "with_ability_per_set": sum(bool(r["abilities"]) for r in recent) / sets,
            "one_ability_only": len(one),
        },
        "comparison": {
            name: compare(sizes, prices, designs, setting, *period)
            for name, period in PERIODS.items()
        },
        "years": list(SHOWN),
        "prices": price_paths(sizes, setting),
        "finished": coverage(prices, designs, sizes),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, help="Extract creatures again")
    parser.add_argument("--reserved", type=Path, help="Score the three opened sets")
    parser.add_argument("--rebuild", action="store_true", help="Rerun the study")
    parser.add_argument("--graphs", type=Path)
    parser.add_argument("--cost", help="Show prices, for example '{2}{G}'")
    parser.add_argument("--rarity", choices=RARITIES[:2], default="common")
    parser.add_argument("--year", type=int, default=YEAR)
    args = parser.parse_args()
    if args.catalog:
        CREATURES.write_text(
            json.dumps(extract(args.catalog), separators=(",", ":")) + "\n"
        )
    data, creatures = load()
    prices, designs = (json.loads(p.read_bytes()) for p in (PRICES, DESIGNS))
    if args.rebuild:
        STUDY.write_text(
            json.dumps(study(prices, designs, data, creatures), sort_keys=True) + "\n"
        )
    if args.reserved:
        TESTED.write_text(
            json.dumps(reserved_test(args.reserved, creatures), sort_keys=True) + "\n"
        )
    if args.graphs:
        from scripts.size_figures import figures

        figures(json.loads(STUDY.read_bytes()), args.graphs)
    if args.cost:
        found = mana(args.cost)
        if not found or not found[0]:
            parser.error("Expected a positive fixed mana cost")
        slot = {
            "mv": found[0],
            "pips": found[1],
            "rarity": args.rarity,
            "family": "expansion",
            "frame": "Creature",
        }
        sizes = Sizes(creatures)
        budget = forecast(sizes, vanillas(designs), slot, args.year, CURRENT)
        print(f"Plain body: {budget['mean']:.1f} P+T")
        for a in ABILITIES:
            q = quote(sizes, slot, args.year, a, CURRENT)
            if q:
                print(f"{a}: {q[0]['mean']:+.2f} ({q[0]['cards']} cards)")
    elif not (args.catalog or args.reserved or args.rebuild or args.graphs):
        parser.error("Choose --cost, --catalog, --reserved, --rebuild or --graphs")


if __name__ == "__main__":
    main()
