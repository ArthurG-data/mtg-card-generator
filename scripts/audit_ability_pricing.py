"""Isolate the third pricing layer with frozen body, keyword and availability fits."""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from models.color_bodies import BodyAvailability, training_rows
from models.mana_layers import (
    COLOR_POWER,
    SUPPORT,
    ability_text,
    example,
    forecast,
    score,
)
from models.mechanics import normalize
from models.rules_core import DICE, REMINDER, TIMINGS, keyword_line
from scripts.audit_mana_layers import FOLDS, paired_interval
from scripts.audit_vanilla import development_sample
from scripts.frozen_prices import check

SHARES = np.arange(5) / 4


def paragraphs(text):
    """Count non-keyword paragraphs, keeping mode and dice lines with their parent."""
    remaining = ability_text(text)
    count = 0
    for raw in REMINDER.sub("", normalize(remaining)).splitlines():
        line = " ".join(raw.split())
        if (
            line
            and not line.startswith("•")
            and not DICE.match(line)
            and keyword_line(line) is None
        ):
            count += 1
    return count


def annotated(path):
    _, cards = development_sample(path)
    rows = training_rows()
    items = ((r, card) for product, card in cards if (r := example(product, card)))
    for row, (raw, card) in zip(rows, items, strict=True):
        if any(raw[k] != v for k, v in row.items()):
            raise ValueError("Catalogue differs from frozen training features")
        row["paragraphs"] = paragraphs(card["text"])
    return rows


def mix(previous, full):
    return previous + SHARES[:, None] * (full - previous)


def measure(row, forward, prior, likelihood):
    """Use the cost only for scoring or indexing after forecasting all candidates."""
    price = mix(*forward)
    w = mix(*likelihood) * np.array(list(prior.values()))
    if np.any(w.sum(axis=1) <= 0):
        raise ValueError("Empty distribution")
    weights = w / w.sum(axis=1, keepdims=True)
    pts = np.array(list(prior))
    truth = np.all(pts == row["pt"], axis=1)
    return {
        "increment": float((forward[1] - forward[0]) @ SUPPORT),
        "bias": price @ SUPPORT - row["mv"],
        "rps": score(price, np.full(len(price), row["mv"]))[:, 0],
        "brier": 1 - 2 * (weights @ truth) + (weights**2).sum(axis=1),
        "five": weights @ (pts[:, 0] >= 5),
    }


def batch(args):
    year, test = args
    train = [r for r in training_rows() if r["year"] < year]
    model = BodyAvailability(train, year)
    priors = [model.probabilities(r["pips"], r["rarity"]) for r in test]
    candidates = [
        dict(row, pt=pt)
        for row, prior in zip(test, priors, strict=True)
        for pt in prior
    ]
    forecasts = forecast(COLOR_POWER, train, test + candidates)
    results = []
    start = len(test)
    for i, (row, prior) in enumerate(zip(test, priors, strict=True)):
        end = start + len(prior)
        likelihood = forecasts[1:, start:end, row["mv"] - 1]
        results.append(measure(row, forecasts[1:, i], prior, likelihood))
        start = end
    return forecasts[:2, : len(test)], results


def evaluate(rows, workers):
    results = {}
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for a, b in FOLDS[1:]:
            test = [r for r in rows if a <= r["year"] < b]
            jobs = [(a, test[i : i + 140]) for i in range(0, len(test), 140)]
            runs = list(pool.map(batch, jobs))
            output = [v for _, rs in runs for v in rs]
            results[a] = (np.concatenate([p for p, _ in runs], axis=1), output)
            print(a, len(output), flush=True)
    return results


def select(brier, rps):
    """Select only on the earlier period. The last entry is the current model."""
    return min(
        (i for i, v in enumerate(rps) if v <= rps[-1]), key=lambda i: (brier[i], -i)
    )


def comparison(groups, scores, alternative):
    change = alternative - scores
    return {
        "current": float(scores.mean()),
        "change": float(change.mean()),
        "change_90": paired_interval(groups, change),
    }


def by_timing(rows, metrics, groups):
    """Compare a single readable timing/effect pair with the frozen keyword quote."""
    timings = {"always", "activated", *(name for name, _, _ in TIMINGS)}
    samples = {}
    for i, r in enumerate(rows):
        facts = r["facts"]
        if (
            r["paragraphs"] != 1
            or "unread" in facts
            or any(k.startswith("keyword: ") for k in facts)
        ):
            continue
        effects = [k for k in facts if k.partition(": ")[0] in timings and ": " in k]
        if len(effects) != 1:
            continue
        name = effects[0].partition(": ")[0]
        samples.setdefault(name, []).append(i)
    result = {}
    for name, ids in samples.items():
        if len(ids) < 10:
            continue
        error = metrics["bias"][ids, -1]
        result[name] = {
            "cards": len(ids),
            "added_mana": float(metrics["increment"][ids].mean()),
            "printed_minus_keywords": float(-metrics["bias"][ids, 0].mean()),
            "bias": float(error.mean()),
            "bias_90": paired_interval(groups[ids], error),
        }
    return result


