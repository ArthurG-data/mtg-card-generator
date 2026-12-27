"""Test how two abilities share one budget."""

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

from models.budget_curve import vanillas
from models.budget_target import (
    SHAPE,
    build,
    outlook,
    plan,
    shape_weights,
    share_power,
    simple_creatures,
    subtract,
)
from models.creature_size import (
    SECOND,
    Sizes,
    finished_score,
    forecast,
    pair_price,
    price,
    whole_points,
)
from models.joint_affordability import invalid_body, parts
from models.price_backtest import crps
from scripts.audit_size import DESIGNS, PERIODS, PRICES, YEAR, load, normal

SUMMARY = ROOT / "data/ability_pairs_v1.json"
SHOWN = {
    "flying+vigilance": "{2}{W}",
    "flash+flying": "{2}{U}",
    "flying+lifelink": "{2}{W}",
    "first strike+flying": "{2}{W}",
    "haste+trample": "{2}{R}",
    "deathtouch+flying": "{2}{B}",
    "draw+flying": "{2}{U}",
    "defender+reach": "{2}{G}",
}
SURCHARGE = 5
SAMPLES = range(1, 7)
SAMPLE = {
    "cost": "{3}{W}",
    "mix": {"flying+vigilance": 1, "first strike+flying": 1, "flying+lifelink": 1},
}


def fitted(sizes):
    return sizes.setting["half_life"], sizes.setting["shrink"]


def slot_of(r):
    return {
        "mv": r["mv"],
        "pips": r["pips"],
        "rarity": "uncommon" if r["uncommon"] else "common",
        "family": "expansion",
        "frame": "Creature",
    }


def pairs_between(sizes, start, stop, *, text=False):
    return [
        i
        for i, r in enumerate(sizes.creatures)
        if start <= r["year"] < stop
        and len(r["abilities"]) == 2
        and (text or not r["words"])
    ]


def bootstrap(groups, statistic):
    """90% range from resampling whole sets."""
    keys, rng = sorted(groups), random.Random(1)
    draws = [
        statistic([v for k in rng.choices(keys, k=len(keys)) for v in groups[k]])
        for _ in range(1000)
    ]
    return [float(np.quantile(draws, q)) for q in (0.05, 0.95)]


def compare(sizes, designs, start, stop):
    """Forecast each printed pair with no other text from strictly earlier years."""
    plain = vanillas(designs)
    scores, by_set, alone = defaultdict(list), defaultdict(list), 0
    fields = ("mv", "pips", "uncommon")
    for i in pairs_between(sizes, start, stop):
        r = sizes.creatures[i]
        year, slot, feature = r["year"], slot_of(r), "+".join(r["abilities"])
        peers = Counter(
            o["pt"]
            for o in sizes.creatures
            if o["year"] < year and not o["words"] and all(o[f] == r[f] for f in fields)
        )
        if not peers:
            alone += 1
            continue
        budget = forecast(sizes, plain, slot, year, sizes.setting)["probabilities"]
        coef = sizes.fit(year, *fitted(sizes))
        itemized = pair_price(coef, slot, year, feature)

        def left(amount, budget=budget, feature=feature):
            return normal(subtract(budget, feature, whole_points(amount)))

        methods = {
            "copy": {k: n / peers.total() for k, n in peers.items()},
            "sum": left(sum(itemized["alone"].values())),
            "pair": left(itemized["price"]),
            "pair_without_rule": left(price(coef, slot, year, feature)),
        }
        row = {k: finished_score(odds, r["pt"]) for k, odds in methods.items()}
        for k, v in row.items():
            scores[k].append(v)
        by_set[r["set"]].append(row)
    out = {
        k: {f: mean(r[f] for r in v) for f in ("crps", "coverage", "error")}
        for k, v in scores.items()
    }
    for other in ("copy", "sum"):
        out[other]["saved_range_90"] = bootstrap(
            by_set,
            lambda rows, o=other: mean(r[o]["crps"] - r["pair"]["crps"] for r in rows),
        )
    return {"n": len(scores["pair"]), "without_peers": alone, **out}


def surcharge(sizes, start, stop, *, text):
    """Would an extra charge, learned from earlier pairs, have helped?"""
    groups, base = defaultdict(list), []
    for i in pairs_between(sizes, start, stop, text=text):
        year = int(sizes.year[i])
        coef = sizes.fit(year, *fitted(sizes))
        known = pairs_between(sizes, 0, year, text=True)
        w = sizes.weight[known]
        gap = float(
            w @ (sizes.y[known] - sizes.x[known] @ coef) / (w.sum() + SURCHARGE)
        )
        miss = float(sizes.y[i] - sizes.x[i] @ coef)
        weight = float(sizes.weight[i])
        base.append(weight * miss**2)
        groups[sizes.creatures[i]["set"]].append(
            (weight * miss**2, weight * (miss - gap) ** 2)
        )

    def saved(rows):
        return 1 - sum(b for _, b in rows) / sum(a for a, _ in rows)

    return {
        "n": len(base),
        "error_removed": saved([v for g in groups.values() for v in g]),
        "range_90": bootstrap(groups, saved),
    }


