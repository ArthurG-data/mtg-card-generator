"""Validate the frozen color budget against identical generated drafts and printed cards."""

import argparse
import json
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from generation.color_budget import ColorBudget
from generation.validators import validate_generated_set
from models.budget_curve import RARITIES
from models.color_bodies import (
    HALF_LIFE,
    MIN_DESIGNS,
    BodyAvailability,
    body_weights,
    training_rows,
)
from models.mana_layers import COLOR_POWER, forecast
from models.starting_size import counters
from models.vanilla_budget import mana
from scripts import audit_generator_budget as sets
from scripts.audit_mana_layers import paired_interval
from scripts.audit_rules_gap import Capture

FIRST = 201
SEEDS = range(FIRST, FIRST + 40)
YEAR = 2024
METHODS = ("default", "frozen", "current")


def color(pips):
    distinct = set(pips)
    if not distinct:
        return "C"
    return pips[0] if len(distinct) == 1 else "multi"


def starting(card):
    pair = counters(card["oracle_text"]).on_entry(
        int(card["power"]), int(card["toughness"])
    )
    if pair is None:
        raise ValueError("Nonviable starting body")
    return pair


def generate_batch(seeds):
    capture = Capture()
    _, checks, _ = sets.generate(seeds, builders={"current": capture})
    if checks.get("current_valid") != len(seeds):
        raise ValueError(checks)
    builders = {"frozen": ColorBudget(YEAR), "current": ColorBudget()}
    records = []
    for seed, (raw, draw_seed) in zip(seeds, capture.frames, strict=True):
        frames = {"default": raw}
        for name, builder in builders.items():
            made = builder.apply(
                raw.assign(_stat_trace=[{} for _ in raw.index]), draw_seed, trace=True
            )
            check = validate_generated_set(made, require_synthesis=True)
            if not check.is_valid:
                raise ValueError((name, seed, check.errors))
            fixed = raw.columns.difference(["power", "toughness", "stats"])
            if not made[fixed].equals(raw[fixed]):
                raise ValueError("Unpaired draft")
            frames[name] = made
        for idx, card in raw.iterrows():
            if (
                card["rarity_name"] not in RARITIES
                or "Creature" not in card["type_line"]
            ):
                continue
            cost = mana(card["mana_cost"] or "")
            if not cost or not cost[0]:
                raise ValueError("Unsupported cost in the comparison")
            mv, pips = cost
            row = {
                "seed": seed,
                "mv": mv,
                "color": color(pips),
                "rarity": card["rarity_name"],
            }
            for name, frame in frames.items():
                row[name] = starting(frame.loc[idx])
                if name != "default":
                    trace = frame.at[idx, "_stat_trace"]
                    row[name + "_status"] = trace.get("kept_because", "built")
                    if (
                        "starting_body" in trace
                        and tuple(trace["starting_body"]) != row[name]
                    ):
                        raise ValueError("Unreconciled counters")
            result = builders["frozen"]._prepare(card)
            if not isinstance(result, str):
                query, legal, delta = result
                if len(legal) < len(
                    builders["frozen"].availability.pooled[row["rarity"]]
                ):
                    row["constraint"] = {
                        "query": query,
                        "legal": list(legal),
                        "delta": delta,
                    }
            records.append(row)
        print("Validated seed", seed, flush=True)
    return records


def generate(workers):
    batches = [list(SEEDS)[i : i + 4] for i in range(0, len(SEEDS), 4)]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        return [row for batch in pool.map(generate_batch, batches) for row in batch]


def normalize(weights):
    total = sum(weights.values())
    if total <= 0:
        raise ValueError("No body has positive weight")
    return {pt: v / total for pt, v in weights.items() if v > 0}


def tail(dist):
    return sum(w for (p, _), w in dist.items() if p >= 5)