def summarize(rows, runs):
    report = {"shares": SHARES.tolist()}
    for year, end in FOLDS[1:]:
        prices, results = runs[year]
        check(year, prices)
        test = [r for r in rows if year <= r["year"] < end]
        if len(results) != len(test):
            raise ValueError("Incomplete replay")
        metrics = {k: np.array([r[k] for r in results]) for k in results[0]}
        groups = np.array([r["set"] for r in test])
        count = np.array([r["paragraphs"] for r in test])
        kw = np.array([bool(r["keys"]) for r in test])
        actual = np.array([r["pt"][0] >= 5 for r in test])
        mv = np.array([r["mv"] for r in test])
        high = np.isin(mv, [5, 6])
        black = np.array([set(r["pips"]) == {"B"} for r in test])
        multiple = count >= 2
        if year == 2020:
            chosen = select(
                *(metrics[k][multiple].mean(axis=0) for k in ("brier", "rps"))
            )
            report["selected_share"] = float(SHARES[chosen])
        # Follow-up prompted by the single-paragraph grid. Never discount
        # pre-existing keyword prices. Change the final distribution only.
        one = count == 1
        followup = np.where(one, 3, 4)
        common = np.array([r["rarity"] == "common" for r in test])
        common_only = np.where(one & common, 3, 4)
        first = np.arange(len(test))
        unread = np.array(["unread" in r["facts"] for r in test])
        mechanic = np.array(
            [any(k.startswith("keyword: ") for k in r["facts"]) for r in test]
        )
        sections = {}
        for label, mask in [
            ("none", count == 0),
            ("one", count == 1),
            ("multiple", multiple),
        ]:
            sections[label] = {
                "cards": int(mask.sum()),
                "added_mana": float(metrics["increment"][mask].mean()),
                **{
                    k: metrics[k][mask].mean(axis=0).tolist()
                    for k in ("bias", "rps", "brier")
                },
            }
        changes = {}
        for name, mask in [
            ("all", np.ones(len(test), dtype=bool)),
            ("multiple", multiple),
            ("one", count == 1),
            ("multiple_keyword", multiple & kw),
            ("multiple_plain", multiple & ~kw),
            ("one_keyword", (count == 1) & kw),
            ("one_plain", (count == 1) & ~kw),
            ("one_read", one & ~unread),
            ("one_unread", one & unread),
            ("one_no_keywords", one & ~kw & ~mechanic),
            ("low", mv <= 3),
            ("five_six", high),
            ("five_six_black", high & black),
            ("common", common),
            ("uncommon", ~common),
            ("one_common", one & common),
            ("one_uncommon", one & ~common),
            *((c, np.array([set(r["pips"]) == {c} for r in test])) for c in "WUBRG"),
        ]:
            result = {
                "cards": int(mask.sum()),
                "single_paragraphs": int((mask & one).sum()),
                "added_mana": float(metrics["increment"][mask].mean()),
                "bias": float(metrics["bias"][mask, -1].mean()),
            }
            for k in ("brier", "rps"):
                result[k] = comparison(
                    groups[mask],
                    metrics[k][mask, -1],
                    metrics[k][first, followup][mask],
                )
            changes[name] = result
        tails = {}
        for color, mask in [("black", black), ("others", ~black)]:
            tails[color] = {}
            for name, subset in [
                ("none", count == 0),
                ("one", count == 1),
                ("multiple", multiple),
                ("all", count >= 0),
            ]:
                use = mask & high & subset
                values = metrics["five"][use]
                tails[color][name] = {
                    "cards": int(use.sum()),
                    "observed": int(actual[use].sum()),
                    "expected": values.sum(axis=0).tolist(),
                    "single_followup": float(
                        metrics["five"][first, followup][use].sum()
                    ),
                    "common_only": float(
                        metrics["five"][first, common_only][use].sum()
                    ),
                    "selected": float(
                        np.where(multiple[use], values[:, chosen], values[:, -1]).sum()
                    ),
                }
        report[str(year)] = {
            "pricing": sections,
            "by_timing": by_timing(test, metrics, groups),
            "single_followup": changes,
            "common_only": {
                k: comparison(groups, metrics[k][:, -1], metrics[k][first, common_only])
                for k in ("brier", "rps")
            },
            "multiple_check": {
                k: {
                    name: comparison(
                        groups[multiple],
                        metrics[k][multiple, -1],
                        metrics[k][multiple, idx],
                    )
                    for name, idx in [("selected", chosen), ("three_quarters", 3)]
                }
                for k in ("brier", "rps")
            },
            "five_six_mana": tails,
        }
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    rows = annotated(args.catalog)
    report = summarize(rows, evaluate(rows, args.workers))
    args.out.write_text(
        json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n"
    )
