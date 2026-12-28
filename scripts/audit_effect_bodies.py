"""Test cost-blind starting body frequencies for five immediate effects."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from models.color_bodies import HALF_LIFE, BodyAvailability
from models.mana_layers import COLOR_POWER, forecast, frozen_prices
from scripts import audit_color_generation as audit
from scripts.audit_activation_sets import drafts, replay
from scripts.audit_effect_distributions import FAMILIES, catalogue, posterior
from scripts.audit_mana_layers import FOLDS, paired_interval
from scripts.effect_text import read_effect
from scripts.frozen_prices import check

METHODS = (
    "baseline",
    "pooled",
    "pair",
    "size",
    "shape",
    "power_only",
    "toughness_only",
)
SMOOTH = 3
SEEDS = range(361, 401)


def group(row):
    return frozenset(row["pips"]), row["rarity"]


def matched(rows, exact=False, *, keywords=False):
    """Descriptive comparisons. Controls have none of the five recognized effects."""

    def cell(r):
        color, rarity = group(r)
        key = (r["mv"], r["pips"] if exact else color, rarity)
        if keywords:
            return (*key, r["stage"], r["frame"], tuple(sorted(r["keys"])))
        return key

    def stats(r):
        p, t = r["pt"]
        return np.array([p, t, p >= 5], float)

    controls = defaultdict(list)
    for r in rows:
        if not r["effect"]:
            controls[cell(r)].append(stats(r))
    out = {}
    for name in ("all", *FAMILIES):
        targets = [r for r in rows if r["effect"] and name in ("all", r["effect"])]
        pairs = [
            (stats(r), np.mean(controls[cell(r)], axis=0))
            for r in targets
            if controls[cell(r)]
        ]
        if not pairs:
            continue
        actual, reference = np.mean(pairs, axis=0)
        out[name] = {
            "eligible": len(targets),
            "matched": len(pairs),
            "observed": actual.tolist(),
            "control": reference.tolist(),
            "difference": (actual - reference).tolist(),
        }
    return out


def bins(pt):
    p, t = pt
    return pt, p + t, p - t, p, t


class EffectPrior:
    """Smoothed observed/expected ratios. Price and test stats are never inputs."""

    def __init__(self, train, year):
        self.availability = BodyAvailability(train, year)
        self.rows = []
        self.observed = Counter()
        self.expected = Counter()
        self.excluded = 0
        for r in train:
            if not r["effect"] or r["year"] >= year:
                continue
            prior = self.availability.probabilities(r["pips"], r["rarity"])
            if r["pt"] not in prior:
                self.excluded += 1
                continue
            self.rows.append((r, prior))
            weight = 2 ** ((r["year"] - year) / HALF_LIFE)
            for i, b in enumerate(bins(r["pt"])):
                for label in (r["effect"], "pooled"):
                    self.observed[label, i, b] += weight
            for pt, prob in prior.items():
                for i, b in enumerate(bins(pt)):
                    for label in (r["effect"], "pooled"):
                        self.expected[label, i, b] += weight * prob
        self.year = year

    def ratio(self, label, i, b):
        key = label, i, b
        return (self.observed[key] + SMOOTH) / (self.expected[key] + SMOOTH)

    def factors(self, label, prior):
        weights = np.ones((len(METHODS), len(prior)))
        if label:
            for j, pt in enumerate(prior):
                weights[1, j] = self.ratio("pooled", 0, pt)
                for i, b in enumerate(bins(pt)):
                    weights[i + 2, j] = self.ratio(label, i, b)
        return weights


def brier(prob, truth):
    return 1 + (prob**2).sum(axis=-1) - 2 * (prob * truth).sum(axis=-1)


def historical(model, train, targets):
    priors = [model.availability.probabilities(r["pips"], r["rarity"]) for r in targets]
    queries = [
        dict(r, pt=pt) for r, prior in zip(targets, priors, strict=True) for pt in prior
    ]
    forecasts = forecast(COLOR_POWER, train, queries)[-1]
    records = []
    start = 0
    for r, prior in zip(targets, priors, strict=True):
        end = start + len(prior)
        likelihood = forecasts[start:end, r["mv"] - 1]
        start = end
        factors = model.factors(r["effect"], prior)
        raw = posterior(prior, factors)
        probs = posterior(prior, factors * likelihood)
        pts = np.array(list(prior))
        truth = np.all(pts == r["pt"], axis=1)
        records.append(
            {
                "row": r,
                "prior": prior,
                "truth": truth,
                "baseline": probs[0],
                "prior_brier": brier(raw, truth),
                "brier": brier(probs, truth),
                "five": probs @ (pts[:, 0] >= 5),
                "power": probs @ pts[:, 0],
                "toughness": probs @ pts[:, 1],
                "printed": probs @ truth,
            }
        )
    return records


def shuffled(model, records, draws=500):
    """Shuffle only earlier labels within color and rarity. Refit pair ratios in batches."""
    rng = np.random.default_rng(21)
    blocks = defaultdict(list)
    pairs = sorted(
        {pt for _, prior in model.rows for pt in prior}
        | {pt for r in records for pt in r["prior"]}
    )
    index = {p: i for i, p in enumerate(pairs)}
    labels = np.empty(len(model.rows), int)
    counts = np.zeros((len(labels), len(pairs)))
    expected = np.zeros_like(counts)
    for i, (r, prior) in enumerate(model.rows):
        labels[i] = FAMILIES.index(r["effect"])
        blocks[group(r)].append(i)
        weight = 2 ** ((r["year"] - model.year) / HALF_LIFE)
        counts[i, index[r["pt"]]] = weight
        for pt, p in prior.items():
            expected[i, index[pt]] = weight * p
    copies = np.tile(labels, (draws + 1, 1))
    for ids in blocks.values():
        copies[1:, ids] = rng.permuted(copies[1:, ids], axis=1)
    sums = np.zeros(draws + 1)
    for i, family in enumerate(FAMILIES):
        membership = (copies == i).astype(float)
        ratios = (membership @ counts + SMOOTH) / (membership @ expected + SMOOTH)
        for record in records:
            if record["row"]["effect"] == family:
                weights = (
                    record["baseline"] * ratios[:, [index[p] for p in record["prior"]]]
                )
                sums += brier(
                    weights / weights.sum(axis=1, keepdims=True), record["truth"]
                )
    scores = sums / len(records)
    np.testing.assert_allclose(scores[0], np.mean([r["brier"][2] for r in records]))
    return {
        "draws": draws,
        "movable": int(np.any(copies[1:] != labels, axis=0).sum()),
        "actual": float(scores[0]),
        "shuffled_mean": float(scores[1:].mean()),
        "range_90": np.quantile(scores[1:], [0.05, 0.95]).tolist(),
        "fraction_at_least_as_good": float(np.mean(scores[1:] <= scores[0] + 1e-12)),
    }


def summary(records):
    rows = [r["row"] for r in records]
    sets = np.array([r["set"] for r in rows])
    labels = np.array([r["effect"] for r in rows])
    black = np.array([set(r["pips"]) == {"B"} for r in rows])
    high = black & np.array([r["mv"] in (5, 6) for r in rows])
    common = np.array([r["rarity"] == "common" for r in rows])
    metrics = {
        key: np.array([r[key] for r in records])
        for key in ("prior_brier", "brier", "five", "power", "toughness", "printed")
    }
    groups = {
        "all": np.ones(len(rows), bool),
        "common": common,
        "uncommon": ~common,
        "black": black,
        "other_colors": ~black,
        "non_draw": labels != "draw",
        "black_five_six": high,
        "black_shrink": high & (labels == "shrink"),
        **{f: labels == f for f in FAMILIES},
    }
    out = {}
    for name, mask in groups.items():
        if not mask.any():
            continue
        pt = np.array([r["pt"] for r in rows])[mask]
        rec = {
            "n": len(pt),
            "sets": len(set(sets[mask])),
            "observed_five": int((pt[:, 0] >= 5).sum()),
            "mean_pt": pt.mean(axis=0).tolist(),
            "zero_support": int((metrics["printed"][mask, 0] == 0).sum()),
        }
        for i, k in enumerate(METHODS):
            rec[k] = {
                m: float(v[mask, i].sum() if m == "five" else v[mask, i].mean())
                for m, v in metrics.items()
            }
            if i and rec["sets"] >= 2:
                delta = metrics["brier"][mask, i] - metrics["brier"][mask, 0]
                changes = [delta[sets[mask] != s].mean() for s in set(sets[mask])]
                rec[k]["leave_one_set_out"] = [float(min(changes)), float(max(changes))]
            for j, ref in enumerate(METHODS[:2]):
                if i <= j or rec["sets"] < 2:
                    continue
                rec[k]["vs_" + ref] = {
                    m: paired_interval(
                        sets[mask], metrics[m][mask, i] - metrics[m][mask, j]
                    )
                    for m in ("prior_brier", "brier")
                }
        out[name] = rec
    return out


def evaluate(rows, year, end):
    train = [r for r in rows if r["year"] < year]
    test = [r for r in rows if year <= r["year"] < end]
    check(year, frozen_prices(train, test))
    model = EffectPrior(train, year)
    records = historical(model, train, [r for r in test if r["effect"]])
    traces = []
    for rec in records:
        r = rec["row"]
        if set(r["pips"]) == {"B"} and r["mv"] in (5, 6):
            traces.append(
                {
                    **{k: r[k] for k in ("name", "mv", "pt", "effect")},
                    **{
                        k: dict(zip(METHODS, rec[k].tolist(), strict=True))
                        for k in ("printed", "five")
                    },
                }
            )
    return model, {
        "total": len(test),
        "training": dict(Counter(r["effect"] for r, _ in model.rows)),
        "excluded_training": model.excluded,
        "draw_examples": [
            {"pt": pt, "cards": n, "factor": model.ratio("draw", 0, pt)}
            for pt, n in Counter(
                r["pt"] for r, _ in model.rows if r["effect"] == "draw"
            ).most_common(10)
        ],
        "matched": matched(test),
        "exact_symbols": matched(test, True),
        "same_keywords": matched(test, True, keywords=True),
        "scores": summary(records),
        "shuffle": shuffled(model, records),
        "traces": traces,
    }


def generated(model, rows, prepared):
    from generation.color_budget import ColorBudget

    real = [
        dict(r, color=audit.color(r["pips"])) for r in rows if r["year"] >= model.year
    ]
    methods = (*METHODS, "draw_pair", "draw_shape", "default")
    samples = []
    for seed, frame, draw_seed, priced in prepared:
        priors = {idx: prior for idx, _, prior, _, _ in priced}

        def likelihoods(idx, text, sample, weights, priors=priors):
            effect = read_effect(text, "Creature")
            label = effect.family if effect and priors[idx] else None
            sample["effect"] = label
            # replay() multiplies the returned weights by the unchanged legal prior.
            adjusted = model.factors(label, priors[idx]) * weights[-1]
            result = dict(zip(METHODS, adjusted, strict=True))
            for name in ("pair", "shape"):
                result["draw_" + name] = (
                    result[name] if label == "draw" else weights[-1]
                )
            return result

        batch = replay((seed, frame, draw_seed, priced), likelihoods)
        if not samples:
            actual = ColorBudget(model.year).apply(frame, draw_seed)
            if [audit.starting(actual.loc[idx]) for idx, *_ in priced] != [
                r["baseline"] for r in batch
            ]:
                raise ValueError("Replay differs from production")
        samples.extend(batch)
    eligible = [r for r in samples if r["effect"]]
    # Diagnostic only. At the original minimum there may be no draw-only cells.
    draw_real = [r for r in real if r["effect"] == "draw"]
    draw_samples = [r for r in eligible if r["effect"] == "draw"]
    black = [r for r in eligible if r["color"] == "B" and r["mv"] in (5, 6)]
    return {
        "seeds": [d[0] for d in prepared],
        "coverage": dict(Counter(r["effect"] for r in eligible)),
        "fallback": sum(bool(r.get("fallback")) for r in samples),
        "changed": {
            m: sum(r[m] != r["baseline"] for r in samples) for m in methods[1:]
        },
        "black_five_six": {
            "coverage": dict(Counter(r["effect"] for r in black)),
            "five": {m: sum(int(r[m][0] >= 5) for r in black) for m in methods},
        },
        "scores": audit.compare(real, samples, methods=methods),
        "draw_scores": audit.compare(draw_real, draw_samples, methods=methods),
        "draw_pooled_colors": audit.compare(
            [dict(r, color="all") for r in draw_real],
            [dict(r, color="all") for r in draw_samples],
            methods=methods,
        ),
        "vs_baseline": audit.uncertainty(real, samples, methods=methods),
        "vs_pooled": audit.uncertainty(real, samples, methods=METHODS[1:]),
    }


def study(path, workers):
    creatures, effects, _ = catalogue(path)
    lookup = {r["name"]: r["effect"].family for r in effects if r["host"] == "Creature"}
    rows = [dict(r, effect=lookup.get(r["name"])) for r in creatures]
    report = {}
    for year, end in FOLDS:
        model, report[str(year)] = evaluate(rows, year, end)
    report["generation"] = generated(model, rows, drafts(workers, seeds=SEEDS))
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.write_text(
        json.dumps(
            study(args.catalog, args.workers), indent=2, sort_keys=True, allow_nan=False
        )
        + "\n"
    )
