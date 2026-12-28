"""Test whether the price of the kicked effect forecasts a printed kicker cost."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from scipy.stats import spearmanr

from generation.color_budget import ColorBudget
from models.color_bodies import training_rows
from models.mana_layers import example
from scripts import audit_color_generation as audit
from scripts.audit_effect_distributions import catalogue
from scripts.audit_generator_budget import generate
from scripts.audit_mana_layers import FOLDS
from scripts.audit_rules_gap import Capture
from scripts.audit_set_mechanics import SEEDS, alternatives, rebuild, seed_draws
from scripts.audit_vanilla import development_sample
from scripts.creature_ability_counts import set_draws
from scripts.kicker_price import (
    FITS,
    KINDS,
    expected,
    forecasts,
    plain_text,
    spell_price,
    spell_text,
    versions,
)
from scripts.set_mechanics import design

ROOT = Path(__file__).resolve().parents[1]
# Body rules for a generated kicker creature: the merged replay's and the plain card.
RULES = ("paragraphs", "whole", "plain")


def designs(path):
    """Eligible kicker creatures as two priced rows each, and why others are left out."""
    _, sample = development_sample(path)
    found = []
    left = Counter()
    for product, card in sample:
        if "Creature" not in card["front"] or example(product, card) is None:
            continue
        lines = [x.strip() for x in card["text"].splitlines()]
        if not any(x.startswith(("kicker", "multikicker")) for x in lines):
            continue
        made = versions(card)
        if isinstance(made, str):
            left[made] += 1
            continue
        rows = [example(product, c) for c in (made.plain, made.kicked)]
        if None in rows:
            left["not priced"] += 1
            continue
        found.append(
            {
                "name": card["name"],
                "set": card["code"],
                "year": rows[0]["year"],
                "rarity": card["rarity"],
                "mv": rows[0]["mv"],
                "cost": made.cost,
                "kind": made.kind,
                "effect": made.effect,
                "plain": rows[0],
                "kicked": rows[1],
            }
        )
    return found, left


def priced(found, spells):
    """Price each design with a fit on earlier years. Earlier designs are in sample."""
    history = training_rows()
    out = []
    first = FOLDS[0][0]
    periods = [(0, first, first), *((start, end, start) for start, end in FOLDS)]
    for start, end, cutoff in periods:
        batch = [d for d in found if start <= d["year"] < end]
        if not batch:
            continue
        train = [r for r in history if r["year"] < cutoff]
        values = expected(train, [d[k] for k in ("plain", "kicked") for d in batch])
        for d, plain, kicked in zip(
            batch, values[: len(batch)], values[len(batch) :], strict=True
        ):
            row = {k: v for k, v in d.items() if k not in ("plain", "kicked")}
            row.update(
                period=cutoff,
                scored=start >= first,
                plain_price=float(plain),
                kicked_price=float(kicked),
                effect_price=float(kicked - plain),
                spell_price=spell_price(d["effect"], d["year"], spells)
                if d["effect"]
                else None,
            )
            out.append(row)
    return out


def interval(means, draws, i):
    low, high = np.quantile(draws[:, i], [0.05, 0.95])
    return [round(float(x), 4) for x in (means[i], low, high)]


def checks(rows):
    """Printed cost minus model price for the plain card and for the kicked card."""
    values = np.array(
        [
            [r["mv"] - r["plain_price"], r["mv"] + r["cost"] - r["kicked_price"]]
            for r in rows
        ]
    )
    means, draws = set_draws(values, [r["set"] for r in rows])
    return {
        "designs": len(rows),
        "plain": interval(means, draws, 0),
        "kicked": interval(means, draws, 1),
    }


def scores(rows, names):
    """Squared error of each cost forecast, compared with the first one."""
    errors = np.array(
        [[(r["forecast"][m] - r["cost"]) ** 2 for m in names] for r in rows]
    )
    means, draws = set_draws(errors, [r["set"] for r in rows])
    gaps = draws - draws[:, :1]
    return {
        "designs": len(rows),
        "sets": len({r["set"] for r in rows}),
        "mean_cost": round(float(np.mean([r["cost"] for r in rows])), 4),
        "squared_error": {m: round(float(means[i]), 4) for i, m in enumerate(names)},
        f"vs_{names[0]}": {
            m: interval(means - means[0], gaps, i) for i, m in enumerate(names) if i
        },
    }


def relation(rows):
    """How closely the effect price follows the printed cost."""
    cost = np.array([r["cost"] for r in rows])
    effect = np.array([r["effect_price"] for r in rows])
    rounded = np.maximum(1, np.rint(effect))
    return {
        "mean_effect_price": round(float(effect.mean()), 4),
        "pearson": round(float(np.corrcoef(effect, cost)[0, 1]), 4),
        "spearman": round(float(spearmanr(effect, cost)[0]), 4),
        "rounded_exact": int((rounded == cost).sum()),
        "rounded_within_one": int((abs(rounded - cost) <= 1).sum()),
    }


def spells(rows, scored):
    """Kicked effects with an earlier printed spell that does exactly the same."""
    matched = [r for r in rows if r["spell_price"] is not None]
    for r in matched:
        if "forecast" in r:
            r["forecast"]["spell"] = r["spell_price"]
    tested = [r for r in scored if r["spell_price"] is not None]
    gaps = np.array([[r["cost"] - r["spell_price"]] for r in matched])
    means, draws = set_draws(gaps, [r["set"] for r in matched])
    return {
        "effect_designs": sum(r["kind"] == "effect" for r in rows),
        "matched": len(matched),
        "sets": len({r["set"] for r in matched}),
        "cost_minus_spell": interval(means, draws, 0),
        "within_one": int((abs(gaps) <= 1).sum()),
        "scored": scores(tested, ("one", "effect", "spell")),
    }


def reference(sets):
    """The same check on printed creatures whose entry effect needs no kick."""
    history = training_rows()
    values, groups = [], []
    for start, end in FOLDS:
        train = [r for r in history if r["year"] < start]
        rows = [
            r
            for r in history
            if start <= r["year"] < end
            and any(k.startswith("enters:") for k in r["facts"])
            and not any("kicker" in k for k in r["facts"])
        ]
        for r, price in zip(rows, expected(train, rows), strict=True):
            values.append([r["mv"] - price])
            groups.append(r["set"])
    values = np.array(values)
    found = {}
    for name, keep in (
        ("all", np.ones(len(groups), bool)),
        ("kicker_sets", np.array([g in sets for g in groups])),
    ):
        kept = [g for g, k in zip(groups, keep, strict=True) if k]
        means, draws = set_draws(values[keep], kept)
        found[name] = {
            "creatures": len(kept),
            "sets": len(set(kept)),
            "cost_minus_price": interval(means, draws, 0),
        }
    return found


def replay(cards):
    """Redraw the bodies of generated kicker creatures from the plain card's price."""
    seeds = [s for s in SEEDS if design(s).name == "kicker"]
    capture = Capture()
    _, status, _ = generate(seeds, builders={"current": capture})
    if status["current_valid"] != len(seeds):
        raise ValueError(status)
    budget = ColorBudget(audit.YEAR)
    cache = {}
    rows = []
    for seed, draw_seed, variants, notes, whole in alternatives(
        capture.frames, cards, seeds=seeds
    ):
        tied = [i for i, n in notes.items() if n.get("relation") == "tied"]
        frames = {
            "paragraphs": variants["paragraphs"],
            "whole": variants["vocabulary"],
            "plain": variants["vocabulary"].copy(),
        }
        texts = {
            "whole": whole,
            "plain": {
                i: (plain_text(frames["plain"].at[i, "oracle_text"]), 0.0) for i in tied
            },
        }
        rebuild(budget, draw_seed, frames, cache, texts)
        for i in tied:
            rows.append(
                {
                    "seed": seed,
                    "cost": frames["plain"].at[i, "mana_cost"],
                    "text": frames["plain"].at[i, "oracle_text"],
                    **{m: list(audit.starting(frames[m].loc[i])) for m in RULES},
                }
            )
    saved = json.loads((ROOT / "data/set_mechanics_v1.json").read_bytes())["drafts"]
    before = saved["body_change"]["by_mechanic"]["kicker, tied"]
    place = {s: i for i, s in enumerate(seeds)}
    totals = np.zeros((len(seeds), 1 + len(RULES)))
    for r in rows:
        totals[place[r["seed"]]] += [1, *(sum(r[m]) for m in RULES)]
    draws = seed_draws(totals)
    mean = totals.sum(0)[1:] / len(rows)

    def change(a, b):
        gap = (draws[:, 1 + b] - draws[:, 1 + a]) / draws[:, 0]
        low, high = np.quantile(gap, [0.05, 0.95])
        return [round(float(x), 3) for x in (mean[b] - mean[a], low, high)]

    found = {
        "seeds": seeds,
        "cards": len(rows),
        "mean_power_plus_toughness": {
            m: round(float(v), 3) for m, v in zip(RULES, mean, strict=True)
        },
        "whole_minus_paragraphs": change(0, 1),
        "plain_minus_whole": change(1, 2),
        "plain_minus_paragraphs": change(0, 2),
        "examples": rows[:6],
    }
    if (
        found["cards"] != before["cards"]
        or found["whole_minus_paragraphs"][0] != before["mean_change"][0]
    ):
        raise ValueError("The merged replay's kicker creatures did not reproduce")
    return found