def discounts(sizes):
    """Today's price of familiar pairs at three mana, beside their single prices."""
    from models.vanilla_budget import mana

    sets = defaultdict(list)
    for r in sizes.creatures:
        sets[r["set"]].append(r)
    codes, rng = sorted(sets), random.Random(1)
    resampled = [
        Sizes(
            [r for s in rng.choices(codes, k=len(codes)) for r in sets[s]],
            sizes.setting,
        ).fit(YEAR, *fitted(sizes))
        for _ in range(200)
    ]
    out = {}
    for feature, cost in SHOWN.items():
        mv, pips = mana(cost)
        slot = {"mv": mv, "pips": pips, "rarity": "common"}
        draws = [pair_price(c, slot, YEAR, feature)["price"] for c in resampled]
        out[feature] = {
            "cost": cost,
            "cards": sum(
                r["abilities"] == sorted(parts(feature)) for r in sizes.creatures
            ),
            **pair_price(sizes.fit(YEAR, *fitted(sizes)), slot, YEAR, feature),
            "price_range_90": [float(np.quantile(draws, q)) for q in (0.05, 0.95)],
        }
    return out


def power_error(sizes, start, stop):
    """Given the true total, which printed bodies predict a pair's power best?"""
    known = [
        {**c, "year": r["year"]}
        for r, c in zip(
            [r for r in sizes.creatures if not r["words"] and len(r["abilities"]) <= 2],
            simple_creatures(sizes, YEAR),
            strict=True,
        )
    ]
    losses = defaultdict(list)
    for c in known:
        total = sum(c["pt"])
        if "+" not in c["kind"] or not start <= c["year"] < stop or total < 2:
            continue
        earlier = [o for o in known if o["year"] < c["year"]]
        for name, feature in (("similar", c["kind"]), ("plain", "vanilla")):
            weights = shape_weights(earlier, feature, c["pips"], total, SHAPE)
            odds = Counter()
            for o, w in zip(earlier, weights, strict=True):
                body = share_power(o["pt"], total)
                if not invalid_body(c["kind"], body):
                    odds[body[0]] += w
            mass = sum(odds.values())
            losses[name].append(
                crps({k: w / mass for k, w in odds.items()}, c["pt"][0])
            )
        even = dict.fromkeys(range(total), 1 / total)
        losses["even"].append(crps(even, c["pt"][0]))
    return {"n": len(losses["even"]), **{k: mean(v) for k, v in losses.items()}}


def number(feature):
    return 0 if feature == "vanilla" else len(parts(feature))


def counts(mix):
    total = Counter()
    for feature, share in mix.items():
        total[number(feature)] += share
    return {n: total[n] for n in range(3)}


def finished(prices, designs, sizes):
    """Keep the historical share of vanilla, one-ability and two-ability cards?"""
    costs = [
        (c["cost"], c["rarity"])
        for c in json.loads((ROOT / "data/budget_target_v1.json").read_bytes())["cells"]
        if c["rarity"] in ("common", "uncommon")
    ]
    out = defaultdict(lambda: defaultdict(list))
    for cost, rarity in costs:
        o = outlook(
            plan(
                prices,
                designs,
                cost=cost,
                rarity=rarity,
                family="expansion",
                year=YEAR,
                sizes=sizes,
            )
        )
        cell = out[rarity]
        cell["built"].append(o["status"].get("built", 0))
        cell["requested"].append(counts(o["requested_mix"]))
        cell["finished"].append(counts(o["built_mix"]))
    return {
        rarity: {
            "costs": len(cell["built"]),
            "built": mean(cell["built"]),
            **{
                k: [mean(c[n] for c in cell[k]) for n in range(3)]
                for k in ("requested", "finished")
            },
        }
        for rarity, cell in out.items()
    }


def study(prices, designs, data, creatures):
    sizes = Sizes(creatures, SECOND)
    context = plan(
        prices,
        designs,
        **SAMPLE,
        rarity="common",
        family="expansion",
        year=YEAR,
        sizes=sizes,
    )
    return {
        "version": 1,
        "source": data["source"],
        "year": YEAR,
        "pairs": {
            "all": len(pairs_between(sizes, 0, YEAR, text=True)),
            "without_other_text": len(pairs_between(sizes, 0, YEAR)),
        },
        "comparison": {k: compare(sizes, designs, *p) for k, p in PERIODS.items()},
        "surcharge": {
            k: {
                "all": surcharge(sizes, *p, text=True),
                "without_other_text": surcharge(sizes, *p, text=False),
            }
            for k, p in PERIODS.items()
        },
        "discounts": discounts(sizes),
        "shape": {k: power_error(sizes, *p) for k, p in PERIODS.items()},
        "finished": finished(prices, designs, sizes),
        "sample_cost": SAMPLE["cost"],
        "samples": [
            {
                "seed": seed,
                "status": r["status"],
                "feature": r["feature"],
                "budget": r["budget"]["draw"],
                "price": r["price"]["draw"]["value"],
                "card": r["card"],
            }
            for seed in SAMPLES
            for r in [build(context, seed)]
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rebuild", action="store_true", help="Rerun the study")
    parser.add_argument("--graphs", type=Path)
    args = parser.parse_args()
    if not (args.rebuild or args.graphs):
        parser.error("Choose --rebuild or --graphs")
    if args.rebuild:
        data, creatures = load()
        prices, designs = (json.loads(p.read_bytes()) for p in (PRICES, DESIGNS))
        SUMMARY.write_text(
            json.dumps(study(prices, designs, data, creatures), sort_keys=True) + "\n"
        )
    if args.graphs:
        from scripts.pair_figures import figures

        figures(json.loads(SUMMARY.read_bytes()), args.graphs)


if __name__ == "__main__":
    main()
