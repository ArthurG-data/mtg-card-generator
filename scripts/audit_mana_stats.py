"""Test the staged hybrid and distinguish color discounts from stat prices."""

import argparse
import json
import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np
from sklearn.feature_extraction import DictVectorizer

from models.mana_layers import MANA_BASELINE, STAGES, example, score
from scripts.audit_mana_layers import FOLDS, metrics, paired_interval, run_method
from scripts.audit_vanilla import development_sample

COLORS = "WUBRG"
TRIALS = {
    "neighbors": ("neighbors", {}),
    "hybrid": ("hybrid", {}),
    "equal": ("hybrid", {"body": "equal"}),
    "no_color": ("hybrid", {"body": "no_color"}),
    "green_power": (MANA_BASELINE, {}),
    "color": ("hybrid", {"body": "color"}),
    "no_year": ("hybrid", {"era": False}),
    "neighbors_no_year": ("neighbors", {"era": False}),
    "student": ("student", {}),
    "gaussian": ("gaussian", {}),
}


def evaluation_sample(rows):
    test = [r for a, b in FOLDS for r in rows if a <= r["year"] < b]
    years = np.array([r["year"] for r in test])
    actual = np.array([r["mv"] for r in test])
    sets = np.array([r["set"] for r in test])
    tier = np.array([r["stage"] for r in test])
    groups = {
        "all": years >= 2010,
        **{str(a): (years >= a) & (years < b) for a, b in FOLDS},
        **{k: tier == i for i, k in enumerate(STAGES)},
        **{c: np.array([set(r["pips"]) == {c} for r in test]) for c in COLORS},
    }
    return actual, sets, tier, groups


def evaluate(rows, workers):
    actual, sets, tier, groups = evaluation_sample(rows)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        jobs = {
            k: pool.submit(run_method, method, rows, **kw)
            for k, (method, kw) in TRIALS.items()
        }
        predictions = {k: job.result()[0][-1] for k, job in jobs.items()}
    # A separate hindsight check, keeping each specialist's own earlier layers.
    predictions["routed"] = np.stack(
        [predictions[k] for k in ("student", "gaussian", "neighbors")]
    )[tier, np.arange(len(tier))]
    scores = {k: score(p, actual) for k, p in predictions.items()}
    results = {}
    for group, mask in groups.items():
        summary = {
            "cards": int(mask.sum()),
            "scores": {k: metrics(s[mask]) for k, s in scores.items()},
        }
        deltas = {}
        for candidate, baseline in [
            ("hybrid", "neighbors"),
            ("routed", "neighbors"),
            ("hybrid", "equal"),
            ("color", "hybrid"),
            ("green_power", "hybrid"),
            ("green_power", "neighbors"),
            ("hybrid", "no_color"),
            ("hybrid", "no_year"),
            ("neighbors", "neighbors_no_year"),
        ]:
            delta = scores[candidate][mask] - scores[baseline][mask]
            deltas[candidate + " - " + baseline] = {
                **metrics(delta),
                "rps_90": paired_interval(sets[mask], delta[:, 0]),
            }
        results[group] = {**summary, "differences": deltas}
    return results


def mono(row):
    return len(set(row["pips"])) == 1


def direct(rows):
    """Exact vanilla comparisons. Each body, pip count and context gets a vote."""
    groups = defaultdict(list)
    for r in rows:
        if r["stage"] == 0 and mono(r):
            groups[
                r["pt"], len(r["pips"]), r["rarity"], r["frame"], r["family"]
            ].append(r)
    out = {}
    for window in (None, 5):
        gaps = []
        for cards in groups.values():
            comparisons = [
                g["mv"] - c["mv"]
                for g in cards
                if "G" in g["pips"]
                for c in cards
                if "G" not in c["pips"]
                and (window is None or abs(g["year"] - c["year"]) <= window)
            ]
            if comparisons:
                gaps.append(float(np.mean(comparisons)))
        out["all" if window is None else "near"] = {
            "groups": len(gaps),
            "mean": float(np.mean(gaps)) if gaps else None,
            "cheaper": sum(x < 0 for x in gaps),
            "equal": sum(x == 0 for x in gaps),
            "dearer": sum(x > 0 for x in gaps),
        }
    return out


