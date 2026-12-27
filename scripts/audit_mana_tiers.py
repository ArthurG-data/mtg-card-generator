"""Compare smooth mana curves with per-slot starting bodies and effect counts."""

import argparse
import json
from pathlib import Path

import numpy as np
from sklearn.feature_extraction import DictVectorizer

from models.mana_layers import example
from scripts.audit_mana_access import opened_examples
from scripts.audit_mana_layers import paired_interval
from scripts.audit_mana_stats import controls, fit_contrasts
from scripts.audit_vanilla import development_sample

OUTCOMES = ("body", "breadth", "adjusted")


def breadth(r):
    """Count each recognized effect once, ignoring amounts and timing metadata."""
    effects = {key.split(" / ", 1)[1] for key in r["facts"] if " / " in key}
    keywords = set(r["keys"]) | {
        k.removeprefix("keyword: ") for k in r["facts"] if k.startswith("keyword: ")
    }
    return len(effects) + len(keywords)


def outcome(rows, name):
    if name in ("body", "adjusted"):
        return np.array([sum(r["pt"]) for r in rows])
    if name == "breadth":
        return np.array([breadth(r) for r in rows])
    if name == "without_cycling":
        return np.array(
            [breadth(r) - int("keyword: cycling" in r["facts"]) for r in rows]
        )
    raise ValueError(name)


def context(r, name, by_set):
    if name == "adjusted":
        terms = controls(r, by_set)
    else:
        terms = {
            "pips": str(len(r["pips"])),
            "frame": r["frame"],
            "rarity": r["rarity"],
        }
        key = "set" if by_set else "family"
        terms[key] = r[key]
    colors = set(r["pips"]) or {"C"}
    for c in sorted(colors):
        terms["color " + c] = 1 / len(colors)
    if not by_set:
        terms["year"] = (r["year"] - 2010) / 10
        terms["year by cost"] = terms["year"] * (r["mv"] - 4)
    return terms


def contrasts():
    one = np.eye(7)
    gains = np.diff(one, axis=0)
    return {
        **{str(i + 1): v for i, v in enumerate(one)},
        "four_to_five": gains[3],
        "five_to_six": gains[4],
        "six_to_seven": gains[5],
        "midpoint": one[5] - (one[4] + one[6]) / 2,
        "excess_gain": gains[4] - (gains[3] + gains[5]) / 2,
    }


def profile(rows, name):
    slots = np.eye(7)[[r["mv"] - 1 for r in rows]]
    contrast, _ = fit_contrasts(
        rows, slots, outcome(rows, name), (context(r, name, True) for r in rows)
    )
    return {k: contrast(v) for k, v in contrasts().items()}


def shapes(rows):
    m = np.array([r["mv"] for r in rows])
    x = m - 4
    quad = np.column_stack((np.ones(len(m)), x, x * x))
    return {
        "linear": quad[:, :2],
        "quadratic": quad,
        "cubic": np.column_stack((quad, x**3)),
        "six": np.column_stack((quad, m == 6)),
        "step": np.column_stack((quad, m >= 6)),
        "slots": np.eye(7)[m - 1],
    }


def forecast(train, test, name, before):
    """Ridge-shrink shared features only. Leave the mana curve unpenalized."""
    if any(r["year"] >= before for r in train):
        raise ValueError("Training rows must precede the cutoff")
    vec = DictVectorizer(sparse=False)
    z = vec.fit_transform(context(r, name, False) for r in train)
    query = vec.transform(context(r, name, False) for r in test)
    y = outcome(train, name)
    weight = 2.0 ** ((np.array([r["year"] for r in train]) - before) / 7)
    # Partial out the same context for every model via a single weighted ridge fit.
    zw = z.T * weight
    projector = np.linalg.solve(zw @ z + np.eye(z.shape[1]), zw)
    test_shapes = shapes(test)
    result = {}
    for model, x in shapes(train).items():
        residual = x - z @ (projector @ x)
        beta = np.linalg.solve((residual.T * weight) @ x, (residual.T * weight) @ y)
        gamma = projector @ (y - x @ beta)
        result[model] = test_shapes[model] @ beta + query @ gamma
    return result


def errors(train, test, before):
    sets = np.array([r["set"] for r in test])
    mana = np.array([r["mv"] for r in test])
    report = {}
    for name in (*OUTCOMES, "without_cycling"):
        pred = forecast(train, test, name, before)
        y = outcome(test, name)
        report[name] = {}
        for label, mask in [
            ("all", mana > 0),
            ("six", mana == 6),
            ("five_to_seven", mana >= 5),
        ]:
            diff = {k: v[mask] - y[mask] for k, v in pred.items()}
            result = {"cards": int(mask.sum()), "sets": len(set(sets[mask]))}
            for k, d in diff.items():
                result[k] = {
                    "mse": float(np.mean(d * d)),
                    "mae": float(np.mean(abs(d))),
                    "bias": float(d.mean()),
                }
                if k in ("slots", "six", "step", "cubic"):
                    for ref in ("quadratic", "cubic"):
                        if ref == k:
                            continue
                        delta = d * d - diff[ref] ** 2
                        result[k]["vs_" + ref] = {
                            "mse": float(delta.mean()),
                            "range_90": paired_interval(sets[mask], delta),
                        }
            report[name][label] = result
    return report


def describe(rows):
    return {
        "cards": len(rows),
        "sets": len({r["set"] for r in rows}),
        "counts": [sum(r["mv"] == i for r in rows) for i in range(1, 8)],
        "cycling_counts": [
            sum(r["mv"] == i and "keyword: cycling" in r["facts"] for r in rows)
            for i in range(1, 8)
        ],
        **{name: profile(rows, name) for name in (*OUTCOMES, "without_cycling")},
    }


def study(path, opened=False):
    base, cards = development_sample(path)
    rows = [r for p, c in cards if (r := example(p, c)) and 1 <= r["mv"] <= 7]
    recent = [r for r in rows if r["year"] >= 2020]
    shared = set.intersection(
        *({r["set"] for r in recent if r["mv"] == m} for m in (5, 6, 7))
    )
    profiles = {
        "recent": describe(recent),
        "2010s": describe([r for r in rows if 2010 <= r["year"] < 2020]),
        "without_12_8": describe([r for r in recent if r["pt"] != (12, 8)]),
        "single": describe([r for r in recent if len(r["pips"]) == 1]),
        "shared_sets": describe([r for r in recent if r["set"] in shared]),
        "no_discount_or_cycling": describe(
            [
                r
                for r in recent
                if not {"cheaper", "keyword: cycling"} & r["facts"].keys()
            ]
        ),
    }
    tests = {
        str(a): errors(
            [r for r in rows if r["year"] < a],
            [r for r in rows if a <= r["year"] < b],
            a,
        )
        for a, b in [(2020, 2024), (2024, 2026)]
    }
    if opened:
        later = [r for r in opened_examples(path, base["split"]) if 1 <= r["mv"] <= 7]
        if {r["name"] for r in rows} & {r["name"] for r in later}:
            raise ValueError("Repeated design in the later sets")
        tests["opened"] = errors(rows, later, 2026)
    return {"source": base["source"], "profiles": profiles, "tests": tests}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument(
        "--opened", action="store_true", help="Also evaluate EOE, SPM and TLA"
    )
    args = parser.parse_args()
    args.out.write_text(
        json.dumps(
            study(args.catalog, args.opened), indent=2, allow_nan=False, sort_keys=True
        )
        + "\n"
    )
