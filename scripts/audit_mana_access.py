"""Distinguish observed body prices from the chance of making land drops."""

import argparse
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import cache
from math import comb
from pathlib import Path

import numpy as np

from models.component_audit import development_cards
from models.limited_atlas import load_atlas, training_pool
from models.mana_layers import MANA_BASELINE, SUPPORT, example, forecast, score
from scripts.audit_mana_layers import FOLDS, metrics, paired_interval, run_method
from scripts.audit_mana_stats import (
    COLORS,
    adjusted_contrasts,
    check_baseline,
    evaluation_sample,
)
from scripts.audit_vanilla import development_sample
from scripts.validate_mana_blend import EXPANSIONS, check_split

ROOT = Path(__file__).resolve().parents[1]
FLAGS = ("double", "split", "keyword", "entry", "payment")


@cache
def access(turn, first, second, lands=17):
    """Exact sufficient sources given a spell in the first 6 + turn cards."""
    if first + second > turn or turn > lands:
        return 0.0
    a, b = (lands + 1) // 2, lands // 2
    draws = turn + 5
    ways = sum(
        comb(a, i) * comb(b, j) * comb(39 - lands, draws - i - j)
        for i in range(first, a + 1)
        for j in range(second, b + 1)
        if turn <= i + j <= draws
    )
    return ways / comb(39, draws)


def characteristics(rows):
    return np.array(
        [
            [
                len(r["pips"]) == 2 and len(set(r["pips"])) == 1,
                len(set(r["pips"])) == 2,
                bool(r["keys"]),
                any(k.startswith("enters: ") for k in r["facts"]),
                "pay mana" in r["facts"],
            ]
            for r in rows
        ],
        dtype=float,
    )


def slopes(rows, knot=8):
    """Price a balanced stat point and estimate conditional slope differences."""
    p, t = np.asarray([r["pt"] for r in rows]).T
    size = p + t
    x = size - knot
    flags = characteristics(rows)
    # Omit white as reference. Split two colors equally. The shared controls
    # include pip count and the pay-mana fact. Add split, keyword and entry intercepts.
    colors = np.array(
        [[r["pips"].count(c) / len(r["pips"]) for c in COLORS[1:]] for r in rows]
    )
    effects = np.column_stack((colors, flags))
    centered = effects - effects.mean(axis=0)
    design = np.column_stack(
        (
            np.ones(len(x)),
            x,
            np.maximum(x, 0),
            (p - t) / 2,
            centered * x[:, None],
            colors,
            flags[:, 1:4],
        )
    )
    contrast, sets = adjusted_contrasts(rows, design)
    basis = np.eye(design.shape[1])
    base, change, shape = basis[1:4]
    prices = {}
    for label, v in [
        ("below", base),
        ("above", base + change),
        ("change", change),
        ("power_minus_toughness", shape),
    ]:
        prices[label] = contrast(v)
    for j, name in enumerate(FLAGS):
        prices[name] = {
            "cards": int(flags[:, j].sum()),
            "above": int(flags[size > knot, j].sum()),
            **contrast(basis[4 + colors.shape[1] + j]),
        }
    return {
        "cards": len(rows),
        "sets": sets,
        "above_knot": int((size > knot).sum()),
        **prices,
    }


def predictors(rows, dist):
    """Use probabilities, never the query's true generic cost, for readiness."""
    mean = dist @ SUPPORT
    size = np.array([sum(r["pt"]) for r in rows])
    flags = characteristics(rows)
    basic = np.column_stack(
        (
            np.ones(len(rows)),
            mean,
            np.maximum(mean - 4, 0),
            np.maximum(mean - 6, 0),
            size,
            flags,
        )
    )
    body = np.column_stack(
        (
            basic,
            np.maximum(size - 8, 0),
            np.maximum(size - 10, 0),
            flags * (size - 6)[:, None],
        )
    )
    ready = np.array(
        [
            [access(int(t), a, b) for t in SUPPORT]
            for a, b in ((0, 0), (1, 0), (2, 0), (1, 1))
        ]
    )
    needed = 1 + flags[:, 0].astype(int) + 2 * flags[:, 1].astype(int)
    lands = np.column_stack((body, dist @ ready[0]))
    sources = np.column_stack((lands, (dist * ready[needed]).sum(axis=1)))
    return {
        "mean": basic[:, :2],
        "basic": basic,
        "size": body[:, : basic.shape[1] + 2],
        "body": body,
        "lands": lands,
        "sources": sources,
    }


def adjust(dist, x, years, actual, low):
    """Fit an out-of-sample mean error correction, then shift all probability mass."""
    result = dist.copy()
    mean = dist @ SUPPORT
    for start, stop in FOLDS[1:]:
        train = years < start
        test = (years >= start) & (years < stop)
        if not test.any():
            continue
        # Standardize using earlier rows only and leave the intercept unpenalized.
        z = x[:, 1:]
        sd = z[train].std(axis=0)
        z = (z - z[train].mean(axis=0)) / np.where(sd > 0, sd, 1)
        err = actual[train] - mean[train]
        beta = np.linalg.solve(
            z[train].T @ z[train] + np.eye(z.shape[1]), z[train].T @ (err - err.mean())
        )
        delta = err.mean() + z[test] @ beta
        target = np.clip(SUPPORT + delta[:, None], low[test, None], SUPPORT[-1]) - 1
        left = target.astype(int)
        fraction = target - left
        shifted = np.zeros_like(dist[test], dtype=float)
        idx = np.arange(len(shifted))[:, None]
        np.add.at(shifted, (idx, left), dist[test] * (1 - fraction))
        np.add.at(
            shifted,
            (idx, np.minimum(left + 1, len(SUPPORT) - 1)),
            dist[test] * fraction,
        )
        result[test] = shifted
    return result


