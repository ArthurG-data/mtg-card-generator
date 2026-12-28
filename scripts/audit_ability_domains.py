"""Audit ability domains: implementation costs and forecasts for unseen mechanics."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from scripts.ability_domains import (
    BASE,
    DOMAINS,
    EFFECTS,
    FITS,
    MECHANICS,
    STEPS,
    Price,
    Relation,
    domain,
    folds,
    implementation,
    instances,
)
from scripts.audit_effect_distributions import catalogue
from scripts.companion_mechanics import RELATIONS, rows
from scripts.creature_ability_counts import set_draws

MINIMUM = 10
YEAR = 2024


def summary(values):
    values = np.array(values)
    spread = values.std(ddof=1) / np.sqrt(len(values)) if len(values) > 1 else 0
    return {
        "designs": len(values),
        "mean": round(float(values.mean()), 4),
        "error": round(float(spread), 4),
    }


def implementations(scored):
    """Extra mana where one ability explains everything beyond body and keywords."""
    cells = defaultdict(list)
    names = defaultdict(list)
    for r in scored:
        found = implementation(r)
        if found:
            place, delivery, name = found
            cells[place, delivery].append(r["extra"])
            if name:
                names[name].append(r["extra"])
    out = defaultdict(dict)
    for (place, delivery), values in sorted(cells.items()):
        out[place][delivery] = summary(values)
    return {
        "domains": out,
        "mechanics": {
            name: dict(summary(values), domain=domain(name))
            for name, values in sorted(names.items())
            if len(values) >= MINIMUM
        },
    }


def paired(scores, groups, methods, base):
    """Means by method and each method against the fit it builds on."""
    means, draws = set_draws(scores, groups)
    out = {}
    for i, method in enumerate(methods):
        j = methods.index(base.get(method, method))
        low, high = np.quantile(draws[:, i] - draws[:, j], [0.05, 0.95])
        out[method] = {
            "score": round(float(means[i]), 6),
            "vs_base": [round(float(v), 6) for v in (means[i] - means[j], low, high)],
        }
    return out


def split_scores(records, methods, base):
    """All scored records, then those with a mechanic unseen in training or not."""
    out = {}
    for name, keep in (("all", None), ("new", True), ("seen", False)):
        chosen = [r for r in records if keep is None or r[0] == keep]
        if not chosen:
            continue
        out[name] = dict(
            paired(
                np.array([r[2] for r in chosen]),
                [r[1] for r in chosen],
                methods,
                base,
            ),
            designs=len(chosen),
            sets=len({r[1] for r in chosen}),
        )
    return out


def study(made):
    scored, prices, level, relations = [], [], [], []
    by_fold = {}
    final = None
    for year, train, test in folds(made):
        scored += test
        known = {m.name for r in train for m in r["seen"].mechanics}
        fits = [Price(train, fit) for fit in FITS]
        steps = [Relation(train, step) for step in STEPS]
        errors = np.array([r["extra"] for r in test])[:, None] - np.column_stack(
            [f.predict(test) for f in fits]
        )
        # Each set's creatures without a named mechanic give the level, which
        # drifts between periods. What remains is the difference a mechanic makes.
        plain = defaultdict(list)
        for r, error in zip(test, errors, strict=True):
            if not r["seen"].mechanics:
                plain[r["set"]].append(error)
        named = [r for r in test if r["seen"].mechanics]
        before = len(prices)
        for r, error in zip(test, errors, strict=True):
            if r["seen"].mechanics:
                fresh = any(m.name not in known for m in r["seen"].mechanics)
                prices.append((fresh, r["set"], error**2))
                level.append(
                    (fresh, r["set"], (error - np.mean(plain[r["set"]], axis=0)) ** 2)
                )
        for r, name, relation in instances(test):
            truth = np.eye(len(RELATIONS))[RELATIONS.index(relation)]
            relations.append(
                (
                    name not in known,
                    r["set"],
                    [((s.predict(name) - truth) ** 2).sum() for s in steps],
                )
            )
        by_fold[year] = {
            "training": len(train),
            "designs": len(test),
            "with_mechanic": len(named),
            "new_mechanics": sorted(
                {m.name for r in named for m in r["seen"].mechanics} - known
            ),
            "price": split_scores(prices[before:], FITS, BASE),
            "difference": split_scores(level[before:], FITS, BASE),
            "drift": round(
                float(np.mean([e[0] for v in plain.values() for e in v])), 4
            ),
        }
        if year == YEAR:
            final = fits, steps[1], train
    fits, relation, train = final
    price = fits[FITS.index("mechanic")]
    joint = fits[FITS.index("joint")]
    found = instances(train)
    mix = Counter((domain(n), k) for _, n, k in found)
    domains = {}
    for place in (*DOMAINS, "other"):
        counts = [mix[place, k] for k in RELATIONS]
        domains[place] = {
            "price": round(price.terms("domain ").get(place, 0.0), 4),
            "price_apart": round(joint.terms("domain ").get(place, 0.0), 4),
            "instances": sum(counts),
            "relations": dict(zip(RELATIONS, counts, strict=True)),
            "forecast": relation.predict(
                next((n for n, d in MECHANICS.items() if d == place), "")
            )
            .round(4)
            .tolist(),
        }
    return {
        "taxonomy": {
            "mechanics": {
                place: sorted(n for n, d in MECHANICS.items() if d == place)
                for place in DOMAINS
            },
            "effects": EFFECTS,
            "unassigned": sorted(
                {m.name for r in made for m in r["seen"].mechanics} - set(MECHANICS)
            ),
        },
        "implementations": implementations(scored),
        "price": {
            "unit": "squared error in mana on creatures with a named mechanic",
            "fits": FITS,
            "differences": "estimate, p05, p95 by printed set, against the base fit",
            "base": BASE,
            "folds": by_fold,
            "overall": split_scores(prices, FITS, BASE),
            "difference": split_scores(level, FITS, BASE),
        },
        "relation": {
            "unit": "multiclass Brier per named mechanic on a card",
            "steps": STEPS,
            "overall": split_scores(relations, STEPS, dict(zip(STEPS[1:], STEPS))),
        },
        "before_2024": {
            "named": round(price.terms("named")[""], 4),
            "apart": round(joint.terms("apart")[""], 4),
            "tied": round(joint.terms("tied")[""], 4),
            "relation_only": {
                k: round(fits[FITS.index("relation")].terms(k)[""], 4)
                for k in ("apart", "tied")
            },
            "domains": domains,
            "mechanics": {
                k: round(v, 4) for k, v in sorted(price.terms("mechanic ").items())
            },
        },
    }


def run(path):
    return study(rows([r for r in catalogue(path)[2] if r["host"] == "Creature"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.write_text(
        json.dumps(run(args.catalog), sort_keys=True, indent=2, allow_nan=False) + "\n"
    )
