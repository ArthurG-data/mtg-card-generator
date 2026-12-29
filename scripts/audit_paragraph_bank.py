"""Paired draft replay of fill paragraphs drawn from print against fixed templates."""

import argparse
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from generation.color_budget import ColorBudget
from models.vanilla_budget import mana
from scripts import audit_color_generation as audit
from scripts.audit_ability_census import COMMON, kinds, printed, table
from scripts.audit_ability_distribution import compare, record
from scripts.audit_creature_ability_counts import change, diversity, editable
from scripts.audit_effect_distributions import catalogue
from scripts.audit_generator_budget import generate
from scripts.audit_linked_creature_effects import eligible
from scripts.audit_rules_gap import Capture
from scripts.audit_set_mechanics import (
    SEEDS,
    alternatives,
    interval,
    paragraphs_only,
    rebuild,
    seed_draws,
)
from scripts.audit_vanilla import development_sample
from scripts.creature_ability_counts import describe, printed_rows
from scripts.paragraph_bank import WINDOW, Bank, collect, coverage, portable
from scripts.set_mechanics import VOCABULARY, apply, assign, design, surcharge

OLD, NEW = "vocabulary", "bank"
METHODS = (OLD, NEW)
# The two kinds the bank is meant to repair.
TARGETS = ("effect: gain keyword", "effect: pump itself")
# Creatures per 100 by which another common kind may not move away from print.
MOVED = 2.0
EXAMPLES = 12


def creature_types(path):
    """Every creature subtype printed before the test period, in lower case."""
    return sorted(
        {
            sub.lower()
            for product, card in development_sample(path)[1]
            if "Creature" in card["types"] and int(product["release"][:4]) < audit.YEAR
            for sub in card["subs"]
        }
    )


def build(cards, types):
    """The bank, fitted on creatures before the test period."""
    earlier = [r for r in cards if r["year"] < audit.YEAR]
    train = paragraphs_only([r for r in printed_rows(earlier) if not r["desc"].payload])
    found = list(collect(r for r in train if r["year"] >= WINDOW))
    kept, dropped = portable(found, set(types))
    return Bank(train, found, kept), found, kept, dropped


def replay(frames, cards, bank, seeds=SEEDS, rewrite=None, listed=None):
    """The merged `vocabulary` variant beside the same variant filled from the bank.

    `rewrite` may change a refilled creature before its set mechanic is applied.
    `listed` may change a creature with a listed effect, which the bank leaves alone.
    """
    extra = surcharge()
    merged = alternatives(frames, cards, seeds)
    for (seed, draw_seed, variants, notes, priced), (frame, _) in zip(
        merged, frames, strict=True
    ):
        plan = design(seed)
        made = variants["paragraphs"].copy()
        new_notes, new_priced = {}, {}
        for pos, (idx, c, old) in enumerate(
            zip(
                frame.index,
                frame.to_dict("records"),
                variants["paragraphs"].to_dict("records"),
                strict=True,
            )
        ):
            if not eligible(c):
                continue
            key = f"{seed}:{pos}"
            card = old
            if editable(c):
                # The count pilot's choice of how many paragraphs and whether one
                # is an entry trigger is read back from the text it wrote.
                target = describe(old["oracle_text"]).state
                card = change(c, target, bank, key)
                if rewrite:
                    card = rewrite(c, card, target, key)
            elif listed:
                card = listed(c, card, key)
            name = assign(plan, key)
            if name:
                result = apply(card, VOCABULARY[name], extra)
                if isinstance(result, str):
                    new_notes[idx] = {"mechanic": name, "unsupported": result}
                else:
                    card = result.card
                    new_priced[idx] = (result.priced, result.surcharge)
                    new_notes[idx] = {"mechanic": name, "relation": result.relation}
            for field in ("oracle_text", "abilities"):
                made.at[idx, field] = card[field]
        yield (
            seed,
            draw_seed,
            {OLD: variants[OLD], NEW: made},
            {OLD: notes, NEW: new_notes},
            {OLD: priced, NEW: new_priced},
        )


def rules(card):
    text = card["oracle_text"]
    return text if isinstance(text, str) else ""


def observe(seed, variants, notes, pair=METHODS):
    out = []
    frames = [variants[m] for m in pair]
    for idx, *cards in zip(
        frames[0].index, *(f.to_dict("records") for f in frames), strict=True
    ):
        base = cards[0]
        if not eligible(base):
            continue
        if any(
            c[k] != base[k]
            for c in cards
            for k in ("keywords", "type_line", "rarity_name", "mana_cost")
        ):
            raise ValueError("Changed slot")
        mv, pips = mana(base["mana_cost"])
        out.append(
            {
                "seed": seed,
                "mv": mv,
                "pips": pips,
                "rarity": base["rarity_name"],
                "cost": base["mana_cost"],
                "text": {m: rules(c) for m, c in zip(pair, cards, strict=True)},
                "body": {
                    m: [int(x) for x in audit.starting(c)]
                    for m, c in zip(pair, cards, strict=True)
                },
                "unsupported": {
                    m: "unsupported" in notes[m].get(idx, {}) for m in pair
                },
            }
        )
    return out


