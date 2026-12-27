"""Compare five cost distributions on the same later creatures in parallel."""

import argparse
import json
import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np

from models.mana_layers import (
    METHODS,
    STAGES,
    SUPPORT,
    example,
    forecast,
    matched,
    score,
)
from scripts.audit_vanilla import development_sample

FOLDS = ((2010, 2020), (2020, 2024), (2024, 2026))


def probes():
    rows = []
    for pips in ("U", "W", "UU"):
        for text in (
            "Flying\nWhen this creature enters, draw a card.",
            "Flying\nWhen this creature enters, create a 1/1 blue Illusion creature token.",
            "Flying\nWhenever this creature attacks, put a +1/+1 counter on this creature.",
        ):
            row = example(
                {"release": "2024-01-01", "family": "expansion"},
                {
                    "code": "probe",
                    "name": text,
                    "cost": "".join("{" + c + "}" for c in pips),
                    "mv": len(pips),
                    "kw": ["Flying"],
                    "text": text,
                    "front": ["Creature"],
                    "layout": "normal",
                    "reprint": False,
                    "supers": [],
                    "rarity": "common",
                    "power": 2,
                    "toughness": 2,
                },
            )
            rows.append(row)
    rows.append({**rows[0], "pt": (3, 2)})
    return rows


def run_method(method, rows, **options):
    predictions = []
    examples = []
    for start, stop in FOLDS:
        train = [r for r in rows if r["year"] < start]
        test = [r for r in rows if start <= r["year"] < stop]
        probes_here = probes() if start == 2024 else []
        values = forecast(method, train, test + probes_here, **options)
        if (
            not np.isfinite(values).all()
            or values.min() < -1e-10
            or not np.allclose(values.sum(axis=2), 1)
        ):
            raise ValueError(f"Invalid probabilities from {method}")
        predictions.append(values[:, : len(test)])
        for i, r in enumerate(probes_here, start=len(test)):
            examples.append(
                {
                    "pips": r["pips"],
                    "pt": r["pt"],
                    "text": r["name"],
                    "means": (values[:, i] @ SUPPORT).tolist(),
                    "probabilities": values[:, i].tolist(),
                }
            )
    return np.concatenate(predictions, axis=1), examples


def metrics(scores):
    return dict(zip(("rps", "mae", "bias"), scores.mean(axis=0).tolist(), strict=True))


def paired_interval(groups, difference):
    """Paired 90% range from resampling sets with all their cards."""
    _, ids = np.unique(groups, return_inverse=True)
    sums = np.bincount(ids, weights=difference)
    sizes = np.bincount(ids)
    rng = np.random.default_rng(21)
    draws = rng.integers(len(sums), size=(2000, len(sums)))
    gaps = sums[draws].sum(axis=1) / sizes[draws].sum(axis=1)
    return np.quantile(gaps, [0.05, 0.95]).tolist()


def comparison(rows, results):
    years = np.array([r["year"] for r in rows])
    labels = np.array([r["mv"] for r in rows])
    sets = np.array([r["set"] for r in rows])
    tier = np.array([r["stage"] for r in rows])
    scores = {
        name: np.stack([score(p, labels) for p in values])
        for name, (values, _) in results.items()
    }
    periods = {
        "all": years >= 2010,
        **{str(a): (years >= a) & (years < b) for a, b in FOLDS},
    }
    slices = {"all": tier >= 0, **{name: tier == i for i, name in enumerate(STAGES)}}
    out = {}
    for period, active in periods.items():
        out[period] = {}
        for group, mask in slices.items():
            use = active & mask
            if not use.any():
                continue
            cell = {"cards": int(use.sum()), "sets": len(set(sets[use])), "models": {}}
            best = min(scores, key=lambda k: scores[k][-1, use, 0].mean())
            cell["best"] = best
            for method, s in scores.items():
                summary = {stage: metrics(s[i, use]) for i, stage in enumerate(STAGES)}
                if period == "all":
                    summary["excess_over_best_90"] = paired_interval(
                        sets[use], s[-1, use, 0] - scores[best][-1, use, 0]
                    )
                    summary["added_keyword_change_90"] = paired_interval(
                        sets[use], s[1, use, 0] - s[0, use, 0]
                    )
                    summary["added_rules_change_90"] = paired_interval(
                        sets[use], s[-1, use, 0] - s[1, use, 0]
                    )
                cell["models"][method] = summary
            out[period][group] = cell
    return out


def observations(rows):
    bodies = defaultdict(Counter)
    for r in rows:
        if r["stage"] == 0 and r["rarity"] == "common" and len(r["pips"]) == 1:
            bodies["/".join(map(str, r["pt"]))][r["mv"]] += 1
    ladder = [
        {key: r[key] for key in ("set", "name", "year", "package", "mv")}
        for r in rows
        if (r["pt"], r["pips"], r["rarity"], r["frame"], r["family"])
        == ((3, 2), "U", "common", "Creature", "expansion")
        and r["package"] in ("vanilla", "flying", "draw+flying")
    ]
    return {
        "common_one_pip": dict(bodies),
        "keywords": matched(rows),
        "added_draw": matched(rows, add_draw=True),
        "blue_3_2": ladder,
    }


def study(catalog, workers=5):
    base, cards = development_sample(catalog)
    rows = [r for p, c in cards if (r := example(p, c))]
    if any(not 1 <= r["mv"] <= SUPPORT[-1] for r in rows):
        raise ValueError("Extend the score support")
    test = [r for a, b in FOLDS for r in rows if a <= r["year"] < b]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        jobs = {method: pool.submit(run_method, method, rows) for method in METHODS}
        results = {method: job.result() for method, job in jobs.items()}
    out = {
        "source": base["source"],
        "training": {
            str(a): dict(Counter(STAGES[r["stage"]] for r in rows if r["year"] < a))
            for a, _ in FOLDS
        },
        "observations": observations([r for r in rows if r["year"] < 2024]),
        "comparison": comparison(test, results),
        "probes": {k: examples for k, (_, examples) in results.items()},
    }
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=5)
    args = parser.parse_args()
    args.out.write_text(
        json.dumps(
            study(args.catalog, args.workers), allow_nan=False, indent=2, sort_keys=True
        )
        + "\n"
    )
