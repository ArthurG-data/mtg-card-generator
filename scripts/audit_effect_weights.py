"""Paired draft replay of the trigger draw with effect weights fitted on other drafts."""

import argparse
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

from models.vanilla_budget import mana
from scripts import audit_color_generation as audit
from scripts import audit_own_triggers as owned
from scripts import audit_paragraph_bank as banked
from scripts import audit_trigger_mix as mixed
from scripts.audit_ability_census import kinds, printed, table
from scripts.audit_ability_distribution import compare, record
from scripts.audit_effect_distributions import catalogue
from scripts.audit_generator_budget import generate
from scripts.audit_linked_creature_effects import eligible
from scripts.audit_rules_gap import Capture
from scripts.audit_set_mechanics import SEEDS, paragraphs_only
from scripts.creature_ability_counts import printed_rows
from scripts.effect_weights import (
    EFFECT,
    ENOUGH,
    ROUNDS,
    STEP,
    TOTAL,
    combine,
    update,
    writable,
)
from scripts.paragraph_bank import WINDOW
from scripts.trigger_mix import Mix

# Drafts the weights are fitted on. The evaluation uses seeds 521 to 560.
FIT_SEEDS = range(481, 521)
BANK, MIX, FITTED = "bank", "mix", "fitted"
TRIO = (BANK, MIX, FITTED)
# The decision compares the merged bank variant with the weighted draw.
PAIR = (BANK, FITTED)
# What the weights add to the draw of the last study.
STEP_PAIR = (MIX, FITTED)
TARGETS = mixed.TARGETS


def build(cards, types):
    """The merged bank and what the draw is made from."""
    bank, _, found, kept, _ = owned.build(cards, types)
    earlier = [r for r in cards if r["year"] < audit.YEAR]
    train = paragraphs_only([r for r in printed_rows(earlier) if not r["desc"].payload])
    return bank, [r for r in train if r["year"] >= WINDOW], found, kept


def drafts(seeds):
    capture = Capture()
    _, status, _ = generate(seeds, builders={"current": capture})
    if status["current_valid"] != len(seeds):
        raise ValueError(status)
    return capture.frames


def written(frames, cards, bank, mix, seeds):
    """Census records of the draw's texts. Bodies do not matter for the rates."""
    out = []
    for seed, _, variants, _, _ in banked.replay(
        frames, cards, bank, seeds, rewrite=mix.rewrite
    ):
        for c in variants[banked.NEW].to_dict("records"):
            if eligible(c):
                mv, pips = mana(c["mana_cost"])
                out.append(
                    record(seed, mv, pips, c["rarity_name"], kinds(banked.rules(c)))
                )
    return out


def measure(reference, rows):
    """Matched rates of every kind against earlier print."""
    names = sorted(set().union(*(v for group in (reference, rows) for *_, v in group)))
    return compare(table(reference, names), table(rows, names))["rates"]


def fit(frames, cards, bank, train, found, kept, seeds=FIT_SEEDS, rounds=ROUNDS):
    """The weights after each round, and the rates each round started from."""
    reference = printed([r for r in cards if WINDOW <= r["year"] < audit.YEAR])
    effects = writable(kept)
    weights, history = {}, []
    for _ in range(rounds + 1):
        mix = Mix(train, found, kept, weights)
        rates = measure(reference, written(frames, cards, bank, mix, seeds))
        step = update(rates, effects)
        history.append(
            {
                effect: {
                    "printed": rates[EFFECT + effect]["printed"],
                    "generated": rates[EFFECT + effect]["generated"],
                    "weight": weights.get(effect, 1.0),
                }
                for effect in step
            }
        )
        # The last pass only measures what the fitted weights write.
        if len(history) <= rounds:
            weights = combine(weights, step)
    return weights, history


def replay(frames, cards, bank, plain, fitted, seeds=SEEDS):
    """The same drafts as the bank fills them, as the draw and as the weighted draw."""
    runs = [
        banked.replay(frames, cards, bank, seeds, rewrite=rewrite)
        for rewrite in (None, plain.rewrite, fitted.rewrite)
    ]
    for (seed, draw_seed, *first), *rest in zip(*runs, strict=True):
        parts = [first, *(found[2:] for found in rest)]
        yield (
            seed,
            draw_seed,
            *(
                {m: part[i][banked.NEW] for m, part in zip(TRIO, parts, strict=True)}
                for i in range(3)
            ),
        )