def batch(drafts, pair=METHODS):
    budget = ColorBudget(audit.YEAR)
    cache = {}
    rows = []
    status = Counter()
    for seed, draw_seed, variants, notes, priced in drafts:
        status.update(rebuild(budget, draw_seed, variants, cache, priced))
        rows.extend(observe(seed, variants, notes, pair))
        print("Validated", seed, flush=True)
    return rows, status


def records(samples, method):
    return [
        record(r["seed"], r["mv"], r["pips"], r["rarity"], kinds(r["text"][method]))
        for r in samples
    ]


def paired(old, new, cells, names):
    """Creatures per 100 matched slots, new minus old, on the same seeds."""
    seeds = sorted({g for g, *_ in old})
    place = {s: i for i, s in enumerate(seeds)}
    totals = np.zeros((len(seeds), 1 + len(names)))
    for (seed, key, a), (_, _, b) in zip(old, new, strict=True):
        if key in cells:
            row = totals[place[seed]]
            row[0] += 1
            for j, name in enumerate(names):
                row[1 + j] += (name in b) - (name in a)

    def gap(t):
        return 100 * t[..., 1:] / t[..., :1]

    estimate, draws = gap(totals.sum(0)), gap(seed_draws(totals))
    return {k: interval(estimate[j], draws[:, j]) for j, k in enumerate(names)}


def census(reference, old, new, pair=METHODS):
    """Matched rates and gaps of both variants, and the change between them."""
    before, after = pair
    names = sorted(
        set().union(*(v for rows in (reference, old, new) for *_, v in rows))
    )
    left = table(reference, names)
    a = compare(left, table(old, names))
    b = compare(left, table(new, names))
    seen = Counter(key for _, key, _ in reference)
    cells = {key for _, key, _ in old if seen[key] >= 5}
    change_ = paired(old, new, cells, names)
    out = {}
    for name in names:
        x, y = a["rates"][name], b["rates"][name]
        out[name] = {
            "family": name.partition(": ")[0],
            "printed": x["printed"],
            before: x["generated"],
            f"{before}_gap": x["gap_90"],
            after: y["generated"],
            f"{after}_gap": y["gap_90"],
            "change": change_[name],
        }
    return out, {k: a[k] for k in ("cells", "printed", "generated")}


def settled(triple):
    _, low, high = triple
    return low > 0 or high < 0


def closer(found, pair=METHODS):
    """How far the new variant moved toward print. Positive is closer."""
    before, after = pair
    return round(abs(found[f"{before}_gap"][0]) - abs(found[f"{after}_gap"][0]), 3)


def listed(found, pair=METHODS):
    """Kinds common in print or in either variant, without the pooled rows."""
    before, after = pair
    return sorted(
        (
            k
            for k, v in found.items()
            if not k.endswith(": any")
            and max(v["printed"], v[before], v[after]) >= COMMON
        ),
        key=lambda k: -found[k]["printed"],
    )


def repeated(samples, pair=METHODS):
    """Extra copies per 100 nonblank rules texts within a set, and the change."""
    seeds = sorted({r["seed"] for r in samples})
    totals = np.zeros((len(seeds), 4))
    for i, seed in enumerate(seeds):
        for j, m in enumerate(pair):
            d = diversity((seed, r["text"][m]) for r in samples if r["seed"] == seed)
            totals[i, 2 * j : 2 * j + 2] = d["texts"], d["extra_copies"]

    def rates(t):
        return 100 * np.stack((t[..., 1] / t[..., 0], t[..., 3] / t[..., 2]), axis=-1)

    base, draws = rates(totals.sum(0)), rates(seed_draws(totals))
    return {
        pair[0]: round(float(base[0]), 3),
        pair[1]: round(float(base[1]), 3),
        "change": interval(base[1] - base[0], draws[:, 1] - draws[:, 0]),
    }