def replay_batch(test, year=YEAR):
    """Change only the comparison distribution. Reuse the same mana likelihoods."""
    train = [r for r in training_rows() if r["year"] < year]
    prior = BodyAvailability(train, year)
    relaxed = BodyAvailability(train, year)
    counts = Counter(r["pt"] for r in train)
    for r in train:
        if counts[r["pt"]] < MIN_DESIGNS:
            weight = 2 ** ((r["year"] - year) / HALF_LIFE)
            relaxed.pooled[r["rarity"]][r["pt"]] += weight
            relaxed.by_color[r["rarity"], frozenset(r["pips"])][r["pt"]] += weight
    inputs = [dict(r, pt=pt) for r in test for pt in relaxed.pooled[r["rarity"]]]
    predictions = forecast(COLOR_POWER, train, inputs)
    rows = []
    i = 0
    for r in test:
        pool = prior.pooled[r["rarity"]]
        local = prior.probabilities(r["pips"], r["rarity"])
        any_count = relaxed.probabilities(r["pips"], r["rarity"])
        end = i + len(any_count)
        prices = [
            dict(zip(any_count, layer, strict=True))
            for layer in predictions[:, i:end, r["mv"] - 1]
        ]
        i = end

        def priced(dist, stage=2, prices=prices):
            return normalize({pt: w * prices[stage][pt] for pt, w in dist.items()})

        pt = r["pt"]
        row = {
            "color": color(r["pips"]),
            "mv": r["mv"],
            "rarity": r["rarity"],
            "set": r["set"],
            "pt": pt,
            "support": pt in local,
            "relaxed_support": pt in any_count,
            "actual": int(pt[0] >= 5),
            "prior": tail(local),
            "vanilla": tail(priced(local, 0)),
            "keywords": tail(priced(local, 1)),
            "relaxed": tail(priced(any_count)),
        }
        for k, dist in [("pooled", priced(pool)), ("color_price", priced(local))]:
            row[k] = tail(dist)
            row[k + "_brier"] = (
                1 - 2 * dist.get(pt, 0) + sum(v * v for v in dist.values())
            )
            row[k + "_sse"] = sum(
                (sum(w * pair[j] for pair, w in dist.items()) - pt[j]) ** 2
                for j in range(2)
            )
            if k == "color_price":
                row["positive"] = pt in dist
        rows.append(row)
    return rows


def replay(workers):
    test = [r for r in training_rows() if r["year"] >= YEAR]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        return [
            r
            for part in pool.map(
                replay_batch, [test[i : i + 245] for i in range(0, len(test), 245)]
            )
            for r in part
        ]


def grouped(rows, key):
    groups = defaultdict(list)
    for r in rows:
        groups[key(r)].append(r)
    return groups


def cell(r):
    return (r["color"], min(6, r["mv"]), r["rarity"])


def distribution(counts):
    n = sum(counts.values())
    return {
        "power": sum(pt[0] * v for pt, v in counts.items()) / n,
        "toughness": sum(pt[1] * v for pt, v in counts.items()) / n,
        "five_plus": tail(counts) / n,
    }


def compare(real, samples, minimum=sets.MIN_PRINTED, *, methods=METHODS):
    """Average within-cell TV, using generated exposure for both sides."""
    reference = grouped(real, cell)
    hist = {k: Counter() for k in ("printed", *methods)}
    tv = Counter()
    brier = Counter()
    n = 0
    matched = 0
    for group, rows in grouped(samples, cell).items():
        target = reference[group]
        if len(target) < minimum:
            continue
        matched += 1
        n += len(rows)
        goal = Counter(tuple(r["pt"]) for r in target)
        for pt, count in goal.items():
            hist["printed"][pt] += count * len(rows) / len(target)
        for method in methods:
            counts = Counter(tuple(r[method]) for r in rows)
            hist[method].update(counts)
            # Score the simulated joint distribution against a printed draw.
            # This complements TV when the printed distribution is sparse.
            brier[method] += len(rows) + sum(
                v * v / len(rows) - 2 * v * goal[pt] / len(target)
                for pt, v in counts.items()
            )
            tv[method] += (
                sum(
                    abs(counts[pt] - goal[pt] * len(rows) / len(target))
                    for pt in counts.keys() | goal.keys()
                )
                / 2
            )
    result = {"cards": len(samples), "matched": n, "cells": matched}
    if n:
        result["printed"] = distribution(hist["printed"])
        for method in methods:
            result[method] = dict(
                distribution(hist[method]), tv=tv[method] / n, brier=brier[method] / n
            )
    return result


