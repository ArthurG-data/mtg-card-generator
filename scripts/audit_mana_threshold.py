"""Test what one more mana buys below, across and above four mana."""

import argparse
import json
from pathlib import Path

import numpy as np
from sklearn.feature_extraction import DictVectorizer

from models.mana_layers import example
from scripts.audit_mana_flexibility import classify
from scripts.audit_mana_layers import paired_interval
from scripts.audit_mana_stats import fit_contrasts
from scripts.audit_mana_tiers import context, shapes
from scripts.audit_vanilla import development_sample


def gains():
    slots = np.eye(7)
    low = (slots[2] - slots[0]) / 2
    high = (slots[6] - slots[3]) / 3
    bridge = slots[3] - slots[2]
    return {
        "low": low,
        "bridge": bridge,
        "high": high,
        "change": high - low,
        "change_to_six": (slots[5] - slots[3]) / 2 - low,
        # The centered transition equals the average of its flanking gains
        # for a quadratic, even if mana has a rising marginal value.
        "excess_at_four": bridge - (slots[2] - slots[1] + slots[4] - slots[3]) / 2,
    }


def profile(rows, historical=False):
    counts = np.bincount([r["mv"] for r in rows], minlength=8)[1:]
    slots = np.eye(7)[[r["mv"] - 1 for r in rows]]
    terms = [context(r, "adjusted", not historical) for r in rows]
    if historical:
        for item in terms:
            del item["year by cost"]
    power, toughness = np.array([r["pt"] for r in rows]).T
    out = {
        "cards": len(rows),
        "sets": len({r["set"] for r in rows}),
        "counts": counts.tolist(),
    }
    for name, y in [
        ("power", power),
        ("toughness", toughness),
        ("total", power + toughness),
        ("difference", power - toughness),
    ]:
        estimate, _ = fit_contrasts(rows, slots, y, terms)
        out[name] = {k: estimate(v) for k, v in gains().items()}
        out[name]["slots"] = [estimate(v) for v in np.eye(7)]
    return out


def prices(rows, knot):
    """Direct mana per stat. Center green exposure for sample-average prices."""
    p, t = np.array([r["pt"] for r in rows]).T
    green = np.array(["G" in r["pips"] for r in rows], dtype=float)
    design = np.column_stack(
        (
            np.ones(len(rows)),
            p,
            t,
            np.maximum(p - knot, 0),
            np.maximum(t - knot, 0),
            p * (green - green.mean()),
        )
    )
    estimate, sets = fit_contrasts(
        rows,
        design,
        np.array([r["mv"] for r in rows]),
        (context(r, "adjusted", True) for r in rows),
    )
    _, power, tough, dp, dt, _ = np.eye(design.shape[1])
    out = {
        "cards": len(rows),
        "sets": sets,
        "knot": knot,
        "above_power": int((p > knot).sum()),
        "above_toughness": int((t > knot).sum()),
    }
    for name, low, change in [
        ("power", power, dp),
        ("toughness", tough, dt),
        ("difference", power - tough, dp - dt),
    ]:
        out[name] = {
            "low": estimate(low),
            "high": estimate(low + change),
            "change": estimate(change),
        }
    return out


def marginal_prices(rows, stat, exact=False):
    """Allow an independent mana price for each adjacent pair of stat levels."""
    data = [r for r in rows if 1 <= r["pt"][stat] <= 6]
    levels = np.array([r["pt"][stat] for r in data])
    basis = np.eye(6)
    terms = []
    green = np.mean(["G" in r["pips"] for r in data])
    for r in data:
        item = context(r, "adjusted", True)
        item["green power"] = (("G" in r["pips"]) - green) * r["pt"][0]
        other = r["pt"][1 - stat]
        if exact:
            item["match"] = str((other, r["pips"], r["rarity"], r["frame"]))
        else:
            item["other"] = str(other)
        terms.append(item)
    estimate, sets = fit_contrasts(
        data, basis[levels - 1], np.array([r["mv"] for r in data]), terms
    )
    steps = np.diff(basis, axis=0)
    return {
        "cards": len(data),
        "sets": sets,
        "counts": np.bincount(levels)[1:].tolist(),
        "steps": [estimate(step) for step in steps],
        "after_three": estimate(steps[2:4].mean(axis=0) - steps[:2].mean(axis=0)),
        "fourth_vs_third": estimate(steps[2] - steps[1]),
    }


def reference_cost(train, targets, before):
    """Estimate the cost of each design at three power, blind to its true cost."""
    if any(r["year"] >= before for r in train):
        raise ValueError("Training rows must precede the cutoff")

    def features(r, power):
        # The tier forecast's year-by-mana feature would disclose the outcome.
        terms = context(r, "adjusted", True)
        del terms["set"]
        terms.update(
            family=r["family"],
            year=(r["year"] - before) / 10,
            power=power,
            toughness=r["pt"][1],
            green_power=power * ("G" in r["pips"]),
            power_tail=max(power - 3, 0),
            toughness_tail=max(r["pt"][1] - 3, 0),
        )
        return terms

    vec = DictVectorizer(sparse=False)
    x = vec.fit_transform(features(r, r["pt"][0]) for r in train)
    z = vec.transform(features(r, 3) for r in targets)
    y = np.array([r["mv"] for r in train])
    weight = 2.0 ** ((np.array([r["year"] for r in train]) - before) / 7)
    center = np.average(x, axis=0, weights=weight)
    x -= center
    xw = x.T * weight
    beta = np.linalg.solve(xw @ x + np.eye(x.shape[1]), xw @ y)
    return np.average(y, weights=weight) + (z - center) @ beta