def increments(rows):
    """Change just one stat by one on vanilla or identical single-keyword cards."""
    groups = defaultdict(list)
    for r in rows:
        if r["stage"] <= 1 and mono(r):
            key = tuple(r[k] for k in ("pips", "rarity", "frame", "family", "package"))
            groups[key, r["pt"]].append(r)
    values = defaultdict(list)
    for (key, (p, t)), base in groups.items():
        color = key[0][0]
        for axis, pt in (("power", (p + 1, t)), ("toughness", (p, t + 1))):
            larger = groups.get((key, pt), [])
            for label, limit in (("all", None), ("near", 5)):
                diffs = [
                    b["mv"] - a["mv"]
                    for a in base
                    for b in larger
                    if limit is None or abs(a["year"] - b["year"]) <= limit
                ]
                if diffs:
                    values[label, color, axis].append(float(np.mean(diffs)))
                    values[label, "pooled", axis].append(float(np.mean(diffs)))
    return {
        "/".join(k): {"groups": len(v), "mana": float(np.mean(v))}
        for k, v in values.items()
    }


def controls(r, by_set):
    """Adjustment variables for a descriptive fit, separate from the forecasts."""
    out = {
        "pips": str(len(r["pips"])),
        "frame": r["frame"],
        "rarity": r["rarity"],
        "tier": str(r["stage"]),
    }
    if by_set:
        out["set"] = r["set"]
    else:
        out["family"] = r["family"]
    for name in r["keys"]:
        out["keyword " + name] = 1
    for name, value in r["facts"].items():
        out["rule " + name] = np.sqrt(value)
    if "unread" in r["facts"]:
        out["unread words"] = np.log1p(r["words"])
    return out


def adjusted_contrasts(rows, body, *, by_set=True):
    """Fit a supplied body design after adjustment and cluster errors by set."""
    y = np.array([r["mv"] for r in rows])
    return fit_contrasts(rows, body, y, (controls(r, by_set) for r in rows))


def fit_contrasts(rows, body, y, covariates):
    """Project out nuisance terms and estimate contrasts clustered by set."""
    # Drop rare rule facts, but retain each set indicator and structural control.
    vec = DictVectorizer()
    z = vec.fit_transform(covariates)
    mask = [
        n >= 10 or not name.startswith(("keyword ", "rule "))
        for n, name in zip(z.getnnz(axis=0), vec.feature_names_, strict=True)
    ]
    z = z[:, mask].toarray()
    z -= z.mean(axis=0)
    # Project out controls. Centering leaves the common reference body estimable.
    projection = np.linalg.pinv(z, rcond=1e-10)
    x = body - z @ (projection @ body)
    target = y - z @ (projection @ y)
    if np.linalg.matrix_rank(x) < x.shape[1]:
        raise ValueError("Insufficient variation in body sizes by color")
    influence = np.linalg.pinv(x)
    beta = influence @ target
    _, ids = np.unique([r["set"] for r in rows], return_inverse=True)
    sums = np.zeros((ids.max() + 1, len(beta)))
    np.add.at(sums, ids, (influence * (target - x @ beta)).T)
    g = len(sums)
    variance = sums.T @ sums * g / (g - 1)

    def contrast(v):
        estimate = float(v @ beta)
        margin = 1.96 * np.sqrt(max(0, float(v @ variance @ v)))
        return {
            "estimate": estimate,
            "range_95": [estimate - margin, estimate + margin],
        }

    return contrast, g