def uncertainty(real, samples, draws=1000, *, methods=METHODS):
    """Resample whole sets, sharing both resamples across all methods."""
    rng = np.random.default_rng(21)
    reference = grouped(real, cell)
    cells = sorted(set(reference) & {cell(r) for r in samples})
    ids = {k: i for i, k in enumerate(cells)}
    bodies = sorted(
        {tuple(r["pt"]) for r in real} | {tuple(r[m]) for r in samples for m in methods}
    )
    pairs = {pt: i for i, pt in enumerate(bodies)}

    def counts(rows, key, methods):
        groups = grouped(rows, lambda r: r[key])
        array = np.zeros((len(groups), len(methods), len(cells), len(pairs)))
        for i, batch in enumerate(groups.values()):
            for r in batch:
                if cell(r) in ids:
                    for j, m in enumerate(methods):
                        array[i, j, ids[cell(r)], pairs[tuple(r[m])]] += 1
        repeats = rng.multinomial(
            len(groups), np.full(len(groups), 1 / len(groups)), draws
        )
        return array, repeats

    a, x = counts(real, "set", ["pt"])
    b, y = counts(samples, "seed", methods)

    def block(array, weights):
        return (weights @ array.reshape(len(array), -1)).reshape(
            len(weights), *array.shape[1:]
        )

    values = []
    for start in range(0, draws, 25):
        ref = block(a, x[start : start + 25])
        made = block(b, y[start : start + 25])
        size = ref.sum(-1, keepdims=True)
        keep = size >= sets.MIN_PRINTED
        total = made.sum(-1, keepdims=True)
        error = abs(made - total * ref / np.maximum(1, size))
        tv = (error * keep).sum((2, 3)) / (2 * (total * keep).sum((2, 3)))
        values.extend(tv[:, 1:] - tv[:, :1])
    return {
        name: np.quantile(np.array(values)[:, i], [0.05, 0.95]).tolist()
        for i, name in enumerate(methods[1:])
    }


def history(rows):

    def summary(batch):
        out = {
            "cards": len(batch),
            "unsupported": sum(not r["support"] for r in batch),
            "absent": sum(not r["relaxed_support"] for r in batch),
            "zero_price": sum(r["support"] and not r["positive"] for r in batch),
        }
        for k in (
            "actual",
            "prior",
            "pooled",
            "vanilla",
            "keywords",
            "color_price",
            "relaxed",
            "pooled_brier",
            "color_price_brier",
            "pooled_sse",
            "color_price_sse",
        ):
            out[k] = sum(r[k] for r in batch) / len(batch)
        return out

    def breakdown(batch):
        return {
            k: {
                name: summary(g)
                for name, g in grouped(batch, lambda r, k=k: r[k]).items()
            }
            for k in ("mv", "set", "rarity")
        }

    black = [r for r in rows if r["color"] == "B"]
    return {
        "all": summary(rows),
        "color": {
            c: summary(batch)
            for c, batch in grouped(rows, lambda r: r["color"]).items()
        },
        "black": breakdown(black),
        "excluded": [
            {
                k: r[k]
                for k in (
                    "color",
                    "pt",
                    "set",
                    "mv",
                    "rarity",
                    "support",
                    "relaxed_support",
                )
            }
            for r in rows
            if not r["positive"]
        ],
        "brier_change_90": paired_interval(
            [r["set"] for r in rows],
            np.array([r["color_price_brier"] - r["pooled_brier"] for r in rows]),
        ),
    }


def filter_batch(batch):
    builder = ColorBudget(YEAR)
    requests = []
    for r in batch:
        q = r["constraint"]["query"]
        requests.append((q, builder.availability.probabilities(q["pips"], q["rarity"])))
    result = []
    for r, dist in zip(batch, body_weights(builder.train, requests), strict=True):
        legal = {tuple(pt) for pt in r["constraint"]["legal"]}
        before = {pt: d["probability"] for pt, d in dist.items()}
        after = {pt: w for pt, w in before.items() if pt in legal}
        if not after:
            raise ValueError("Empty filtered distribution")
        result.append((1 - sum(after.values()), tail(normalize(after)) - tail(before)))
    return result


