"""Compare shared and separate discounts for starting stats on later creatures."""

import argparse
import json
import re
from pathlib import Path

import numpy as np

from models.mana_layers import example
from scripts.audit_flex_cost import (
    OFFSETS,
    choose,
    matched,
    quotes,
    summarize,
)
from scripts.audit_flex_cost import prepare as ordinary
from scripts.audit_mana_flexibility import classify
from scripts.audit_mana_layers import paired_interval
from scripts.audit_mana_tiers import forecast
from scripts.audit_vanilla import development_sample

NAMED = ("convoke", "delve", "improvise", "emerge", "affinity")
MECHANISMS = (*NAMED, "battlefield", "graveyard", "event")


def mechanism(line):
    text = line.strip().lower()
    if text.split(" ", 1)[0] in NAMED:
        return text.split(" ", 1)[0]
    if not re.search(r"this spell costs \{[\dx]+\} less to cast", text):
        return None
    if "graveyard" in text:
        return "graveyard"
    if any(word in text for word in ("this turn", "bargained")):
        return "event"
    if any(word in text for word in ("control", "party", "devotion")):
        return "battlefield"
    raise ValueError(f"Unknown reduction condition: {line}")


def prepare(product, card):
    routes = classify(card["text"], card["mv"])
    if not routes["reduction"]:
        r = ordinary(product, card)
        return r if r and r["group"] == "control" else None
    if {"Cycling", "Assist"} & set(card["kw"]) or not (
        original := example(product, card)
    ):
        return None
    lines = card["text"].splitlines()
    reductions = [(i, m) for i, line in enumerate(lines) if (m := mechanism(line))]
    if len(reductions) != 1:
        raise ValueError(f"Review {card['name']} for reduction wording")
    i, group = reductions[0]
    removed = lines.pop(i)
    tags = {group, removed.partition("—")[0].strip().lower()}
    kw = [k for k in card["kw"] if k.lower() not in tags]
    cleaned = example(product, dict(card, text="\n".join(lines), kw=kw))
    if not cleaned or cleaned["pt"] != original["pt"]:
        raise ValueError("Unexpected change in starting body")
    return dict(cleaned, group=group)


def policies(past, groups, targets):
    """Minimize earlier squared loss, pooling five observations in the partial fit."""
    pooled = (past**2).mean(axis=0)
    shared = choose(past)
    separate, partial = {}, {}
    for label in set(targets):
        loss = (past[groups == label] ** 2).sum(axis=0)
        separate[label] = int(np.argmin(loss)) if (groups == label).any() else shared
        partial[label] = int(np.argmin(loss + 5 * pooled))
    return {
        "shared": [shared] * len(targets),
        "separate": [separate[g] for g in targets],
        "partial": [partial[g] for g in targets],
    }


def evaluate(errors, years, groups):
    """No same-period outcomes enter the choice for any of its cards."""
    choices = {"printed": [0] * len(years), "one": [1] * len(years)}
    for start, stop in ((2020, 2024), (2024, 2026)):
        past = years < start
        test = np.flatnonzero((years >= start) & (years < stop))
        if not len(test):
            continue
        for k, values in policies(errors[past], groups[past], groups[test]).items():
            out = choices.setdefault(k, [None] * len(years))
            for idx, value in zip(test, values, strict=True):
                out[idx] = value
    return choices


def extend(raw, costs):
    """For costs 8 and 9 use the last observed step in that card's own quotes."""
    result = raw.copy()
    for i, mv in enumerate(costs):
        n = mv - 7
        if n > 0:
            step = raw[i, n] - raw[i, n + 1]
            result[i, :n] = raw[i, n] + np.arange(n, 0, -1) * step
    return result


def replay(rows):
    trials = []
    predictions = {"quadratic": [], "slots": []}
    windows = [(y, y + 1) for y in range(2013, 2020)] + [(2020, 2024), (2024, 2026)]
    for start, stop in windows:
        train = [
            r
            for r in rows
            if r["year"] < start and r["group"] == "control" and r["mv"] <= 7
        ]
        test = [r for r in rows if start <= r["year"] < stop and 3 <= r["mv"] <= 9]
        queries = quotes(test)
        for q in queries:
            q["mv"] = min(7, q["mv"])
        pred = forecast(train, queries, "adjusted", start)
        for name, blocks in predictions.items():
            raw = pred[name].reshape(-1, len(OFFSETS))
            blocks.append(extend(raw, [r["mv"] for r in test]))
        trials.extend(test)
    actual = np.array([sum(r["pt"]) for r in trials])
    return trials, {k: np.vstack(v) - actual[:, None] for k, v in predictions.items()}


def scores(e, sets):
    out = {"cards": len(e), "sets": len(set(sets)), "offsets": summarize(e)}
    diff = e[:, 1] ** 2 - e[:, 0] ** 2
    out["one_minus_printed"] = float(diff.mean())
    out["one_improved"] = int((diff < 0).sum())
    out["one_worse"] = int((diff > 0).sum())
    if out["sets"] > 1:
        out["one_range_90"] = paired_interval(sets, diff)
    return out