def conditional_prices(rows, reference, threshold):
    """Compare the same power steps on cheaper and dearer reference designs."""
    power = np.array([r["pt"][0] for r in rows])
    high = reference >= threshold
    cell = (power - 2) + 3 * high.astype(int)
    basis = np.eye(6)
    terms = []
    green = np.mean(["G" in r["pips"] for r in rows])
    for r in rows:
        item = context(r, "adjusted", True)
        item["toughness"] = str(r["pt"][1])
        item["green power"] = (("G" in r["pips"]) - green) * r["pt"][0]
        terms.append(item)
    estimate, sets = fit_contrasts(
        rows, basis[cell], np.array([r["mv"] for r in rows]), terms
    )
    out = {
        "sets": sets,
        "counts": np.bincount(cell, minlength=6).reshape(2, 3).tolist(),
    }
    for a, b in [(2, 3), (3, 4), (2, 4)]:
        low = (basis[b - 2] - basis[a - 2]) / (b - a)
        upper = (basis[b + 1] - basis[a + 1]) / (b - a)
        out[f"{a}_to_{b}"] = {
            "low": estimate(low),
            "high": estimate(upper),
            "change": estimate(upper - low),
        }
    return out


def same_power(rows):
    targets = [r for r in rows if r["year"] >= 2020 and 2 <= r["pt"][0] <= 4]
    train = [r for r in rows if r["year"] < 2020]
    reference = reference_cost(train, targets, 2020)
    return {str(k): conditional_prices(targets, reference, k) for k in (3.5, 4, 4.5)}


def curves(rows):
    mana = np.array([r["mv"] for r in rows])
    common = shapes(rows)
    linear = common["linear"]
    bend = {
        f"bend{k}": np.column_stack((linear, np.maximum(mana - k, 0)))
        for k in (3, 4, 5)
    }
    return {
        "linear": linear,
        "quadratic": common["quadratic"],
        "slots": common["slots"],
        **bend,
        "step4": np.column_stack((linear, mana >= 4)),
        "split4": np.column_stack((bend["bend4"], mana >= 4)),
    }


def predict(train, test, before):
    """Fit both stats jointly with the tier audit's identical context penalty."""
    if any(r["year"] >= before for r in train):
        raise ValueError("Training rows must precede the cutoff")
    vectorizer = DictVectorizer(sparse=False)
    z = vectorizer.fit_transform(context(r, "adjusted", False) for r in train)
    query = vectorizer.transform(context(r, "adjusted", False) for r in test)
    y = np.array([r["pt"] for r in train])
    weight = 2.0 ** ((np.array([r["year"] for r in train]) - before) / 7)
    zw = z.T * weight
    projector = np.linalg.solve(zw @ z + np.eye(z.shape[1]), zw)
    test_curves = curves(test)
    result = {}
    for name, x in curves(train).items():
        residual = (x - z @ (projector @ x)).T * weight
        beta = np.linalg.solve(residual @ x, residual @ y)
        result[name] = test_curves[name] @ beta + query @ (projector @ (y - x @ beta))
    return result


def backtest(rows, start, stop):
    train = [r for r in rows if r["year"] < start]
    test = [r for r in rows if start <= r["year"] < stop]
    sets = np.array([r["set"] for r in test])
    predictions = predict(train, test, start)
    actual = np.array([r["pt"] for r in test])
    out = {"cards": len(test), "sets": len(set(sets))}
    for name, v in [("power", [1, 0]), ("toughness", [0, 1]), ("total", [1, 1])]:
        errors = {k: (pred - actual) @ v for k, pred in predictions.items()}
        out[name] = {}
        for k, e in errors.items():
            change = e**2 - errors["quadratic"] ** 2
            out[name][k] = {
                "mse": float(np.mean(e**2)),
                "mae": float(np.mean(abs(e))),
                "vs_quadratic": float(change.mean()),
                "range_90": paired_interval(sets, change),
            }
    return out


def study(path):
    base, cards = development_sample(path)
    rows = []
    for product, card in cards:
        if r := example(product, card):
            r["flex"] = (
                classify(card["text"], r["mv"])["reduction"] or "Cycling" in card["kw"]
            )
            rows.append(r)
    capped = [r for r in rows if 1 <= r["mv"] <= 7]
    recent = [r for r in capped if r["year"] >= 2020]
    full = [r for r in rows if r["year"] >= 2020]
    samples = {
        "vanilla": [r for r in capped if r["stage"] == 0],
        "simple": [r for r in capped if r["stage"] <= 1],
        "2010s": [r for r in capped if 2010 <= r["year"] < 2020],
        "recent": recent,
        "no_12_8": [r for r in recent if r["pt"] != (12, 8)],
        "ordinary": [r for r in recent if not r["flex"]],
        "green": [r for r in recent if set(r["pips"]) == {"G"}],
        "other": [
            r for r in recent if len(set(r["pips"])) == 1 and "G" not in r["pips"]
        ],
    }
    return {
        "source": base["source"],
        "profiles": {
            k: profile(v, k in ("vanilla", "simple")) for k, v in samples.items()
        },
        "prices": {
            f"{name}_{k}": prices(data, k)
            for name, data in [
                ("recent", full),
                ("trimmed", [r for r in full if sum(r["pt"]) <= 13]),
            ]
            for k in (3, 4)
        },
        "same_power": same_power(rows),
        "follow_up": {
            k: {
                n: marginal_prices(data, i, k == "exact")
                for i, n in enumerate(("power", "toughness"))
            }
            for k, data in [
                ("recent", full),
                ("exact", full),
                ("ordinary", [r for r in full if not r["flex"]]),
                ("2010s", [r for r in rows if 2010 <= r["year"] < 2020]),
            ]
        },
        "backtests": {
            str(start): backtest(capped, start, stop)
            for start, stop in [(2020, 2024), (2024, 2026)]
        },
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