def opened_examples(catalog, split):
    """Reuse only the three opened expansion sets, never the final seven."""
    pool = training_pool(load_atlas())
    check_split(split, pool)
    cards = development_cards(
        pool,
        json.loads(catalog.read_bytes()),
        {"development": list(EXPANSIONS)},
        Counter(),
    )
    return [r for p, c in cards if (r := example(p, c))]


def compare(rows, workers, later=()):
    y, sets, _, groups = evaluation_sample(rows)
    test = [r for a, b in FOLDS for r in rows if a <= r["year"] < b]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        jobs = {
            k: pool.submit(run_method, m, rows)
            for k, m in [("locked", MANA_BASELINE), ("neighbors", "neighbors")]
        }
        pred = {k: j.result()[0][-1] for k, j in jobs.items()}
    ref = score(pred["locked"], y)
    saved = json.loads((ROOT / "data/mana_baseline_v1.json").read_bytes())
    check_baseline(
        {k: {"cards": int(m.sum()), **metrics(ref[m])} for k, m in groups.items()},
        saved["scores"],
    )
    if later:
        if {r["set"] for r in later} != set(EXPANSIONS) or {r["name"] for r in rows} & {
            r["name"] for r in later
        }:
            raise ValueError("Unexpected or overlapping evaluation designs")
        queries = [{k: v for k, v in r.items() if k != "mv"} for r in later]
        for key, model in [("locked", MANA_BASELINE), ("neighbors", "neighbors")]:
            pred[key] = np.vstack([pred[key], forecast(model, rows, queries)[-1]])
        y = np.concatenate([y, [r["mv"] for r in later]])
        sets = np.concatenate([sets, [r["set"] for r in later]])
        test.extend(later)
    keep = np.array([len(r["pips"]) in (1, 2) for r in test])
    y, sets = y[keep], sets[keep]
    test = [r for r, m in zip(test, keep, strict=True) if m]
    years = np.array([r["year"] for r in test])
    low = np.array([len(r["pips"]) for r in test])
    size = np.array([sum(r["pt"]) for r in test])
    pred = {k: v[keep] for k, v in pred.items()}
    for k, x in predictors(test, pred["locked"]).items():
        pred[k] = adjust(pred["locked"], x, years, y, low)
    for k, x in predictors(test, pred["neighbors"]).items():
        if k in ("basic", "body", "sources"):
            pred["neighbors_" + k] = adjust(pred["neighbors"], x, years, y, low)
    scored = {k: score(v, y) for k, v in pred.items()}
    result = {}
    opened = np.isin(sets, EXPANSIONS)
    recent = (years >= 2020) & ~opened
    samples = {
        "2020": (years >= 2020) & (years < 2024),
        "2024": (years >= 2024) & ~opened,
        "recent": recent,
        "recent_above_ten": recent & (size > 10),
        "recent_through_ten": recent & (size <= 10),
    }
    if later:
        samples["opened"] = opened
        samples.update({k: sets == k for k in EXPANSIONS})
    for name, mask in samples.items():
        out = {"cards": int(mask.sum()), "sets": len(set(sets[mask]))}
        for k, v in scored.items():
            out[k] = metrics(v[mask])
        for k, reference in [
            ("body", "basic"),
            ("size", "basic"),
            ("body", "size"),
            ("body", "neighbors_body"),
            ("neighbors_body", "neighbors"),
            ("neighbors_sources", "neighbors_body"),
            ("lands", "body"),
            ("sources", "lands"),
            ("sources", "body"),
            ("sources", "neighbors"),
            ("body", "neighbors"),
            ("body", "locked"),
        ]:
            diff = scored[k][mask, 0] - scored[reference][mask, 0]
            out[k + "_minus_" + reference] = {
                "rps": float(diff.mean()),
                "range_90": paired_interval(sets[mask], diff)
                if out["sets"] > 1
                else None,
            }
        result[name] = out
    return result


def study(catalog, workers, opened=False):
    base, cards = development_sample(catalog)
    rows = [r for p, c in cards if (r := example(p, c))]
    selected = [r for r in rows if len(r["pips"]) in (1, 2)]
    recent = [r for r in selected if r["year"] >= 2020]
    prices = {
        "recent": slopes(recent),
        "2010s": slopes([r for r in selected if 2010 <= r["year"] < 2020]),
        "knot_ten": slopes(recent, 10),
        "through_thirteen": slopes([r for r in recent if sum(r["pt"]) <= 13]),
        "no_discount_or_cycling": slopes(
            [
                r
                for r in recent
                if not {"cheaper", "keyword: cycling"} & r["facts"].keys()
            ]
        ),
    }
    availability = {
        str(n): {
            str(turn): {
                name: access(turn, a, b, n)
                for name, a, b in [
                    ("land", 0, 0),
                    ("single", 1, 0),
                    ("double", 2, 0),
                    ("split", 1, 1),
                ]
            }
            for turn in range(1, 10)
        }
        for n in (16, 17, 18)
    }
    return {
        "source": base["source"],
        "model": MANA_BASELINE,
        "availability": availability,
        "slopes": prices,
        "scores": compare(
            rows, workers, opened_examples(catalog, base["split"]) if opened else ()
        ),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument(
        "--opened",
        action="store_true",
        help="Include EOE, SPM and TLA as separate checks",
    )
    args = parser.parse_args()
    args.out.write_text(
        json.dumps(
            study(args.catalog, args.workers, args.opened),
            indent=2,
            sort_keys=True,
            allow_nan=False,
        )
        + "\n"
    )
