"""Offline comparison of diminishing power increments with linear toughness."""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy.special import ndtr, stdtr
from sklearn.feature_extraction import DictVectorizer

from models.mana_layers import (
    CUTS,
    MANA_BASELINE,
    SUPPORT,
    _location,
    _neighbors,
    example,
    features,
    score,
)
from scripts.audit_mana_layers import FOLDS, metrics, paired_interval, run_method
from scripts.audit_mana_stats import COLORS, check_baseline, evaluation_sample
from scripts.audit_recent_mana import summarize
from scripts.audit_vanilla import development_sample

ROOT = Path(__file__).resolve().parents[1]
SMOOTH = {"gentle": 6, "medium": 2, "strong": 0.5}
TAIL = {"after_two": (2, 2), "after_three": (3, 1)}
CANDIDATES = (*SMOOTH, *TAIL)
FOLLOW_UP = {"fixed_two": "after_two", "fixed_three": "after_three"}


def transform(power, curve):
    if curve == "locked":
        return power
    if curve in SMOOTH:
        scale = SMOOTH[curve]
        return 2 + 2 * np.log((scale + power) / (scale + 2)) / np.log(
            (scale + 3) / (scale + 1)
        )
    knot, scale = TAIL[curve]
    return min(power, knot) + scale * np.log1p(max(power - knot, 0) / scale)


def vanilla(row, curve):
    p, t = row["pt"]
    body = dict(row, pt=(transform(p, curve), t))
    return features(body, 0, "student", body="green_power")


def replay_fold(train, test, curve, *, query_knot=None):
    """Reuse the hybrid's estimators, isolating the transform to vanilla features."""
    shape = FOLLOW_UP.get(curve, curve)
    rows = train + test
    y = np.array([r["mv"] for r in train])
    low = np.array([max(1, len(r["pips"])) for r in rows])
    tier = np.array([r["stage"] for r in rows])
    location = np.zeros(len(rows))
    probs = np.zeros((len(rows), len(SUPPORT)))
    thresholds = CUTS + 0.5
    layers = []
    for i, method in enumerate(("student", "gaussian", "neighbors")):
        fit = np.flatnonzero(tier[: len(train)] == i)
        if i == 0:
            use = np.arange(len(rows))
            terms = [vanilla(r, shape) for r in rows]
            if query_knot is not None:
                if curve != "locked":
                    raise ValueError("Query-only discounts require the locked fit")
                for j, r in enumerate(test, start=len(train)):
                    p, t = r["pt"]
                    if p > query_knot:
                        power = query_knot + np.log1p(p - query_knot)
                        terms[j] = vanilla(dict(r, pt=(power, t)), shape)
        else:
            if i == 1:
                use = np.flatnonzero([bool(r["keys"]) for r in rows])
            else:
                use = np.flatnonzero(tier[len(train) :] == 2) + len(train)
                location = probs @ SUPPORT
            terms = [features(r, i, method) for r in rows]
        if len(use):
            vec = DictVectorizer(sparse=False)
            # Follow-up only: learn the original slopes, then discount extra
            # power identically for downstream training cards and test cards.
            if i == 0 and curve in FOLLOW_UP:
                x = vec.fit_transform(vanilla(rows[j], "locked") for j in fit)
            else:
                x = vec.fit_transform(terms[j] for j in fit)
            query = vec.transform(terms[j] for j in use)
            if i == 2:
                probs[use] = _neighbors(
                    x, y[fit], location[fit], query, location[use], low[use]
                )
            else:
                penalty = np.full(x.shape[1], (2.0, 5.0)[i])
                if i == 0:
                    penalty[vec.vocabulary_["base"]] = 0.01
                beta, _, scale = _location(
                    method, x, y[fit], low[fit], location[fit], penalty, thresholds, i
                )
                location[use] += query @ beta
                z = (thresholds - location[use, None]) / scale
                cdf = stdtr(4, z) if i == 0 else ndtr(z)
                cdf[CUTS < low[use, None]] = 0
                probs[use] = np.diff(cdf, axis=1, prepend=0.0, append=1.0)
        layers.append(probs[len(train) :].copy())
    return np.array(layers)


def replay(rows, curve):
    if curve == "neighbors":
        return run_method("neighbors", rows)[0]
    if curve == "bend_power":
        return run_method("hybrid", rows, body=curve)[0]
    outputs = []
    for a, b in FOLDS:
        train = [r for r in rows if r["year"] < a]
        test = [r for r in rows if a <= r["year"] < b]
        outputs.append(replay_fold(train, test, curve))
    values = np.concatenate(outputs, axis=1)
    if not np.allclose(values.sum(axis=2), 1) or values.min() < -1e-10:
        raise ValueError(f"Invalid probabilities for {curve}")
    return values


