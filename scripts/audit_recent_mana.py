"""Locate recent mana forecast errors and compare green bodies across eras."""

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np

from models.mana_layers import (
    CUTS,
    MANA_BASELINE,
    example,
    forecast,
    forecast_layers,
    score,
)
from scripts.audit_mana_layers import FOLDS, metrics, paired_interval
from scripts.audit_mana_stats import (
    COLORS,
    adjusted_contrasts,
    check_baseline,
    evaluation_sample,
    mono,
    prices,
)
from scripts.audit_vanilla import development_sample

METHODS = (
    "locked",
    "neighbors",
    "local_body",
    "local_body_green",
    "local_keyword",
    "recent_rules",
)


def split(rows, start, stop, window=None):
    """Keep scarce vanilla and simple keyword evidence even in the window trial."""
    train = [
        r
        for r in rows
        if r["year"] < start
        and (not window or r["stage"] != 2 or r["year"] >= start - window)
    ]
    return train, [r for r in rows if start <= r["year"] < stop]


def estimate(method, train, test):
    if method in ("locked", "recent_rules"):
        return forecast(MANA_BASELINE, train, test)
    if method == "neighbors":
        return forecast("neighbors", train, test)
    if method in ("local_body", "local_body_green"):
        return forecast_layers(
            ("neighbors", "gaussian", "neighbors"),
            train,
            test,
            body="green_power" if method == "local_body_green" else "split",
        )
    if method == "local_keyword":
        return forecast_layers(
            ("student", "neighbors", "neighbors"), train, test, body="green_power"
        )
    raise ValueError(method)


def replay(method, rows):
    forecasts = []
    for start, stop in FOLDS:
        train, test = split(
            rows, start, stop, window=10 if method == "recent_rules" else None
        )
        pred = estimate(method, train, test)
        if (
            not np.isfinite(pred).all()
            or pred.min() < -1e-10
            or not np.allclose(pred.sum(axis=2), 1)
        ):
            raise ValueError(f"Invalid probabilities from {method}")
        forecasts.append(pred)
    return np.concatenate(forecasts, axis=1)


def summarize(predictions, actual, sets):
    scored = {k: score(v, actual) for k, v in predictions.items()}
    out = {"cards": len(actual), "sets": len(set(sets))}
    for k, s in scored.items():
        out[k] = metrics(s)
        for ref in (
            ("locked", "neighbors", "blend")
            if k == "weighted"
            else ("locked", "neighbors")
        ):
            if k != ref:
                delta = s[:, 0] - scored[ref][:, 0]
                out[k]["vs_" + ref] = float(delta.mean())
                out[k]["vs_" + ref + "_90"] = paired_interval(sets, delta)
    return out


def weighted_blend(first, second, actual, pt, years):
    """Minimize ranked probability score on earlier forecast errors in each band."""
    weight = np.full(len(years), 0.5)
    saved = {}
    delta = (first - second).cumsum(axis=1)[:, :-1]
    error = (actual[:, None] <= CUTS) - second.cumsum(axis=1)[:, :-1]
    for start, stop in FOLDS:
        values = []
        for band in (pt <= 4, (pt > 4) & (pt < 8), pt >= 8):
            past = band & (years < start)
            denom = np.sum(delta[past] ** 2)
            alpha = (
                float(np.clip(np.sum(delta[past] * error[past]) / denom, 0, 1))
                if denom
                else 0.5
            )
            weight[band & (years >= start) & (years < stop)] = alpha
            values.append(alpha)
        saved[str(start)] = values
    return weight[:, None] * first + (1 - weight[:, None]) * second, saved


