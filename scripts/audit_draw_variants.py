"""Rolling evaluation of entry draw, payment order and conditional benefits."""

import argparse
import json
import re
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from models.color_bodies import HALF_LIFE, BodyAvailability
from models.mana_layers import COLOR_POWER, SUPPORT, forecast, score
from models.rules_core import describe_rules
from scripts.audit_effect_bodies import EffectPrior, brier
from scripts.audit_effect_distributions import catalogue, posterior
from scripts.audit_mana_layers import paired_interval
from scripts.effect_matches import shift_draw
from scripts.effect_text import ENTER, RULES, lines, read_effect

GROUPS = ("unconditional", "discard_after", "conditional", "paid")
COST = re.compile(
    r"\byou may (?:pay|discard|sacrifice|forage|exile|have it deal)\b|\b(?:it was kicked|its prowl cost was paid|you discarded a card this way)\b"
)
GATE = re.compile(r"\b(?:if|unless|for each)\b")
AFTER = re.compile(r"^(?:, then|\. then|\. if you do,| and) (?:you )?discard\b")
CAST = "as an additional cost to cast this spell, "
AMOUNT = {1: "a card", 2: "two cards", 3: "three cards"}
FIRST = 2005
START = 2010
END = 2026


def classify(text):
    """Apply only to primary creature draw identified by the cross-type reader."""
    rules = list(lines(text, "Creature"))
    for line in rules:
        entry = ENTER.match(line)
        if not entry:
            continue
        body = line[entry.end() :]
        draw = RULES["draw"].search(body)
        if not draw:
            continue
        before, after = body[: draw.start()], body[draw.end() :]
        after_discard = bool(AFTER.match(after))
        conditional = bool(
            GATE.search(before) or re.match(r" (?:if|unless|for each)\b", after)
        )
        extra = any(
            t.startswith(CAST) and not t.startswith(CAST + "you may ") for t in rules
        )
        paid = extra or bool(COST.search(before))
        # "If you do" after a specified payment is part of that payment.
        gated = conditional and (
            not paid
            or bool(
                re.search(
                    r"\bif (?!you do|you discarded|it was kicked|its prowl cost)",
                    before,
                )
            )
        )
        kind = (
            "paid"
            if paid
            else "conditional"
            if conditional
            else "discard_after"
            if after_discard
            else "unconditional"
        )
        return {
            "effect": kind,
            "trigger": line,
            "after": after_discard,
            "gate": gated,
            "discard_before": "you may discard a card" in before,
            "variable": "for each" in body,
            "extra_cost": extra,
            "separate": len(rules) > 1,
            "life_loss": bool(re.search(r"you lose \d+ life|damage to you", body)),
        }
    raise ValueError(f"No entry draw found in {text!r}")


def load_rows(path):
    creatures, effects, eligible = catalogue(path)
    draws = {
        r["name"]: r["effect"]
        for r in effects
        if r["host"] == "Creature" and r["effect"].family == "draw"
    }
    by_name = {r["name"]: r["text"] for r in eligible if r["host"] == "Creature"}
    rows = []
    for r in creatures:
        row = dict(r, effect=None)
        e = draws.get(r["name"])
        if e:
            row.update(classify(by_name[r["name"]]), amount=e.amount, clean=e.clean)
        rows.append(row)
    if sum(bool(r["effect"]) for r in rows) != len(draws):
        raise ValueError("Unexpected draw sample")
    return rows


def variants(row):
    """Keep the frozen body, frame and classic keys. Replace only last-layer facts."""
    yield row
    for text in (
        row["trigger"],
        "when this creature enters, draw " + AMOUNT[row["amount"]] + ".",
    ):
        _, words, facts, _ = describe_rules(text)
        yield dict(row, words=words, facts=facts)


