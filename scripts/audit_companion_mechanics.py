"""Audit what accompanies a known creature effect and score forecasts on later designs."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from models.rules_core import ABILITY_WORD, QUOTED
from scripts.audit_effect_distributions import catalogue
from scripts.companion_mechanics import (
    FITS,
    METHODS,
    OUTCOMES,
    PERIODS,
    RELATIONS,
    WINDOWS,
    effects,
    forecasts,
    observed,
    rows,
    training,
)
from scripts.creature_ability_counts import set_draws

YEAR = 2024
MINIMUM = 20
BINS = 5
ROUTES = ("single", "paragraphs", "both", "mechanic")
FIELDS = {
    "effect": lambda r: r["seen"].effects[0],
    "rarity": lambda r: r["rarity"],
    "color": lambda r: r["color"],
    "mana": lambda r: str(min(6, r["mv"])),
}


def ordered(counts, keys):
    return {k: counts[k] for k in keys}


def tally(group):
    seen = [r["seen"] for r in group]
    return {
        "designs": len(seen),
        "routes": ordered(Counter(s.route for s in seen), ROUTES),
        "mechanic": sum(bool(s.mechanics) for s in seen),
        "relation": ordered(Counter(s.relation for s in seen), RELATIONS),
        "relation_when_needed": ordered(
            Counter(s.relation for s in seen if s.route == "mechanic"), RELATIONS
        ),
        "compound": sum(s.compound for s in seen),
        "compound_single": sum(s.compound for s in seen if s.route == "single"),
        "modal": sum(s.modal for s in seen),
        "unread": sum(bool(s.unread) for s in seen),
    }


def card(r):
    s = r["seen"]
    return {
        "name": r["name"],
        "set": r["set"],
        "rarity": r["rarity"],
        "text": r["text"],
        "effects": s.effects,
        "mechanics": [list(m) for m in s.mechanics],
        "unread": s.unread,
    }


def sample(group, test, size=3):
    """The first card from each set in turn, so examples span the period."""
    found = sorted(filter(test, group), key=lambda r: (r["set"], r["name"]))
    by_set = defaultdict(list)
    for r in found:
        by_set[r["set"]].append(r)
    picks = []
    for depth in range(size):
        picks += [cards[depth] for cards in by_set.values() if len(cards) > depth]
    return {"designs": len(found), "examples": [card(r) for r in picks[:size]]}


def worded(r):
    return any(ABILITY_WORD.match(line) for line in r["text"].splitlines())


def quoted_only(r):
    """The primary effect tag exists only inside a token's quoted ability."""
    s = r["seen"]
    return s.effects[0] not in effects(QUOTED.sub("", r["text"]))


def audit(made):
    known = [r for r in made if r["seen"].effects]
    recent = [r for r in known if r["year"] >= YEAR]
    periods = {}
    for year in PERIODS:
        group = [r for r in known if year <= r["year"] < year + 2]
        names = defaultdict(Counter)
        for r in group:
            for m in r["seen"].mechanics:
                names[m.name][m.relation] += 1
        periods[year] = dict(
            tally(group),
            creatures=sum(year <= r["year"] < year + 2 for r in made),
            mechanics={k: ordered(v, RELATIONS) for k, v in sorted(names.items())},
        )
    sets = {}
    for code in sorted({r["set"] for r in made if r["year"] >= PERIODS[0]}):
        group = [r for r in made if r["set"] == code]
        sets[code] = dict(
            tally([r for r in group if r["seen"].effects]),
            year=group[0]["year"],
            creatures=len(group),
            creatures_with_mechanic=sum(bool(r["seen"].mechanics) for r in group),
        )
    examples = {
        route: sample(recent, lambda r, k=route: r["seen"].route == k)
        for route in ROUTES[1:3]
    }
    for relation in RELATIONS:
        examples[relation] = sample(
            recent,
            lambda r, k=relation: (
                r["seen"].route == "mechanic" and r["seen"].relation == k
            ),
        )
    examples["compound"] = sample(
        recent, lambda r: r["seen"].route == "single" and r["seen"].compound
    )
    ambiguous = {
        "unread": sample(recent, lambda r: r["seen"].unread),
        "modal": sample(recent, lambda r: r["seen"].modal),
        "ability_word": sample(recent, worded),
        "quoted_only": sample(recent, quoted_only),
    }
    return {
        "periods": periods,
        "sets": sets,
        "examples": examples,
        "ambiguous": ambiguous,
    }


def nested(values):
    """Arrange values listed by method as window, then fit."""
    out = {w: {} for w in WINDOWS}
    for (window, fit), v in zip(METHODS, values, strict=True):
        out[window][fit] = np.round(v, 6).tolist()
    return out


def calibration(probs, truth):
    """Mean forecast, observed rate and designs in equal groups by forecast."""
    order = np.argsort(probs, kind="stable")
    return [
        [round(float(probs[i].mean()), 6), round(float(truth[i].mean()), 6), len(i)]
        for i in np.array_split(order, BINS)
    ]