def restrictions(samples, workers):
    changed = [r for r in samples if "constraint" in r]
    batches = [changed[i : i + 100] for i in range(0, len(changed), 100)]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        effects = [e for batch in pool.map(filter_batch, batches) for e in batch]

    def summarize(c):
        sub = [
            e
            for r, e in zip(changed, effects, strict=True)
            if c is None or r["color"] == c
        ]
        n = sum(c is None or r["color"] == c for r in samples)
        return {
            "cards": n,
            "restricted": len(sub),
            "removed": sum(e[0] for e in sub) / n,
            "five_plus_change": sum(e[1] for e in sub) / n,
        }

    return {
        "all": summarize(None),
        "black": summarize("B"),
        "entry": sum(bool(r["constraint"]["delta"]) for r in changed),
    }


def stage_check(rows):
    """Check calibration and binary Brier scores at the five-power threshold."""
    target = [r for r in rows if r["mv"] in (5, 6)]

    def summary(batch):
        actual = np.array([r["actual"] for r in batch])
        stats = {"cards": len(batch), "observed": int(actual.sum())}
        for key in ("vanilla", "keywords", "color_price"):
            expected = np.array([r[key] for r in batch])
            stats[key] = {
                "expected": float(expected.sum()),
                "brier": float(np.mean((expected - actual) ** 2)),
            }
        stats["rate_gap_90"] = paired_interval(
            [r["set"] for r in batch],
            np.array([r["color_price"] - r["actual"] for r in batch]),
        )
        return stats

    return {
        "all": summary(target),
        "black": summary([r for r in target if r["color"] == "B"]),
        "others": summary([r for r in target if r["color"] != "B"]),
    }


def earlier_check():
    test = [
        r for r in training_rows() if 2020 <= r["year"] < YEAR and r["mv"] in (5, 6)
    ]
    return replay_batch(test, 2020)


def report(real, samples, effects, earlier):
    def split(key):
        return {label: compare(real, rs) for label, rs in grouped(samples, key).items()}

    seed_results = split(lambda r: r["seed"])
    seen = {cell(r) for r in samples}
    result = {
        "sets": len(seed_results),
        "matched_printed": sum(
            len(rs)
            for k, rs in grouped(real, cell).items()
            if k in seen and len(rs) >= sets.MIN_PRINTED
        ),
        "size": sets.SIZE,
        "first": min(seed_results),
        "last": max(seed_results),
        "replay": history(real),
        "five_six_mana": {"2020": stage_check(earlier), "2024": stage_check(real)},
        "outcomes": {
            m: dict(Counter(r[m + "_status"] for r in samples)) for m in METHODS[1:]
        },
        "filters": effects,
        "overall": compare(real, samples),
        "sensitivity": {n: compare(real, samples, n) for n in [1, 10, 15]},
        "black_at_five_six": compare(
            [r for r in real if r["color"] == "B" and r["mv"] in (5, 6)],
            [r for r in samples if r["color"] == "B" and r["mv"] in (5, 6)],
            1,
        ),
        "tv_difference_90": uncertainty(real, samples),
        "batches": split(lambda r: FIRST + 10 * ((r["seed"] - FIRST) // 10)),
        "by_color": split(lambda r: r["color"]),
        "by_mana": split(lambda r: min(r["mv"], 6)),
        "by_rarity": split(lambda r: r["rarity"]),
        "per_seed_better": {
            m: sum(s[m]["tv"] < s["default"]["tv"] for s in seed_results.values())
            for m in METHODS[1:]
        },
        "raw_mix": {
            m: distribution(
                Counter(
                    tuple(r["pt" if m == "printed" else m])
                    for r in (real if m == "printed" else samples)
                )
            )
            for m in ("printed", *METHODS)
        },
    }
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    real = replay(args.workers)
    samples = generate(args.workers)
    effects = restrictions(samples, args.workers)
    results = report(real, samples, effects, earlier_check())
    args.out.write_text(
        json.dumps(results, indent=2, sort_keys=True, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    main()
