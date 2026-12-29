"""Paired draft replay of the trigger draw with weights per timing and effect."""

import argparse
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

from models.vanilla_budget import mana
from scripts import audit_color_generation as audit
from scripts import audit_effect_weights as single
from scripts import audit_own_triggers as owned
from scripts import audit_paragraph_bank as banked
from scripts import audit_trigger_mix as mixed
from scripts.audit_ability_census import kinds, printed
from scripts.audit_ability_distribution import record
from scripts.audit_creature_ability_counts import editable
from scripts.audit_effect_distributions import catalogue
from scripts.audit_linked_creature_effects import eligible
from scripts.audit_set_mechanics import SEEDS
from scripts.effect_weights import ENOUGH, ROUNDS, STEP, TOTAL, combine
from scripts.pair_weights import label, name, saved, units, update
from scripts.paragraph_bank import WINDOW
from scripts.trigger_mix import Mix

ROOT = Path(__file__).resolve().parents[1]
FIT_SEEDS = single.FIT_SEEDS
BANK, FITTED, PAIRED = "bank", "fitted", "paired"
TRIO = (BANK, FITTED, PAIRED)
# The decision compares the merged bank variant with the new weights.
PAIR = (BANK, PAIRED)
# What a weight per timing and effect adds to a weight per effect.
STEP_PAIR = (FITTED, PAIRED)
TARGETS = mixed.TARGETS


def last_weights():
    """The weights per effect that the last study saved."""
    found = json.loads((ROOT / "data/effect_weights_v1.json").read_bytes())
    return {k: v["weight"] for k, v in found["weights"]["effects"].items()}


def written(frames, cards, bank, mix, seeds):
    """Census records of the draw's texts, and the same with only what it may write."""
    whole, own = [], []
    made = banked.replay(frames, cards, bank, seeds, rewrite=mix.rewrite)
    for (seed, _, variants, _, _), (frame, _) in zip(made, frames, strict=True):
        for c, new in zip(
            frame.to_dict("records"),
            variants[banked.NEW].to_dict("records"),
            strict=True,
        ):
            if not eligible(c):
                continue
            mv, pips = mana(c["mana_cost"])
            found = kinds(banked.rules(new))
            whole.append(record(seed, mv, pips, c["rarity_name"], found))
            own.append(
                record(
                    seed, mv, pips, c["rarity_name"], found if editable(c) else set()
                )
            )
    return whole, own


def fit(frames, cards, bank, train, found, kept, seeds=FIT_SEEDS, rounds=ROUNDS):
    """The weights after each round, and the rates each round started from."""
    reference = printed([r for r in cards if WINDOW <= r["year"] < audit.YEAR])
    wanted = units(kept)
    weights, history = {}, []
    for _ in range(rounds + 1):
        mix = Mix(train, found, kept, weights)
        whole, own = written(frames, cards, bank, mix, seeds)
        rates, part = single.measure(reference, whole), single.measure(reference, own)
        step = update(rates, part, wanted)
        history.append(
            {
                unit: {
                    "printed": rates[name(unit)]["printed"],
                    "generated": rates[name(unit)]["generated"],
                    "own": part[name(unit)]["generated"],
                    "weight": weights.get(unit, 1.0),
                }
                for unit in step
            }
        )
        # The last pass only measures what the fitted weights write.
        if len(history) <= rounds:
            weights = combine(weights, step)
    return weights, history


def fitting(weights, history):
    """Each fitted pair or effect: print, the draw before and after, its weight."""
    out = {}
    for unit in sorted(weights, key=name):
        seen = [found[unit] for found in history if unit in found]
        out[label(unit)] = {
            "pair": not isinstance(unit, str),
            "printed": seen[0]["printed"],
            "before": seen[0]["generated"],
            "after": seen[-1]["generated"],
            "own_before": seen[0]["own"],
            "own_after": seen[-1]["own"],
            "weight": weights[unit],
            "rounds": [found["weight"] for found in seen],
        }
    return out


def replay(frames, cards, bank, first, second, seeds=SEEDS):
    """The same drafts as the bank fills them and as each weighted draw writes them."""
    runs = [
        banked.replay(frames, cards, bank, seeds, rewrite=rewrite)
        for rewrite in (None, first.rewrite, second.rewrite)
    ]
    for (seed, draw_seed, *head), *rest in zip(*runs, strict=True):
        parts = [head, *(found[2:] for found in rest)]
        yield (
            seed,
            draw_seed,
            *(
                {m: part[i][banked.NEW] for m, part in zip(TRIO, parts, strict=True)}
                for i in range(3)
            ),
        )


def measured(cards, samples, fallback, first, second, train, seeds=SEEDS):
    """Everything the replay shows. The weights are reported beside it."""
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
    status = {"valid": True, "read back": unread[PAIRED] == 0}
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
            "generated": {"cards": len(samples), "seeds": len(seeds)},
            "matched": matched,
            "rewritten": {
                "from_bank": sum(r["text"][BANK] != r["text"][PAIRED] for r in samples),
                "from_fitted": sum(
                    r["text"][FITTED] != r["text"][PAIRED] for r in samples
                ),
            },
        },
        "draws": {
            m: {
                "creatures": made.status["creatures"],
                "kept_the_redraw": made.status["kept the redraw"],
                "tags_dropped": made.status["tags dropped"],
                "barred_role": made.status["creatures with a barred role"],
                "by_role": mixed.draws(made.own.status),
            }
            for m, made in ((FITTED, first), (PAIRED, second))
        },
        "written": mixed.written(cards, train, samples, TRIO),
        "intervals": "estimate, p05, p95 from reweighting whole printed sets and seeds",
        "changes": "change is paired minus bank, step is paired minus fitted, same seeds",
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


def report(cards, samples, fallback, first, second, train, weights, history):
    return {
        **measured(cards, samples, fallback, first, second, train),
        "weights": {
            "seeds": [FIT_SEEDS.start, FIT_SEEDS.stop - 1],
            "window": [WINDOW, audit.YEAR - 1],
            "rounds": ROUNDS,
            "enough": ENOUGH,
            "step_limits": list(STEP),
            "total_limits": list(TOTAL),
            "fitted": fitting(weights, history),
            "values": saved(weights),
        },
    }


def redrawn(made, workers, trio=TRIO):
    """Redraw the bodies of every variant and validate every set."""
    samples = []
    fallback = Counter()
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for group, counts in pool.map(
            partial(banked.batch, pair=trio),
            [made[i::workers] for i in range(workers)],
        ):
            samples.extend(group)
            fallback.update(counts)
    samples.sort(key=lambda r: r["seed"])
    return samples, fallback


def run(path, workers):
    cards = [r for r in catalogue(path)[2] if r["host"] == "Creature"]
    bank, train, found, kept = single.build(cards, banked.creature_types(path))
    weights, history = fit(single.drafts(FIT_SEEDS), cards, bank, train, found, kept)
    print("Fitted", saved(weights), flush=True)
    first = Mix(train, found, kept, last_weights())
    second = Mix(train, found, kept, weights)
    made = list(replay(single.drafts(SEEDS), cards, bank, first, second))
    samples, fallback = redrawn(made, workers)
    return report(cards, samples, fallback, first, second, train, weights, history)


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
