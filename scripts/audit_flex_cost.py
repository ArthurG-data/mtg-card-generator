"""Measure starting-body differences for landcycling and affinity, offline."""

import argparse
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from models.mana_layers import example
from scripts.audit_mana_flexibility import CYCLE, classify
from scripts.audit_mana_layers import paired_interval
from scripts.audit_mana_stats import fit_contrasts
from scripts.audit_mana_tiers import context, forecast
from scripts.audit_vanilla import development_sample

OFFSETS = range(4)


def prepare(product, card):
    """Re-read just the remaining rules so the focal mechanic cannot explain itself."""
    r = example(product, card)
    if not r:
        return None
    routes = classify(card["text"], r["mv"])
    kw = set(card["kw"])
    land = routes["landcycling"]
    affinity = "Affinity" in kw
    if land and affinity:
        return None
    if not (land or affinity):
        if routes["any"] or "Cycling" in kw:
            return None
        return dict(r, group="control")
    lines = card["text"].splitlines()
    remaining = []
    for line in lines:
        text = line.strip().lower()
        if land:
            match = CYCLE.match(text)
            remove = match and match["land"]
        else:
            remove = text.startswith("affinity for ")
        if not remove:
            remaining.append(line)
    if len(remaining) != len(lines) - 1:
        raise ValueError(f"Review mechanism for {r['name']}")
    tags = [
        k
        for k in kw
        if not (k.lower().endswith("cycling") if land else k == "Affinity")
    ]
    cleaned = example(product, dict(card, text="\n".join(remaining), kw=tags))
    if not cleaned or cleaned["pt"] != r["pt"]:
        raise ValueError("Mechanism removal changed starting body")
    return dict(cleaned, group="landcycling" if land else "affinity")


def matched(rows, extra=()):
    def key(r):
        return tuple(r[k] for k in ("mv", "pips", "frame", "rarity", *extra))

    donors = defaultdict(list)
    targets = []
    for r in rows:
        if r["group"] == "control":
            donors[key(r)].append(sum(r["pt"]))
        else:
            targets.append(r)
    gaps = [sum(r["pt"]) - np.mean(donors[key(r)]) for r in targets if key(r) in donors]
    return {
        "targets": len(targets),
        "covered": len(gaps),
        "gap": float(np.mean(gaps)) if gaps else None,
    }


def difference(rows, rules=True):
    """Target minus comparison at the same printed mana value."""
    z = [
        dict(context(r, "adjusted" if rules else "body", True), cost=str(r["mv"]))
        for r in rows
    ]
    x = np.column_stack((np.ones(len(rows)), [r["group"] != "control" for r in rows]))
    p, t = np.array([r["pt"] for r in rows]).T
    result = {}
    for name, y in [("power", p), ("toughness", t), ("total", p + t)]:
        contrast, _ = fit_contrasts(rows, x, y, z)
        result[name] = contrast(np.array([0, 1]))
    return result


def describe(rows):
    targets = [r for r in rows if r["group"] != "control"]
    control = [r for r in rows if r["group"] == "control"]
    sets = sorted({r["set"] for r in targets})
    return {
        "target_cards": len(targets),
        "target_sets": len(sets),
        "shared_sets": len(set(sets) & {r["set"] for r in control}),
        "comparison_cards": len(control),
        "target_mean": float(np.mean([sum(r["pt"]) for r in targets])),
        "comparison_mean": float(np.mean([sum(r["pt"]) for r in control])),
        "matched": matched(rows),
        "same_set": matched(rows, ("set",)),
        "same_family": matched(rows, ("family",)),
        "without_rules": difference(rows, False),
        "adjusted": difference(rows),
        "omit_set": {
            s: difference([r for r in rows if r["set"] != s])["total"]["estimate"]
            for s in sets
        },
    }


