"""Compare high-power prices, frequencies and prediction thresholds by color."""

import argparse
import json
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from models.mana_layers import MANA_BASELINE, example, score
from scripts.audit_mana_flexibility import classify
from scripts.audit_mana_layers import FOLDS, paired_interval, run_method
from scripts.audit_mana_stats import COLORS, adjusted_contrasts, mono
from scripts.audit_power_prices import replay_fold
from scripts.audit_recent_mana import summarize
from scripts.audit_vanilla import development_sample


def color(row):
    return row["pips"][0] if mono(row) else "other"


def cutoff(rows, errors, prior=10):
    """Use only selection-period losses on cards where the two choices can differ."""
    big = np.array([r["pt"][0] >= 5 for r in rows])
    colors = np.array([color(r) for r in rows])
    delta = errors[4] - errors[5]
    pooled = delta[big].mean()
    result = {"shared": 4 if pooled < 0 else 5}
    for c in COLORS:
        values = delta[big & (colors == c)]
        result[c] = 4 if values.sum() + prior * pooled < 0 else 5
    return result


def discount(rows, knot):
    pieces = []
    for a, b in FOLDS:
        train = [r for r in rows if r["year"] < a]
        test = [r for r in rows if a <= r["year"] < b]
        pred = replay_fold(train, test, "locked", query_knot=knot)
        pieces.append(pred[-1])
    return np.concatenate(pieces)


def assess(rows, predictions):
    years = np.array([r["year"] for r in rows])
    sets = np.array([r["set"] for r in rows])
    colors = np.array([color(r) for r in rows])
    power = np.array([r["pt"][0] for r in rows])
    actual = np.array([r["mv"] for r in rows])
    select = (years >= 2020) & (years < 2024)
    latest = years >= 2024
    loss = {}
    for knot in (4, 5):
        p = predictions[str(knot)]
        unchanged = power <= knot
        np.testing.assert_allclose(
            p[unchanged], predictions["locked"][unchanged], atol=1e-10, rtol=0
        )
        if not np.allclose(p.sum(axis=1), 1) or p.min() < -1e-10:
            raise ValueError("Invalid probabilities")
        loss[knot] = score(p[select], actual[select])[:, 0]
    earlier = [r for r in rows if 2020 <= r["year"] < 2024]
    choice = cutoff(earlier, loss)
    independent = cutoff(earlier, loss, prior=0)

    def by_color(policy):
        knots = np.array([policy.get(c, policy["shared"]) for c in colors])
        return np.where((knots == 4)[:, None], predictions["4"], predictions["5"])

    variants = {
        **predictions,
        "shared": predictions[str(choice["shared"])],
        "color": by_color(choice),
        "independent": by_color(independent),
        "green_first": np.where(
            (colors == "G")[:, None], predictions["4"], predictions["5"]
        ),
    }
    big = power >= 5
    regular = np.array([r["pt"] != (12, 8) for r in rows])
    masks = {
        "all": np.ones(len(rows), dtype=bool),
        "five_plus": big,
        "five": power == 5,
        "six_plus": power >= 6,
        "five_plus_trim": big & regular,
        "trim": regular,
        "green_trim": big & (colors == "G") & regular,
        "ordinary": big & np.array([not r["flex"] for r in rows]),
        "non_green_mono": big & np.isin(colors, list("WUBR")),
    }
    masks.update({c: big & (colors == c) for c in (*COLORS, "other")})
    out = {"thresholds": choice, "independent": independent}
    for label, period in [("selection", select), ("latest", latest)]:
        table = {}
        for band, mask in masks.items():
            use = period & mask
            if not use.any():
                continue
            result = summarize(
                {k: p[use] for k, p in variants.items()}, actual[use], sets[use]
            )
            d = (
                score(variants["color"][use], actual[use])[:, 0]
                - score(variants["shared"][use], actual[use])[:, 0]
            )
            result["color_minus_shared"] = float(d.mean())
            if result["sets"] > 1:
                result["color_minus_shared_90"] = paired_interval(sets[use], d)
                change = (
                    score(variants["color"][use], actual[use])[:, 0]
                    - score(variants["locked"][use], actual[use])[:, 0]
                )
                result["color_minus_locked_omit"] = {
                    s: float(change[sets[use] != s].mean())
                    for s in sorted(set(sets[use]))
                }
            difference = (
                score(variants["4"][use], actual[use])[:, 0]
                - score(variants["5"][use], actual[use])[:, 0]
            )
            result["four_minus_five_90"] = (
                paired_interval(sets[use], difference) if result["sets"] > 1 else None
            )
            table[band] = result
        out[label] = table
    return out


def forecasts(rows):
    with ProcessPoolExecutor(max_workers=3) as pool:
        jobs = {str(k): pool.submit(discount, rows, k) for k in (4, 5)}
        locked = pool.submit(run_method, MANA_BASELINE, rows)
        neighbors = pool.submit(run_method, "neighbors", rows)
        predictions = {k: job.result() for k, job in jobs.items()}
        predictions.update(
            locked=locked.result()[0][-1], neighbors=neighbors.result()[0][-1]
        )
    test = [r for a, b in FOLDS for r in rows if a <= r["year"] < b]
    return assess(test, predictions)


def load(path):
    base, cards = development_sample(path)
    rows = []
    for product, card in cards:
        if r := example(product, card):
            r["flex"] = (
                classify(card["text"], r["mv"])["reduction"] or "Cycling" in card["kw"]
            )
            rows.append(r)
    return base["source"], rows