def annual(job):
    rows, year = job
    train = [r for r in rows if r["year"] < year]
    test = [r for r in rows if r["year"] == year and r["effect"]]
    if not test:
        return []
    availability = BodyAvailability(train, year)
    queries = []
    requests = []
    for row in test:
        prior = availability.probabilities(row["pips"], row["rarity"])
        requests.append((row, prior, len(queries)))
        for variant in variants(row):
            queries.append(variant)
            queries.extend(dict(variant, pt=pt) for pt in prior)
    prices = forecast(COLOR_POWER, train, queries)
    out = []
    for row, prior, start in requests:
        n = len(prior) + 1
        p = prices[:, start : start + 3 * n].reshape(3, 3, n, -1)
        for k in (1, 2):
            np.testing.assert_allclose(p[:2, 0], p[:2, k], rtol=0, atol=1e-9)
        out.append((row, prior, float(p[1, 0, 0] @ SUPPORT), p[2].copy()))
    return out


def forecasts(rows, workers):
    with ProcessPoolExecutor(max_workers=workers) as pool:
        return list(pool.map(annual, ((rows, y) for y in range(FIRST, END))))


def simple(row):
    """Single, fixed, one-card instructions without separate nonclassic rules."""
    if row["separate"] or row["amount"] != 1 or row["variable"]:
        return False
    body = ENTER.sub("", row["trigger"])
    if row["effect"] == "unconditional":
        return row["clean"]
    if row["effect"] == "discard_after":
        return body == "draw a card, then discard a card."
    if row["effect"] == "conditional":
        return bool(
            re.fullmatch(
                r"if [^.]+, (?:you (?:may )?)?draw a card\.|draw a card if [^.]+\.",
                body,
            )
        )
    return bool(re.fullmatch(r"you may [^.]+\. if you do, draw a card\.", body))


def correction(history, year, label, *, binary=False):
    """Predict the price error from earlier out-of-year forecasts only."""
    mass = 0.0
    total = 0.0
    for r in history:
        if r["year"] >= year:
            continue
        if binary:
            if (label == "unconditional") != (r["effect"] == "unconditional"):
                continue
        elif label and r["effect"] != label:
            continue
        weight = 2 ** ((r["year"] - year) / HALF_LIFE)
        mass += weight
        total += weight * r["error"]
    # Three neutral observations. A shift below one retains mass in each original bin.
    return float(np.clip(total / (mass + 3), -0.75, 0.75))


def assess(case, model, history, label):
    row, prior, offset, forecasted = case
    full, trigger, bare = forecasted
    year = row["year"]
    shared = correction(history, year, None)
    split = correction(history, year, label)
    binary = correction(history, year, label, binary=True)
    prices = {
        "current": full,
        "trigger": trigger,
        "bare": bare,
        "shared": shift_draw(full, [shared], row["pips"]),
        "split": shift_draw(full, [split], row["pips"]),
        "binary": shift_draw(full, [binary], row["pips"]),
    }
    pts = np.array(list(prior))
    truth = np.all(pts == row["pt"], axis=1)
    base, pooled, specific = model.factors(label, prior)[:3]
    prior_scores = {
        k: float(brier(posterior(prior, v), truth))
        for k, v in (("current", base), ("shared", pooled), ("split", specific))
    }
    mana = {}
    bodies = {}
    for k, f in prices.items():
        rps, _, bias = score(f[:1], np.array([row["mv"]]))[0]
        mana[k] = {"rps": float(rps), "bias": float(bias)}
        factors = {"current": base}
        if k in ("current", "shared", "split", "binary"):
            factors["shared"] = pooled
        if k in ("current", "shared", "split"):
            factors["split"] = specific
        for key, weights in factors.items():
            probabilities = posterior(prior, weights * f[1:, row["mv"] - 1])
            bodies[k + "_" + key] = float(brier(probabilities, truth))
    return {
        **{
            k: row[k]
            for k in (
                "name",
                "year",
                "set",
                "mv",
                "pt",
                "amount",
                "after",
                "gate",
                "discard_before",
                "extra_cost",
                "life_loss",
                "separate",
                "variable",
            )
        },
        "effect": label,
        "simple": simple(row),
        "error": -mana["current"]["bias"],
        "residual": row["mv"] - offset,
        "unchanged": bool(np.allclose(full, bare, rtol=0, atol=1e-10)),
        "shifts": [shared, split],
        "mana": mana,
        "body": bodies,
        "prior": prior_scores,
    }