def fitting(weights, history):
    """Each fitted effect: print, what the draw wrote before and after, its weight."""
    out = {}
    for effect in sorted(weights):
        seen = [found[effect] for found in history if effect in found]
        out[effect] = {
            "printed": seen[0]["printed"],
            "before": seen[0]["generated"],
            "after": seen[-1]["generated"],
            "weight": weights[effect],
            "rounds": [found["weight"] for found in seen],
        }
    return out


def report(cards, samples, fallback, plain, fitted, train, weights, history):
    reference = printed([r for r in cards if r["year"] >= audit.YEAR])
    before = printed([r for r in cards if WINDOW <= r["year"] < audit.YEAR])
    rows = {m: banked.records(samples, m) for m in TRIO}
    rates, matched = mixed.census(reference, rows, TRIO)
    for period, group in (("earlier", before), ("later", reference)):
        for kind, rate in mixed.unmatched(group, rates).items():
            rates[kind][period] = rate
    repeats = banked.repeated(samples, PAIR)
    unread = {
        m: sum("card: unread text" in v for *_, v in found) for m, found in rows.items()
    }
    status = {"valid": True, "read back": unread[FITTED] == 0}
    return {
        "samples": {
            "printed": {
                "cards": len(reference),
                "sets": len({g for g, *_ in reference}),
            },
            "earlier": {
                "cards": len(before),
                "sets": len({g for g, *_ in before}),
            },
            "generated": {"cards": len(samples), "seeds": len(SEEDS)},
            "matched": matched,
            "rewritten": {
                "from_bank": sum(r["text"][BANK] != r["text"][FITTED] for r in samples),
                "from_mix": sum(r["text"][MIX] != r["text"][FITTED] for r in samples),
            },
        },
        "weights": {
            "seeds": [FIT_SEEDS.start, FIT_SEEDS.stop - 1],
            "window": [WINDOW, audit.YEAR - 1],
            "rounds": ROUNDS,
            "enough": ENOUGH,
            "step_limits": list(STEP),
            "total_limits": list(TOTAL),
            "effects": fitting(weights, history),
        },
        "draws": {
            MIX: {
                "creatures": plain.status["creatures"],
                "kept_the_redraw": plain.status["kept the redraw"],
                "by_role": mixed.draws(plain.own.status),
            },
            FITTED: {
                "creatures": fitted.status["creatures"],
                "kept_the_redraw": fitted.status["kept the redraw"],
                "tags_dropped": fitted.status["tags dropped"],
                "barred_role": fitted.status["creatures with a barred role"],
                "by_role": mixed.draws(fitted.own.status),
            },
        },
        "written": mixed.written(cards, train, samples, TRIO),
        "intervals": "estimate, p05, p95 from reweighting whole printed sets and seeds",
        "changes": "change is fitted minus bank, step is fitted minus mix, same seeds",
        "periods": "earlier and later are all printed creatures of the window and of"
        " the test period, not matched to generated slots",
        "kinds": rates,
        "listed": mixed.listed(rates, TRIO),
        "repeated_text": {
            "change": repeats,
            "step": banked.repeated(samples, STEP_PAIR),
        },
        "bodies": {
            "change": banked.bodies(samples, PAIR),
            "step": banked.bodies(samples, STEP_PAIR),
        },
        "body_fallbacks": {m: fallback[m] for m in TRIO},
        "unsupported_mechanics": {
            m: sum(r["unsupported"][m] for r in samples) for m in TRIO
        },
        "unread": unread,
        "decision": owned.decide(rates, repeats, status, PAIR, TARGETS),
        "examples": mixed.examples(samples, TRIO),
    }


def run(path, workers):
    cards = [r for r in catalogue(path)[2] if r["host"] == "Creature"]
    bank, train, found, kept = build(cards, banked.creature_types(path))
    weights, history = fit(drafts(FIT_SEEDS), cards, bank, train, found, kept)
    print("Fitted", weights, flush=True)
    plain, fitted = Mix(train, found, kept), Mix(train, found, kept, weights)
    made = list(replay(drafts(SEEDS), cards, bank, plain, fitted))
    samples = []
    fallback = Counter()
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for group, counts in pool.map(
            partial(banked.batch, pair=TRIO),
            [made[i::workers] for i in range(workers)],
        ):
            samples.extend(group)
            fallback.update(counts)
    samples.sort(key=lambda r: r["seed"])
    return report(cards, samples, fallback, plain, fitted, train, weights, history)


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