def count_stats(rows):
    pt = np.array([r["pt"] for r in rows])
    return {
        "cards": len(rows),
        **{
            f"{name}{k}": int((pt[:, i] >= k).sum())
            for i, name in enumerate(("p", "t"))
            for k in (4, 5, 6)
        },
    }


def overlap(rows):
    """Compare the colors within common set and mana cells with overlap weights."""
    cells = defaultdict(lambda: defaultdict(list))
    for r in rows:
        if color(r) in ("U", "G"):
            cells[r["set"], r["mv"]][color(r)].append(r["pt"])
    common = [v for v in cells.values() if len(v) == 2]
    weights = [1 / (1 / len(v["U"]) + 1 / len(v["G"])) for v in common]
    out = {"cells": len(common)}
    for c in "UG":
        out[c] = {"cards": sum(len(v[c]) for v in common)}
        for i, stat in enumerate(("p", "t")):
            for k in (4, 5, 6):
                rates = [np.mean(np.array(v[c])[:, i] >= k) for v in common]
                out[c][stat + str(k)] = float(np.average(rates, weights=weights))
    return out


def matched(rows):
    """Give each exact body, pip count, frame and rarity one vote."""
    cells = defaultdict(lambda: defaultdict(list))
    for r in rows:
        if color(r) in ("U", "G"):
            cells[r["pt"], len(r["pips"]), r["frame"], r["rarity"]][color(r)].append(
                r["mv"]
            )
    out = {}
    for key, lo, hi in [
        ("through_three", 0, 3),
        ("four", 4, 4),
        ("five_plus", 5, np.inf),
    ]:
        gaps = [
            np.mean(cell["U"]) - np.mean(cell["G"])
            for (pt, *_), cell in cells.items()
            if lo <= pt[0] <= hi and len(cell) == 2
        ]
        out[key] = {"cells": len(gaps), "gap": float(np.mean(gaps)) if gaps else None}
    return out


def frequencies(rows):
    result = {"overlap": overlap(rows), "matched": matched(rows)}
    for c in COLORS:
        group = [r for r in rows if color(r) == c]
        high = [r["mv"] for r in group if r["pt"][0] >= 5]
        result[c] = {
            **count_stats(group),
            "mean_at_five_plus": float(np.mean(high)) if high else None,
            "by_power": {
                str(power): dict(
                    Counter(str(r["mv"]) for r in group if r["pt"][0] == power)
                )
                for power in sorted({r["pt"][0] for r in group})
            },
            "by_mana": {
                str(m): count_stats([r for r in group if r["mv"] == m])
                for m in sorted({r["mv"] for r in group})
            },
        }
    return result


def prices(rows, knot):
    """Unconstrained per-color slopes and direct differences between blue and green."""
    p, t = np.array([r["pt"] for r in rows]).T
    colors = np.array([color(r) for r in rows])
    columns = {}
    support = {}
    for c in COLORS:
        keep = colors == c
        tail = keep & (p > knot)
        support[c] = {
            "cards": int(tail.sum()),
            "sets": len({r["set"] for r, ok in zip(rows, tail, strict=True) if ok}),
        }
        columns[c, "base"] = keep
        columns[c, "power"] = keep * (p - 3)
        columns[c, "toughness"] = keep * (t - 3)
        if tail.any():
            columns[c, "extra"] = keep * np.maximum(p - knot, 0)
    columns["all", "toughness"] = np.maximum(t - 3, 0)
    estimate, sets = adjusted_contrasts(rows, np.column_stack(list(columns.values())))
    unit = dict(zip(columns, np.eye(len(columns)), strict=True))
    vectors = {}
    for c in COLORS:
        base = unit[c, "base"]
        low = unit[c, "power"]
        tough = unit[c, "toughness"]
        vectors[c] = {"through": low, "toughness_to_three": tough, "body_3_3": base}
        if (c, "extra") in unit:
            extra = unit[c, "extra"]
            vectors[c].update(above=low + extra, change=extra)
        for n in (4, 5):
            if n <= knot or (c, "extra") in unit:
                vectors[c][f"body_{n}_{n}"] = (
                    base
                    + (n - 3) * (low + tough + unit["all", "toughness"])
                    + max(n - knot, 0) * unit.get((c, "extra"), 0)
                )
    vectors["U_minus_G"] = {
        k: v - vectors["G"][k] for k, v in vectors["U"].items() if k in vectors["G"]
    }
    return {
        "cards": len(rows),
        "sets": sets,
        "support": support,
        **{
            c: {k: estimate(v) for k, v in block.items()}
            for c, block in vectors.items()
        },
    }


def descriptive(rows):
    recent = [r for r in rows if mono(r) and r["year"] >= 2020]
    older = [r for r in rows if mono(r) and 2010 <= r["year"] < 2020]
    # Check leverage among the few blue cards beyond five power.
    blue_omit = {
        r["name"]: prices([x for x in recent if x is not r], 4)["U"]["above"]
        for r in recent
        if color(r) == "U" and r["pt"][0] > 5
    }
    return {
        "omit_blue": blue_omit,
        "recent": frequencies(recent),
        "2010s": frequencies(older),
        "prices": {
            "four": prices(recent, 4),
            "five": prices(recent, 5),
            "three": prices(recent, 3),
            "2010s": prices(older, 4),
            "ordinary": prices([r for r in recent if not r["flex"]], 4),
            "through_five": prices([r for r in recent if r["pt"][0] <= 5], 4),
            "trimmed": prices([r for r in recent if r["pt"] != (12, 8)], 4),
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    source, rows = load(args.catalog)
    result = {"source": source, **descriptive(rows), "forecasts": forecasts(rows)}
    args.out.write_text(
        json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n"
    )