def periods(years):
    return {
        "early": years < 2020,
        "recent": years >= 2020,
        "2020_23": (years >= 2020) & (years < 2024),
        "2024_25": years >= 2024,
    }


def report(rows, errors):
    years = np.array([r["year"] for r in rows])
    sets = np.array([r["set"] for r in rows])
    groups = np.array([r["group"] for r in rows])
    choices = evaluate(errors, years, groups)
    result = {}
    for period, mask in periods(years).items():
        part = {}
        masks = {g: mask & (groups == g) for g in MECHANISMS}
        masks["non_affinity"] = mask & (groups != "affinity")
        masks["all"] = mask
        for g, take in masks.items():
            if not take.any():
                continue
            entry = scores(errors[take], sets[take])
            if period != "early":
                models, loss = {}, {}
                for k, values in choices.items():
                    idx = np.array(values, dtype=object)[take].astype(int)
                    error = errors[take, idx]
                    loss[k] = error**2
                    diff = loss[k] - errors[take, 0] ** 2
                    models[k] = {
                        "offsets": sorted(set(idx.tolist())),
                        "mse": float(np.mean(error**2)),
                        "mae": float(np.mean(abs(error))),
                        "bias": float(error.mean()),
                        "vs_printed_90": paired_interval(sets[take], diff)
                        if entry["sets"] > 1
                        else None,
                    }
                entry["models"] = models
                if g in ("all", "non_affinity") and entry["sets"] > 1:
                    entry["vs_shared_90"] = {
                        k: paired_interval(sets[take], loss[k] - loss["shared"])
                        for k in ("separate", "partial")
                    }
                    entry["one_omit_set"] = {
                        s: float(
                            (loss["one"] - loss["printed"])[sets[take] != s].mean()
                        )
                        for s in sorted(set(sets[take]))
                    }
            part[g] = entry
        result[period] = part
    return result


def exploratory(rows, errors):
    """Post hoc checks kept separate from the preselected integer policies."""
    groups = np.array([r["group"] for r in rows])
    sets = np.array([r["set"] for r in rows])
    years = np.array([r["year"] for r in rows])
    mv = np.array([r["mv"] for r in rows])
    other = ~np.isin(groups, ["control", "affinity"])
    seven = (years >= 2020) & (mv == 7)
    ordinary = seven & (groups == "control")
    grave = seven & (groups == "graveyard")
    result = {
        "seven_controls": scores(errors[ordinary], sets[ordinary]),
        "seven_other_reductions": scores(
            errors[seven & other & ~grave], sets[seven & other & ~grave]
        ),
        "seven_match": matched([rows[i] for i in np.flatnonzero(ordinary | grave)]),
    }
    main = other & (mv >= 4) & (mv <= 7)
    midpoint = {}
    for period, period_mask in periods(years).items():
        take = main & period_mask
        e = errors[take, :2]
        mid = e.mean(axis=1)
        midpoint[period] = {
            "cards": len(e),
            "mse": float(np.mean(mid**2)),
            "mae": float(np.mean(abs(mid))),
            "bias": float(mid.mean()),
            "vs_printed_90": paired_interval(sets[take], mid**2 - e[:, 0] ** 2),
            "vs_one_90": paired_interval(sets[take], mid**2 - e[:, 1] ** 2),
        }
    return dict(result, midpoint=midpoint)


def study(path):
    base, cards = development_sample(path)
    rows = [
        r for p, c in cards if p["release"] >= "2010-01-01" and (r := prepare(p, c))
    ]
    test, errors = replay(rows)
    result = {"source": base["source"]}
    for model, e in errors.items():
        output = {}
        for label, low, high in [("main", 4, 7), ("expanded", 3, 9)]:
            mask = np.array(
                [low <= r["mv"] <= high and r["group"] != "control" for r in test]
            )
            output[label] = report(
                [r for r, m in zip(test, mask, strict=True) if m], e[mask]
            )
        output["controls"] = {}
        for name, low, high in [("main", 4, 7), ("high", 8, 9)]:
            m = np.array(
                [low <= r["mv"] <= high and r["group"] == "control" for r in test]
            )
            output["controls"][name] = scores(
                e[m], np.array([r["set"] for r in test])[m]
            )
        output["exploratory"] = exploratory(test, e)
        result[model] = output
    result["examples"] = [
        {
            "name": r["name"],
            "set": r["set"],
            "year": r["year"],
            "group": r["group"],
            "mv": r["mv"],
            "pt": r["pt"],
            "quadratic_errors": err.tolist(),
        }
        for r, err in zip(test, errors["quadratic"], strict=True)
        if r["group"] != "control"
    ]
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.write_text(
        json.dumps(study(args.catalog), indent=2, sort_keys=True, allow_nan=False)
        + "\n"
    )