def replay(rows, runs, *, discard_first=False):
    """Also test putting conditional draw-then-discard in the discard group."""

    def category(r):
        return "discard_after" if discard_first and r.get("after") else r["effect"]

    training = [dict(r, effect=category(r)) for r in rows]
    history = []
    for year, batch in zip(range(FIRST, END), runs, strict=True):
        if not batch:
            continue
        earlier = [r for r in training if r["year"] < year]
        model = EffectPrior(earlier, year)
        if any(case[0]["year"] != year for case in batch):
            raise ValueError("Annual batch out of order")
        scored = [assess(case, model, history, category(case[0])) for case in batch]
        history.extend(scored)
    return history


def compare(rows, metric, refs):
    sets = np.array([r["set"] for r in rows])
    scores = {
        k: np.array(
            [r[metric][k]["rps"] if metric == "mana" else r[metric][k] for r in rows]
        )
        for k in rows[0][metric]
    }
    out = {}
    for key, values in scores.items():
        record = {"mean": float(values.mean())}
        if metric == "mana":
            record["bias"] = float(np.mean([r["mana"][key]["bias"] for r in rows]))
        if len(set(sets)) >= 2:
            for ref in refs:
                if ref != key:
                    record["vs_" + ref] = paired_interval(sets, values - scores[ref])
        out[key] = record
    return out


def describe(rows):
    residual = np.array([r["residual"] for r in rows])
    sets = [r["set"] for r in rows]
    return {
        "n": len(rows),
        "sets": len(set(sets)),
        "mean": float(residual.mean()),
        "mean_90": paired_interval(sets, residual) if len(set(sets)) > 1 else None,
        "quantiles": np.quantile(residual, [0.1, 0.5, 0.9]).tolist(),
        "mean_pt": np.mean([r["pt"] for r in rows], axis=0).tolist(),
        "unchanged": sum(r["unchanged"] for r in rows),
        "extra_rules": sum(r["separate"] for r in rows),
        "mana": compare(rows, "mana", ("current", "shared", "binary")),
        "body": compare(
            rows, "body", ("current_current", "current_shared", "binary_shared")
        ),
        "prior": compare(rows, "prior", ("current", "shared")),
    }


def contrasts(rows):
    """Resample the same sets on both sides of each residual contrast."""
    rng = np.random.default_rng(21)
    _, ids = np.unique([r["set"] for r in rows], return_inverse=True)
    n = ids.max() + 1
    weights = rng.multinomial(n, np.full(n, 1 / n), size=2000)
    means = {}
    for label in GROUPS:
        mask = np.array([r["effect"] == label for r in rows])
        sums = weights @ np.bincount(
            ids,
            weights=[r["residual"] * m for r, m in zip(rows, mask, strict=True)],
            minlength=n,
        )
        counts = weights @ np.bincount(ids, weights=mask, minlength=n)
        means[label] = np.divide(
            sums, counts, out=np.full(len(weights), np.nan), where=counts > 0
        )
    return {
        k: np.nanquantile(means[k] - means["unconditional"], [0.05, 0.95]).tolist()
        for k in GROUPS[1:]
    }


def summarize(scored):
    result = {}
    for label, subset in (
        ("all", scored),
        ("simple", [r for r in scored if r["simple"]]),
        ("discard_before", [r for r in scored if r["simple"] and r["discard_before"]]),
        ("2010", [r for r in scored if r["year"] < 2020]),
        ("2020", [r for r in scored if 2020 <= r["year"] < 2024]),
        ("2024", [r for r in scored if r["year"] >= 2024]),
    ):
        result[label] = describe(subset)
        if label in ("all", "simple"):
            result[label]["groups"] = {
                k: describe([r for r in subset if r["effect"] == k]) for k in GROUPS
            }
            result[label]["vs_unconditional_90"] = contrasts(subset)
    return result


