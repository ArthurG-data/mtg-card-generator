"""Paired draft replay of the generator's own triggers redrawn from print."""

import argparse
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

from scripts import audit_color_generation as audit
from scripts import audit_paragraph_bank as banked
from scripts.audit_ability_census import printed
from scripts.audit_effect_distributions import catalogue
from scripts.audit_generator_budget import generate
from scripts.audit_rules_gap import Capture
from scripts.audit_set_mechanics import SEEDS, paragraphs_only
from scripts.creature_ability_counts import printed_rows
from scripts.own_triggers import COLLECTED, NEAR, ROLES, Own, role, standalone
from scripts.paragraph_bank import WINDOW, collect, portable

OLD, NEW = "bank", "own"
PAIR = (OLD, NEW)
# The two kinds the redraw is meant to repair, and one it must not harm.
TARGETS = ("effect: tap enemy", "effect: damage player")
STEADY = "effect: gain keyword"
TOP = 8


def build(cards, types):
    """The merged bank and the wider collection for the generator's own triggers."""
    bank, *_ = banked.build(cards, types)
    earlier = [r for r in cards if r["year"] < audit.YEAR]
    train = paragraphs_only([r for r in printed_rows(earlier) if not r["desc"].payload])
    found = list(collect((r for r in train if r["year"] >= WINDOW), COLLECTED))
    kept, dropped = portable(found, set(types))
    kept, more = standalone(kept)
    return bank, Own(found, kept), found, kept, dropped + more


def replay(frames, cards, bank, own, seeds=SEEDS):
    """The merged bank variant beside the same variant with its own triggers redrawn."""
    before = banked.replay(frames, cards, bank, seeds)
    after = banked.replay(frames, cards, bank, seeds, rewrite=own.redraw)
    for (seed, draw_seed, *a), (_, _, *b) in zip(before, after, strict=True):
        yield (
            seed,
            draw_seed,
            *(
                {OLD: x[banked.NEW], NEW: y[banked.NEW]}
                for x, y in zip(a, b, strict=True)
            ),
        )


def coverage(found, kept):
    """Printed paragraphs for each trigger and what the kept ones can write."""
    out = {}
    for at in ROLES.values():
        mix = Counter(p.does for p in found if role(p) == at)
        have = Counter(p.does for p in kept if role(p) == at)
        total = mix.total() or 1
        out[at] = {
            "paragraphs": mix.total(),
            "kept": have.total(),
            "distinct": len({p.text for p in kept if role(p) == at}),
            "effects": len(mix),
            "effects_kept": len(have),
            "mix_covered": round(100 * sum(mix[d] for d in have) / total, 1),
            "top": [
                {
                    "does": [effect for _, effect in d],
                    "printed": n,
                    "share": round(100 * n / total, 1),
                    "kept": have[d],
                }
                for d, n in mix.most_common(TOP)
            ],
        }
    return out


def draws(status):
    """The redraw's counters by trigger."""
    out = {}
    for at in ROLES.values():
        drawn = status[f"{at}: drawn"]
        missing = status[f"{at}: no paragraph fits"]
        out[at] = {
            "paragraphs": drawn + missing,
            "drawn": drawn,
            "kept the generator's line": missing,
            "no paragraph near the mana value": status[
                f"{at}: no paragraph near the mana value"
            ],
            "printed in another colour": status[f"{at}: printed in another colour"],
        }
    return out


def decide(found, repeats, status, pair=PAIR, wanted=TARGETS):
    """The plan's criteria. The merged rule plus one kind that must hold still."""
    result = banked.decide(found, repeats, status, pair, wanted)
    steady = found[STEADY]
    held = banked.closer(steady, pair) >= 0 or not banked.settled(steady["change"])
    result["steady"] = {
        "kind": STEADY,
        "closer": banked.closer(steady, pair),
        "change": steady["change"],
    }
    result["criteria"]["granting a keyword did not move away"] = held
    result["useful"] = all(result["criteria"].values())
    return result


def report(cards, samples, fallback, own, found, kept, dropped):
    reference = printed([r for r in cards if r["year"] >= audit.YEAR])
    old, new = banked.records(samples, OLD), banked.records(samples, NEW)
    rates, matched = banked.census(reference, old, new, PAIR)
    repeats = banked.repeated(samples, PAIR)
    unread = {
        m: sum("card: unread text" in v for *_, v in rows)
        for m, rows in ((OLD, old), (NEW, new))
    }
    status = {"valid": True, "read back": unread[NEW] == 0}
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
        "own": {
            "window": [WINDOW, audit.YEAR - 1],
            "near": NEAR,
            "collected": len(found),
            "kept": len(kept),
            "dropped": dict(dropped.most_common()),
            "coverage": coverage(found, kept),
            "paragraphs": own.status["own paragraphs"],
            "fixed_effects": own.status["fixed effects"],
            "other_structure": own.status["other structure"],
            "tags_dropped": own.status["tags dropped"],
            "draws": draws(own.status),
        },
        "intervals": "estimate, p05, p95 from reweighting whole printed sets and seeds",
        "kinds": rates,
        "listed": banked.listed(rates, PAIR),
        "repeated_text": repeats,
        "bodies": banked.bodies(samples, PAIR),
        "body_fallbacks": {m: fallback[m] for m in PAIR},
        "unsupported_mechanics": {
            m: sum(r["unsupported"][m] for r in samples) for m in PAIR
        },
        "unread": unread,
        "decision": decide(rates, repeats, status),
        "examples": banked.examples(samples, PAIR),
    }


def run(path, workers):
    cards = [r for r in catalogue(path)[2] if r["host"] == "Creature"]
    bank, own, found, kept, dropped = build(cards, banked.creature_types(path))
    capture = Capture()
    _, status, _ = generate(SEEDS, builders={"current": capture})
    if status["current_valid"] != len(SEEDS):
        raise ValueError(status)
    drafts = list(replay(capture.frames, cards, bank, own))
    samples = []
    fallback = Counter()
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for group, counts in pool.map(
            partial(banked.batch, pair=PAIR),
            [drafts[i::workers] for i in range(workers)],
        ):
            samples.extend(group)
            fallback.update(counts)
    samples.sort(key=lambda r: r["seed"])
    return report(cards, samples, fallback, own, found, kept, dropped)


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