def probe(rows):
    train = [r for r in rows if r["year"] < 2024 and r["stage"] == 0]
    test = [
        {
            "pt": (p, 3),
            "year": 2024,
            "stage": 0,
            "keys": [],
            "facts": {},
            "words": 0,
            "rarity": "common",
            "frame": "Creature",
            "family": "expansion",
            "pips": color,
        }
        for color in COLORS
        for p in range(1, 8)
    ]
    out = {}
    for k in ("locked", *CANDIDATES, *FOLLOW_UP):
        means = replay_fold(train, test, k)[0] @ SUPPORT
        out[k] = {
            c: v.tolist() for c, v in zip(COLORS, means.reshape(-1, 7), strict=True)
        }
    return out


def select(results):
    return min(CANDIDATES, key=lambda k: results["2020"][k]["rps"])


def comparisons(layers, actual, sets, tier, groups, test):
    final = {k: v[-1] for k, v in layers.items()}
    p = np.array([r["pt"][0] for r in test])
    size = np.array([sum(r["pt"]) for r in test])
    masks = {str(a): groups[str(a)] for a, _ in FOLDS}
    masks["recent"] = groups["2020"] | groups["2024"]
    slices = {
        "zero": p == 0,
        "one_three": (p >= 1) & (p <= 3),
        "four_five": (p >= 4) & (p <= 5),
        "six_plus": p >= 6,
        "six_plus_no_12_8": (p >= 6) & np.array([r["pt"] != (12, 8) for r in test]),
        "one": p == 1,
        "two": p == 2,
        "three": p == 3,
        "at_most_ten": size <= 10,
        "above_ten": size > 10,
        "no_12_8": np.array([r["pt"] != (12, 8) for r in test]),
        "green": groups["G"],
        "other_mono": np.logical_or.reduce([groups[c] for c in "WUBR"]),
        "vanilla": tier == 0,
        "keyword": tier == 1,
        "other": tier == 2,
    }
    for period in ("2020", "2024", "recent"):
        for key, sub in slices.items():
            masks[period + "_" + key] = masks[period] & sub
    results = {
        name: summarize({k: v[m] for k, v in final.items()}, actual[m], sets[m])
        for name, m in masks.items()
        if m.any()
    }
    choice = select(results)
    checks = {}
    for period in ("2020", "2024", "recent"):
        use = masks[period]
        loss = (
            score(final[choice][use], actual[use])[:, 0]
            - score(final["locked"][use], actual[use])[:, 0]
        )
        checks[period] = {
            "omit_set": {
                s: float(loss[sets[use] != s].mean()) for s in sorted(set(sets[use]))
            },
            "by_layer": [],
        }
        for candidate, base in zip(layers[choice], layers["locked"], strict=True):
            change = (
                score(candidate[use], actual[use])[:, 0]
                - score(base[use], actual[use])[:, 0]
            )
            checks[period]["by_layer"].append(
                {
                    "change": float(change.mean()),
                    "range_90": paired_interval(sets[use], change),
                }
            )
    return {"choice": choice, "scores": results, "checks": checks}


def study(catalog, workers):
    base, cards = development_sample(catalog)
    saved = json.loads((ROOT / "data/mana_baseline_v1.json").read_bytes())
    if saved["model"] != MANA_BASELINE or saved["source"] != base["source"]:
        raise ValueError("Baseline model or catalogue changed")
    rows = [r for p, c in cards if (r := example(p, c))]
    actual, sets, tier, groups = evaluation_sample(rows)
    methods = ("locked", "neighbors", "bend_power", *CANDIDATES, *FOLLOW_UP)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        jobs = {k: pool.submit(replay, rows, k) for k in methods}
        layers = {k: job.result() for k, job in jobs.items()}
    original = run_method(MANA_BASELINE, rows)[0]
    np.testing.assert_allclose(layers["locked"], original, atol=1e-10, rtol=0)
    scored = score(original[-1], actual)
    check_baseline(
        {k: {"cards": int(m.sum()), **metrics(scored[m])} for k, m in groups.items()},
        saved["scores"],
    )
    test = [r for a, b in FOLDS for r in rows if a <= r["year"] < b]
    return {
        "source": base["source"],
        "model": MANA_BASELINE,
        "probes": probe(rows),
        **comparisons(layers, actual, sets, tier, groups, test),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=3)
    args = parser.parse_args()
    args.out.write_text(
        json.dumps(
            study(args.catalog, args.workers), indent=2, sort_keys=True, allow_nan=False
        )
        + "\n"
    )