def study(rows, runs, drafts):
    history = replay(rows, runs)
    scored = [r for r in history if r["year"] >= START]
    alt = [r for r in replay(rows, runs, discard_first=True) if r["year"] >= START]
    return {
        "catalogue": dict(Counter(r["effect"] for r in rows if r["effect"])),
        "main": summarize(scored),
        "discard_priority": describe(alt),
        "overlap": [
            r["name"] for r in scored if r["after"] and r["effect"] != "discard_after"
        ],
        "cards": scored,
        "generation": generated(rows, history, drafts),
    }


def generated(rows, history, drafts):
    """Replay the previous study's designs with a pre-2024 calibration."""
    from generation.color_budget import ColorBudget
    from scripts import audit_color_generation as audit
    from scripts.audit_activation_sets import replay as replay_draft

    builder = ColorBudget(audit.YEAR)
    model = EffectPrior(rows, audit.YEAR)
    shifts = {k: correction(history, audit.YEAR, k) for k in GROUPS}
    binary = {k: correction(history, audit.YEAR, k, binary=True) for k in GROUPS}
    queries = []
    eligible = {}
    for seed, frame, _, priced in drafts:
        for idx, _, prior, _, _ in priced:
            card = frame.loc[idx]
            effect = read_effect(card["oracle_text"], "Creature")
            if not prior or not effect or effect.family != "draw":
                continue
            row, legal, _ = builder._prepare(card)
            if list(legal) != list(prior):
                raise ValueError("Unexpected candidate order")
            label = classify(card["oracle_text"])["effect"]
            eligible[seed, idx] = (label, row["pips"], len(queries), prior)
            queries.extend(dict(row, pt=pt) for pt in prior)
    prices = forecast(COLOR_POWER, builder.train, queries)[-1]
    methods = ("baseline", "pooled_body", "split_price", "combined", "binary_combined")
    samples = []
    for draft in drafts:

        def likelihoods(idx, text, sample, weights, seed=draft[0]):
            base = weights[-1]
            if (seed, idx) not in eligible:
                return dict.fromkeys(methods, base)
            label, pips, start, prior = eligible[seed, idx]
            sample["effect"] = label
            f = prices[start : start + len(prior)]
            cost = sample["mv"] - 1
            np.testing.assert_allclose(f[:, cost], base, rtol=0, atol=1e-9)
            shifted = shift_draw(f, [shifts[label]], pips)[:, cost]
            factor = model.factors(label, prior)[1]
            return {
                "baseline": base,
                "pooled_body": factor * base,
                "split_price": shifted,
                "combined": factor * shifted,
                "binary_combined": factor
                * shift_draw(f, [binary[label]], pips)[:, cost],
            }

        samples.extend(replay_draft(draft, likelihoods))
    real = [
        dict(r, color=audit.color(r["pips"])) for r in rows if r["year"] >= audit.YEAR
    ]
    return {
        "seeds": [d[0] for d in drafts],
        "shifts": shifts,
        "binary_shifts": binary,
        "coverage": dict(Counter(r["effect"] for r in samples if "effect" in r)),
        "fallback": sum(bool(r.get("fallback")) for r in samples),
        "changed": {
            k: sum(s[k] != s["baseline"] for s in samples) for k in methods[1:]
        },
        "scores": audit.compare(real, samples, methods=methods),
        "vs_baseline": audit.uncertainty(real, samples, methods=methods),
        "vs_body": audit.uncertainty(
            real, samples, methods=("pooled_body", "combined", "binary_combined")
        ),
    }


if __name__ == "__main__":
    from scripts.audit_activation_sets import drafts
    from scripts.audit_effect_bodies import SEEDS

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    rows = load_rows(args.catalog)

    report = study(
        rows, forecasts(rows, args.workers), drafts(args.workers, seeds=SEEDS)
    )
    args.out.write_text(
        json.dumps(report, allow_nan=False, sort_keys=True, indent=2) + "\n"
    )