def bodies(samples, pair=METHODS):
    """Starting power plus toughness on the creatures whose text changed."""
    before, after = pair
    seeds = sorted({r["seed"] for r in samples})
    totals = np.zeros((len(seeds), 3))
    for r in samples:
        if r["text"][before] != r["text"][after]:
            row = totals[seeds.index(r["seed"])]
            row += 1, sum(r["body"][before]), sum(r["body"][after])

    def means(t):
        return t[..., 1:] / t[..., :1]

    base, draws = means(totals.sum(0)), means(seed_draws(totals))
    return {
        "creatures": int(totals[:, 0].sum()),
        before: round(float(base[0]), 3),
        after: round(float(base[1]), 3),
        "change": interval(base[1] - base[0], draws[:, 1] - draws[:, 0]),
    }


def examples(samples, pair=METHODS):
    """The first rewritten creatures of the first seeds, one line each."""
    out = []
    for r in samples:
        if r["text"][pair[0]] != r["text"][pair[1]] and len(out) < EXAMPLES:
            out.append(
                {
                    "seed": r["seed"],
                    "cost": r["cost"],
                    **{m: r["text"][m] for m in pair},
                    **{f"{m}_body": r["body"][m] for m in pair},
                }
            )
    return out


def decide(found, repeats, status, pair=METHODS, wanted=TARGETS):
    """The plan's criteria, each with what was measured."""
    names = listed(found, pair)
    targets = {
        k: {
            "closer": closer(found[k], pair),
            "change": found[k]["change"],
            "passed": closer(found[k], pair) > 0 and settled(found[k]["change"]),
        }
        for k in wanted
    }
    away = [
        k
        for k in names
        if k not in wanted
        and -closer(found[k], pair) > MOVED
        and settled(found[k]["change"])
    ]
    criteria = {
        "targets closer": all(v["passed"] for v in targets.values()),
        "no other kind moved away": not away,
        "repeated text did not rise": repeats["change"][1] <= 0,
        "every set validates": status["valid"],
        "every paragraph reads back": status["read back"],
    }
    return {
        "targets": targets,
        "moved_away": away,
        "criteria": criteria,
        "useful": all(criteria.values()),
    }


def report(cards, samples, fallback, bank, found, kept, dropped, types):
    reference = printed([r for r in cards if r["year"] >= audit.YEAR])
    old, new = records(samples, OLD), records(samples, NEW)
    rates, matched = census(reference, old, new)
    repeats = repeated(samples)
    unread = sum("card: unread text" in v for *_, v in new)
    status = {"valid": True, "read back": unread == 0}
    names = listed(rates)
    return {
        "samples": {
            "printed": {
                "cards": len(reference),
                "sets": len({g for g, *_ in reference}),
            },
            "generated": {"cards": len(samples), "seeds": len(SEEDS)},
            "matched": matched,
            "rewritten": sum(r["text"][OLD] != r["text"][NEW] for r in samples),
        },
        "bank": {
            "window": [WINDOW, audit.YEAR - 1],
            "creature_types": len(types),
            "collected": len(found),
            "kept": len(kept),
            "distinct": len({p.text for p in kept}),
            "dropped": dict(dropped.most_common()),
            "coverage": coverage(found, kept),
            "draws": dict(sorted(bank.status.items())),
            "by_colour": {
                g: {"draws": n, "borrowed": bank.borrowed[g]}
                for g, n in sorted(bank.asked.items())
            },
        },
        "intervals": "estimate, p05, p95 from reweighting whole printed sets and seeds",
        "kinds": rates,
        "listed": names,
        "repeated_text": repeats,
        "bodies": bodies(samples),
        "body_fallbacks": {m: fallback[m] for m in METHODS},
        "unsupported_mechanics": {
            m: sum(r["unsupported"][m] for r in samples) for m in METHODS
        },
        "unread": {
            m: sum("card: unread text" in v for *_, v in rows)
            for m, rows in ((OLD, old), (NEW, new))
        },
        "decision": decide(rates, repeats, status),
        "examples": examples(samples),
    }


def run(path, workers):
    cards = [r for r in catalogue(path)[2] if r["host"] == "Creature"]
    types = creature_types(path)
    bank, found, kept, dropped = build(cards, types)
    capture = Capture()
    _, status, _ = generate(SEEDS, builders={"current": capture})
    if status["current_valid"] != len(SEEDS):
        raise ValueError(status)
    drafts = list(replay(capture.frames, cards, bank))
    samples = []
    fallback = Counter()
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for group, counts in pool.map(
            batch, [drafts[i::workers] for i in range(workers)]
        ):
            samples.extend(group)
            fallback.update(counts)
    samples.sort(key=lambda r: r["seed"])
    return report(cards, samples, fallback, bank, found, kept, dropped, types)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    args.out.write_text(
        json.dumps(
            run(args.catalog, args.workers), sort_keys=True, indent=2, allow_nan=False
        )
        + "\n"
    )