def run(path):
    found, left = designs(path)
    eligible = catalogue(path)[2]
    index = defaultdict(list)
    for r in eligible:
        if r["host"] in ("Instant", "Sorcery"):
            index[spell_text(r["text"])].append(r)
    rows = sorted(priced(found, index), key=lambda r: (r["year"], r["set"], r["name"]))
    scored = [r for r in rows if r["scored"]]
    for r in scored:
        known = [d["cost"] for d in rows if d["year"] < r["period"]]
        earlier = [d for d in scored if d["year"] < r["period"]]
        r["forecast"] = dict(zip(FITS, forecasts(r, known, earlier), strict=True))
    by_kind = {k: [r for r in scored if r["kind"] == k] for k in KINDS}
    return {
        "sample": {
            "designs": len(rows),
            "scored": len(scored),
            "left_out": dict(sorted(left.items())),
            "by_set": dict(Counter(r["set"] for r in rows)),
            "by_kind": dict(Counter(r["kind"] for r in rows)),
        },
        "periods": [start for start, _ in FOLDS],
        "intervals": "estimate, p05, p95 from reweighting whole printed sets",
        "checks": {
            "all": checks(scored),
            **{k: checks(v) for k, v in by_kind.items()},
            "before_2010_in_sample": checks([r for r in rows if not r["scored"]]),
        },
        "cost": {
            "all": {**scores(scored, FITS), **relation(scored)},
            **{k: {**scores(v, FITS), **relation(v)} for k, v in by_kind.items()},
        },
        "spells": spells(rows, scored),
        "entry_reference": reference({r["set"] for r in scored}),
        "replay": replay([r for r in eligible if r["host"] == "Creature"]),
        "designs": [
            {
                k: (
                    {m: round(g, 3) for m, g in v.items()}
                    if k == "forecast"
                    else round(v, 3)
                    if isinstance(v, float)
                    else v
                )
                for k, v in r.items()
            }
            for r in rows
        ],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.write_text(
        json.dumps(run(args.catalog), sort_keys=True, indent=2, allow_nan=False) + "\n"
    )