def exact_bodies(rows):
    """Estimate each square body separately. Other bodies help fit rule controls."""
    colors = np.array([r["pips"][0] for r in rows])
    p, t = np.array([r["pt"] for r in rows]).T
    exact = np.column_stack([(p == t) & (p == n) for n in (2, 3, 4)])
    remaining = ~exact.any(axis=1)
    design = np.column_stack((exact, remaining, remaining * p, remaining * t))
    body = np.column_stack([design * (colors == c)[:, None] for c in COLORS])
    contrast, _ = adjusted_contrasts(rows, body)
    result = {}
    for i, n in enumerate((2, 3, 4)):
        vector = np.kron([-0.25] * 4 + [1.0], np.eye(design.shape[1])[i])
        result[f"body_{n}_{n}"] = {
            "cards": int(exact[:, i].sum()),
            "green": int((exact[:, i] & (colors == "G")).sum()),
            **contrast(vector),
        }
    result["gap_change_2_to_4"] = contrast(
        np.kron([-0.25] * 4 + [1.0], np.array([-1, 0, 1, 0, 0, 0]))
    )
    return result


def diagnostic(rows):
    single = [r for r in rows if mono(r)]
    result = {}
    for name, start, stop in (
        ("before_2010", 0, 2010),
        ("2010s", 2010, 2020),
        ("since_2020", 2020, 2026),
    ):
        part = [r for r in single if start <= r["year"] < stop]
        result[name + "_exact"] = exact_bodies(part)
        for label, subset in [
            ("", part),
            ("_central", [r for r in part if min(r["pt"]) >= 1 and max(r["pt"]) <= 4]),
        ]:
            fit = prices(subset, sizes=(2, 3, 4))
            result[name + label] = {
                "cards": fit["cards"],
                "sets": fit["sets"],
                "green": fit["counts"]["G"],
                **fit["green_difference"],
            }
    return result


def study(catalog, workers):
    base, cards = development_sample(catalog)
    rows = [r for p, c in cards if (r := example(p, c))]
    actual, sets, _, groups = evaluation_sample(rows)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        jobs = {k: pool.submit(replay, k, rows) for k in METHODS}
        predictions = {k: job.result() for k, job in jobs.items()}
    saved = json.loads((ROOT / "data/mana_baseline_v1.json").read_bytes())
    if saved["model"] != MANA_BASELINE or saved["source"] != base["source"]:
        raise ValueError("Expected the locked catalogue and model")
    scores = score(predictions["locked"][-1], actual)
    check_baseline(
        {
            name: {"cards": int(m.sum()), **metrics(scores[m])}
            for name, m in groups.items()
        },
        saved["scores"],
    )
    test = [r for a, b in FOLDS for r in rows if a <= r["year"] < b]
    pt = np.array([sum(r["pt"]) for r in test])
    keys = np.array([bool(r["keys"]) for r in test])
    recent = groups["2020"] | groups["2024"]
    groups["recent"] = recent
    masks = {
        "large_8_to_10": (pt >= 8) & (pt <= 10),
        "largest": pt > 10,
        "small": pt <= 4,
        "medium": (pt > 4) & (pt < 8),
        "large": pt >= 8,
        "keywords": keys,
        "no_keywords": ~keys,
        "multicolor": np.array([len(set(r["pips"])) > 1 for r in test]),
        "colorless": np.array([not r["pips"] for r in test]),
        **{c: groups[c] for c in "WUBRG"},
    }
    groups.update({"recent_" + k: recent & v for k, v in masks.items()})
    final = {k: v[-1] for k, v in predictions.items()}
    final["blend"] = (final["locked"] + final["neighbors"]) / 2
    final["weighted"], weights = weighted_blend(
        final["locked"],
        final["neighbors"],
        actual,
        pt,
        np.array([r["year"] for r in test]),
    )
    forecasts = {
        name: summarize({k: v[m] for k, v in final.items()}, actual[m], sets[m])
        for name, m in groups.items()
    }
    stages = {
        group: {
            k: [
                metrics(score(v[groups[group]], actual[groups[group]]))
                for v in predictions[k]
            ]
            for k in METHODS
        }
        for group in ("recent", "recent_small", "recent_medium", "recent_large")
    }
    return {
        "source": base["source"],
        "model": MANA_BASELINE,
        "forecast": forecasts,
        "locked_weights": weights,
        "recent_stages": stages,
        "green_minus_others": diagnostic(rows),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    args.out.write_text(
        json.dumps(
            study(args.catalog, args.workers), indent=2, allow_nan=False, sort_keys=True
        )
        + "\n"
    )