def forecast(made):
    periods = {}
    batches, truths, groups = [], [], []
    for year in PERIODS:
        test, probs, truth = forecasts(made, year)
        periods[year] = {
            "designs": len(test),
            "sets": len({r["set"] for r in test}),
            "training": {w: len(training(made, year, "pooled", w)) for w in WINDOWS},
            "observed": truth.mean(1).round(6).tolist(),
            "brier": nested(((probs - truth) ** 2).mean(-1)),
            "forecast": nested(probs.mean(-1)),
        }
        batches.append(np.moveaxis(probs, -1, 0))
        truths.append(truth.T)
        groups.extend(r["set"] for r in test)
    probs = np.concatenate(batches)
    truth = np.concatenate(truths)
    scores = (probs - truth[:, None]) ** 2
    means, draws = set_draws(scores, groups)

    def interval(i, j):
        bounds = np.quantile(draws[:, i] - draws[:, j], [0.05, 0.95], axis=0)
        return np.column_stack((means[i] - means[j], bounds.T)).round(6).tolist()

    index = {m: i for i, m in enumerate(METHODS)}
    overall = {
        "brier": nested(means),
        "vs_previous": nested(
            [interval(i, max(i - 1, index[w, FITS[0]])) for (w, _), i in index.items()]
        ),
        "vs_pooled": nested(
            [interval(i, index[w, "pooled"]) for (w, _), i in index.items()]
        ),
        "recent_vs_history": {
            fit: interval(index["recent", fit], index["history", fit]) for fit in FITS
        },
    }
    # Whether a set's average forecast lands near that set's observed rate.
    codes = list(dict.fromkeys(groups))
    member = np.array(groups)[:, None] == np.array(codes)
    size = member.sum(0)
    seen = (member.T @ truth) / size[:, None]
    mean = np.einsum("ns,nmo->smo", member, probs) / size[:, None, None]
    gap = np.abs(mean - seen[:, None]).transpose(1, 2, 0) @ size / size.sum()
    return {
        "outcomes": OUTCOMES,
        "fits": FITS,
        "windows": WINDOWS,
        "differences": "estimate, p05, p95 by printed set, per outcome",
        "periods": periods,
        "overall": overall,
        "bins": {
            o: nested(
                [calibration(probs[:, m, k], truth[:, k]) for m in range(len(METHODS))]
            )
            for k, o in enumerate(OUTCOMES)
        },
        "set_gap": nested(gap),
        "sets": {
            code: {
                "designs": int(size[s]),
                "observed": seen[s].round(6).tolist(),
                "forecast": nested(mean[s]),
            }
            for s, code in enumerate(codes)
        },
    }


def support(made):
    known = [r for r in made if r["seen"].effects and r["year"] < YEAR]
    recent = [r for r in known if r["year"] >= YEAR - 4]

    def counts(group):
        return [len(group), *np.sum([observed(r["seen"]) for r in group], 0).tolist()]

    fields = {}
    for field, key in FIELDS.items():
        fields[field] = {}
        for value in sorted({key(r) for r in known}):
            short = [r for r in recent if key(r) == value]
            fields[field][value] = {
                "history": counts([r for r in known if key(r) == value]),
                "recent": counts(short) if short else [0, 0, 0, 0],
                "fallback": len(short) < MINIMUM,
            }
    cells = Counter(tuple(key(r) for key in FIELDS.values()) for r in recent)
    first = {}
    for r in sorted(made, key=lambda r: r["year"]):
        for m in r["seen"].mechanics:
            first.setdefault(m.name, r["year"])
    mechanics = {}
    coverage = {}
    for year in PERIODS:
        found = Counter()
        group = [r for r in made if year <= r["year"] < year + 2]
        for code in sorted({r["set"] for r in group}):
            cards = [r for r in group if r["set"] == code]
            names = Counter(
                n for r in cards for n in {m.name for m in r["seen"].mechanics}
            )
            relations = defaultdict(Counter)
            for r in cards:
                for m in r["seen"].mechanics if r["seen"].effects else ():
                    relations[m.name][m.relation] += 1
                    found["instances"] += 1
                    found["shared"] += names[m.name] > 1
                    found["earlier"] += first[m.name] < r["year"]
            mechanics[code] = {
                name: {
                    "creatures": n,
                    "with_effect": ordered(relations[name], RELATIONS),
                    "earlier": first[name] < cards[0]["year"],
                }
                for name, n in sorted(names.items())
            }
        coverage[year] = ordered(found, ("instances", "shared", "earlier"))
    return {
        "training": f"designs before {YEAR}, recent from {YEAR - 4}",
        "minimum": MINIMUM,
        "counts": "designs, mechanic, paragraphs, abilities",
        "fields": fields,
        "cells": {
            "fields": list(FIELDS),
            "cells": len(cells),
            "supported": sum(n >= MINIMUM for n in cells.values()),
            "designs": len(recent),
            "designs_supported": sum(n for n in cells.values() if n >= MINIMUM),
        },
        "mechanics": mechanics,
        "coverage": coverage,
    }


def run(path):
    made = rows([r for r in catalogue(path)[2] if r["host"] == "Creature"])
    return {"audit": audit(made), "forecast": forecast(made), "support": support(made)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.write_text(
        json.dumps(run(args.catalog), sort_keys=True, indent=2, allow_nan=False) + "\n"
    )