def quotes(rows):
    """Change only generic mana and hide starting stats from the forecast."""
    out = []
    for r in rows:
        query = {k: v for k, v in r.items() if k != "pt"}
        for d in OFFSETS:
            out.append(dict(query, mv=max(1, len(r["pips"]), r["mv"] - d)))
    return out


def choose(errors):
    return int(np.argmin(np.mean(errors**2, axis=0)))


def summarize(errors):
    return [
        {
            "discount": d,
            "mse": float(np.mean(e**2)),
            "mae": float(np.mean(abs(e))),
            "bias": float(e.mean()),
        }
        for d, e in enumerate(errors.T)
    ]


def evaluate_offsets(past, later, sets):
    """Freeze the earlier choice and compare with printed on each later set."""
    selected = choose(past)
    delta = later[:, selected] ** 2 - later[:, 0] ** 2
    one = later[:, 1] ** 2 - later[:, 0] ** 2
    return {
        "selected": selected,
        "earlier_cards": len(past),
        "later_cards": len(later),
        "later_sets": len(set(sets)),
        "earlier": summarize(past),
        "later": summarize(later),
        "mse_change": float(delta.mean()),
        "range_90": paired_interval(sets, delta),
        "improved": int((delta < 0).sum()),
        "worse": int((delta > 0).sum()),
        "one_lower_vs_printed": {
            "range_90": paired_interval(sets, one),
            "omit_later_set": {
                s: float(one[np.asarray(sets) != s].mean())
                for s in sorted(set(sets))
                if len(set(sets)) > 1
            },
        },
    }


def backtest(rows):
    errors = defaultdict(dict)
    later_sets = {}
    for start, stop in [(2020, 2024), (2024, 2026)]:
        train = [r for r in rows if r["year"] < start and r["group"] == "control"]
        test = [r for r in rows if start <= r["year"] < stop and 4 <= r["mv"] <= 7]
        actual = np.array([sum(r["pt"]) for r in test])
        pred = forecast(train, quotes(test), "adjusted", start)
        for group in ("affinity", "landcycling", "control", "land_six_common"):
            if group == "land_six_common":
                mask = np.array(
                    [
                        r["group"] == "landcycling"
                        and r["mv"] == 6
                        and r["rarity"] == "common"
                        for r in test
                    ]
                )
            else:
                mask = np.array([r["group"] == group for r in test])
            for method in ("quadratic", "slots"):
                errors[group, method][start] = (
                    pred[method].reshape(-1, len(OFFSETS)) - actual[:, None]
                )[mask]
            if start == 2024:
                later_sets[group] = [
                    r["set"] for r, m in zip(test, mask, strict=True) if m
                ]
    result = {}
    for (group, method), periods in errors.items():
        past, later = periods[2020], periods[2024]
        result.setdefault(group, {})[method] = evaluate_offsets(
            past, later, later_sets[group]
        )
    return result


def study(catalog):
    base, cards = development_sample(catalog)
    rows = [
        r for p, c in cards if p["release"] >= "2010-01-01" and (r := prepare(p, c))
    ]
    recent = [r for r in rows if r["year"] >= 2020 and 4 <= r["mv"] <= 9]
    land = [r for r in recent if r["group"] != "affinity"]
    affinity = [r for r in recent if r["group"] != "landcycling"]
    return {
        "source": base["source"],
        "land_six_common": describe(
            [r for r in land if r["mv"] == 6 and r["rarity"] == "common"]
        ),
        "land_six_broader_controls": describe(
            [
                r
                for r in land
                if r["mv"] <= 7
                and (
                    r["group"] == "control"
                    or (r["mv"] == 6 and r["rarity"] == "common")
                )
            ]
        ),
        "land_all": describe([r for r in land if r["mv"] <= 7]),
        "affinity": describe([r for r in affinity if r["mv"] <= 7]),
        "affinity_through_nine": describe(affinity),
        "backtest": backtest([r for r in rows if r["mv"] <= 7]),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.write_text(
        json.dumps(study(args.catalog), indent=2, sort_keys=True, allow_nan=False)
        + "\n"
    )