def prices(rows, *, by_set=True, sizes=(2, 3)):
    """Color-specific local linear associations, with errors clustered by set."""
    colors = np.array([r["pips"][0] for r in rows])
    p, t = np.array([r["pt"] for r in rows]).T
    body = np.column_stack(
        [(colors == c) * v for c in COLORS for v in (1, p - 2, t - 2)]
    )
    if not by_set:
        body = np.column_stack((body, [(r["year"] - 2010) / 10 for r in rows]))
    contrast, g = adjusted_contrasts(rows, body, by_set=by_set)
    n_params = body.shape[1]
    result = {"cards": len(rows), "sets": g, "counts": dict(Counter(colors.tolist()))}
    for c in [*COLORS, "green_difference", "mean"]:
        weights = np.array([1 if c == color else 0 for color in COLORS], dtype=float)
        if c == "green_difference":
            weights = np.array([-0.25] * 4 + [1.0])
        elif c == "mean":
            weights[:] = 0.2
        base, power, toughness = [
            np.pad(np.kron(weights, direction), (0, int(not by_set)))
            for direction in np.eye(3)
        ]
        result[c] = {
            name: contrast(v)
            for name, v in {
                **{
                    f"body_{n}_{n}": base + (n - 2) * power + (n - 2) * toughness
                    for n in sizes
                },
                "power": power,
                "toughness": toughness,
                "swap": power - toughness,
            }.items()
        }
    if not by_set:
        result["per_decade"] = contrast(np.eye(n_params)[-1])
    return result


def check_baseline(actual, expected):
    if actual.keys() != expected.keys():
        raise ValueError("Baseline groups changed")
    for name, ref in expected.items():
        row = actual[name]
        if row["cards"] != ref["cards"] or any(
            not np.isclose(row[key], ref[key], atol=1e-6, rtol=0)
            for key in ("rps", "mae", "bias")
        ):
            raise ValueError(f"Baseline changed for {name}: {row} vs {ref}")


def replay_baseline(catalog):
    """Rebuild only the selected forecast against the original chronological tests."""
    saved = json.loads((ROOT / "data/mana_baseline_v1.json").read_bytes())
    base, cards = development_sample(catalog)
    if saved["model"] != MANA_BASELINE or saved["source"] != base["source"]:
        raise ValueError("Baseline model or catalogue changed")
    rows = [r for p, c in cards if (r := example(p, c))]
    actual, _, _, groups = evaluation_sample(rows)
    predictions, _ = run_method(MANA_BASELINE, rows)
    scores = score(predictions[-1], actual)
    results = {
        name: {"cards": int(mask.sum()), **metrics(scores[mask])}
        for name, mask in groups.items()
    }
    check_baseline(results, saved["scores"])
    return {"model": MANA_BASELINE, "source": base["source"], "scores": results}


def study(catalog, workers):
    base, cards = development_sample(catalog)
    rows = [r for p, c in cards if (r := example(p, c))]
    single = [r for r in rows if mono(r)]
    return {
        "source": base["source"],
        "forecast": evaluate(rows, workers),
        "matched": direct(rows),
        "increments": increments(rows),
        "prices": {
            "vanilla": prices([r for r in single if r["stage"] == 0], by_set=False),
            "simple": prices([r for r in single if r["stage"] <= 1], by_set=False),
            "all": prices(single),
            "year": prices(single, by_set=False),
            "one_pip": prices([r for r in single if len(r["pips"]) == 1]),
            "central": prices(
                [r for r in single if min(r["pt"]) >= 1 and max(r["pt"]) <= 4]
            ),
            "recent": prices([r for r in single if r["year"] >= 2020]),
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--out", type=Path)
    parser.add_argument(
        "--check-baseline",
        action="store_true",
        help="Replay green_power_v1 and check the saved scores",
    )
    args = parser.parse_args()
    if not args.check_baseline and args.out is None:
        parser.error("--out is required for a full study")
    report = (
        replay_baseline(args.catalog)
        if args.check_baseline
        else study(args.catalog, args.workers)
    )
    if args.out:
        args.out.write_text(
            json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n"
        )
    if args.check_baseline:
        print(f"{MANA_BASELINE} verified on {report['scores']['all']['cards']} cards")
