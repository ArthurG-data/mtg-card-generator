"""Paired draft replay of the mix of triggers drawn from print."""

import argparse
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

from scripts import audit_color_generation as audit
from scripts import audit_own_triggers as owned
from scripts import audit_paragraph_bank as banked
from scripts.audit_ability_census import COMMON, printed, table
from scripts.audit_ability_distribution import compare
from scripts.audit_effect_distributions import catalogue
from scripts.audit_generator_budget import generate
from scripts.audit_rules_gap import Capture
from scripts.audit_set_mechanics import SEEDS, paragraphs_only
from scripts.creature_ability_counts import printed_rows
from scripts.paragraph_bank import WINDOW
from scripts.trigger_mix import ENTERS, ROLES, STATIC, Mix
from scripts.trigger_mix import roles as paragraph_roles

BANK, OWN, MIX = "bank", "own", "mix"
TRIO = (BANK, OWN, MIX)
# The decision compares the merged bank variant with the new draw.
PAIR = (BANK, MIX)
# What the new draw adds to the redraw of the generator's own triggers.
STEP = (OWN, MIX)
TARGETS = (*owned.TARGETS, "timing: activated")
# The count pilot's choices that leave a paragraph beside the entry trigger.
STATES = {
    (1, False): "one paragraph",
    (2, False): "two or more paragraphs",
    (2, True): "entry trigger and more",
}
NAMES = {STATIC: "static"}
# Effects whose share among kept paragraphs is compared with all printed ones.
WATCHED = {"boost": "pump itself", "keyword": "gain keyword"}
TOP = 8
EXAMPLES = 12


def name(at):
    return NAMES.get(at, at)


def build(cards, types):
    """The merged bank, the redraw of the last study and the new draw."""
    bank, own, found, kept, _ = owned.build(cards, types)
    earlier = [r for r in cards if r["year"] < audit.YEAR]
    train = paragraphs_only([r for r in printed_rows(earlier) if not r["desc"].payload])
    recent = [r for r in train if r["year"] >= WINDOW]
    return bank, own, Mix(recent, found, kept), recent


def replay(frames, cards, bank, own, mix, seeds=SEEDS):
    """The same drafts as the bank fills them, as the redraw and as the new draw."""
    runs = [
        banked.replay(frames, cards, bank, seeds, rewrite=rewrite)
        for rewrite in (None, own.redraw, mix.rewrite)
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


def census(reference, rows, trio=TRIO):
    """Matched rates and gaps of the three variants, and the two paired changes."""
    first, second, last = trio
    names = sorted(
        set().union(*(v for group in (reference, *rows.values()) for *_, v in group))
    )
    left = table(reference, names)
    checks = {m: compare(left, table(found, names)) for m, found in rows.items()}
    seen = Counter(key for _, key, _ in reference)
    cells = {key for _, key, _ in rows[first] if seen[key] >= 5}
    change = banked.paired(rows[first], rows[last], cells, names)
    step = banked.paired(rows[second], rows[last], cells, names)
    out = {}
    for kind in names:
        out[kind] = {
            "family": kind.partition(": ")[0],
            "printed": checks[first]["rates"][kind]["printed"],
            "change": change[kind],
            "step": step[kind],
        }
        for m in trio:
            out[kind][m] = checks[m]["rates"][kind]["generated"]
            out[kind][f"{m}_gap"] = checks[m]["rates"][kind]["gap_90"]
    return out, {k: checks[first][k] for k in ("cells", "printed", "generated")}


def unmatched(reference, names):
    """Creatures per 100 with each kind among all printed creatures of a period."""
    seen = Counter(k for *_, found in reference for k in found)
    return {k: round(100 * seen[k] / len(reference), 3) for k in names}


def listed(found, trio=TRIO):
    """Kinds common in print or in a variant, without the pooled rows."""
    return sorted(
        (
            k
            for k, v in found.items()
            if not k.endswith(": any")
            and max(v["printed"], *(v[m] for m in trio)) >= COMMON
        ),
        key=lambda k: -found[k]["printed"],
    )


def roles(mix):
    """What print puts beside the entry trigger and what the draw wrote."""
    out = {}
    for state, label in STATES.items():
        pool = mix.table.pool[state]
        wrote = mix.drawn[state]
        total = wrote.total() or 1
        out[label] = {
            "printed_creatures": pool.total(),
            "printed": {name(at): n for at, n in mix.table.shares(state).items()},
            "drawn_paragraphs": wrote.total(),
            "drawn": {name(at): round(100 * wrote[at] / total, 1) for at in ROLES},
            "top": [
                {"roles": [name(at) for at in found], "creatures": n}
                for found, n in pool.most_common(TOP)
            ],
        }
    return out


def shares(texts):
    """Roles of the paragraphs beside the entry trigger, per 100 of them."""
    seen = Counter(at for text in texts for at in paragraph_roles(text) if at != ENTERS)
    total = seen.total() or 1
    out = {name(at): round(100 * seen[at] / total, 1) for at in ROLES}
    return {**out, "none": round(100 * seen[None] / total, 1), "paragraphs": total}


def written(cards, train, samples, trio=TRIO):
    """Those shares in print before and after, and on the creatures the draw changed."""
    fresh = printed_rows([r for r in cards if r["year"] >= audit.YEAR])
    rows = [r for r in samples if r["text"][trio[0]] != r["text"][trio[-1]]]
    return {
        "earlier": shares(r["text"] for r in train),
        "printed": shares(r["text"] for r in fresh if not r["desc"].payload),
        **{m: shares(r["text"][m] for r in rows) for m in trio},
    }


def selection(source):
    """Share of the watched effects among printed paragraphs and among kept ones."""
    out = {}
    for at in (ENTERS, *ROLES):
        every, have = source.whole[at], Counter(p.does for p in source.kept[at])
        out[name(at)] = {"collected": every.total(), "kept": have.total()}
        for label, effect in WATCHED.items():
            for which, mix in (("collected", every), ("kept", have)):
                hits = sum(n for d, n in mix.items() if effect in {e for _, e in d})
                out[name(at)][f"{label}_{which}"] = round(
                    100 * hits / (mix.total() or 1), 1
                )
    return out


def draws(status):
    """The draw's counters by role."""
    out = {}
    for at in (ENTERS, *ROLES):
        drawn = status[f"{at}: drawn"]
        missing = status[f"{at}: no paragraph fits"]
        out[name(at)] = {
            "paragraphs": drawn + missing,
            "drawn": drawn,
            "no paragraph fits": missing,
            "no paragraph near the mana value": status[
                f"{at}: no paragraph near the mana value"
            ],
            "printed in another colour": status[f"{at}: printed in another colour"],
        }
    return out


def examples(samples, trio=TRIO):
    """The first creatures the new draw changed, with all three texts."""
    out = []
    for r in samples:
        if r["text"][trio[1]] != r["text"][trio[2]] and len(out) < EXAMPLES:
            out.append(
                {
                    "seed": r["seed"],
                    "cost": r["cost"],
                    **{m: r["text"][m] for m in trio},
                    **{f"{m}_body": r["body"][m] for m in trio},
                }
            )
    return out


def report(cards, samples, fallback, own, mix, train):
    reference = printed([r for r in cards if r["year"] >= audit.YEAR])
    before = printed([r for r in cards if WINDOW <= r["year"] < audit.YEAR])
    rows = {m: banked.records(samples, m) for m in TRIO}
    rates, matched = census(reference, rows)
    for period, group in (("earlier", before), ("later", reference)):
        for kind, rate in unmatched(group, rates).items():
            rates[kind][period] = rate
    repeats = banked.repeated(samples, PAIR)
    unread = {
        m: sum("card: unread text" in v for *_, v in found) for m, found in rows.items()
    }
    status = {"valid": True, "read back": unread[MIX] == 0}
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
                "from_bank": sum(r["text"][BANK] != r["text"][MIX] for r in samples),
                "from_own": sum(r["text"][OWN] != r["text"][MIX] for r in samples),
            },
        },
        "table": {
            "window": [WINDOW, audit.YEAR - 1],
            "creatures": len(train),
            "left_out": dict(mix.table.left_out.most_common()),
            "states": roles(mix),
        },
        "mix": {
            "creatures": mix.status["creatures"],
            "kept_the_redraw": mix.status["kept the redraw"],
            "barred_role": mix.status["creatures with a barred role"],
            "tags_dropped": mix.status["tags dropped"],
            "draws": draws(mix.own.status),
        },
        "written": written(cards, train, samples),
        "selection": selection(mix.own),
        "own": {
            "paragraphs": own.status["own paragraphs"],
            "tags_dropped": own.status["tags dropped"],
        },
        "intervals": "estimate, p05, p95 from reweighting whole printed sets and seeds",
        "changes": "change is mix minus bank, step is mix minus own, on the same seeds",
        "periods": "earlier and later are all printed creatures of the window and of"
        " the test period, not matched to generated slots",
        "kinds": rates,
        "listed": listed(rates),
        "repeated_text": {
            "change": repeats,
            "step": banked.repeated(samples, STEP),
        },
        "bodies": {
            "change": banked.bodies(samples, PAIR),
            "step": banked.bodies(samples, STEP),
        },
        "body_fallbacks": {m: fallback[m] for m in TRIO},
        "unsupported_mechanics": {
            m: sum(r["unsupported"][m] for r in samples) for m in TRIO
        },
        "unread": unread,
        "decision": owned.decide(rates, repeats, status, PAIR, TARGETS),
        "examples": examples(samples),
    }


def run(path, workers):
    cards = [r for r in catalogue(path)[2] if r["host"] == "Creature"]
    bank, own, mix, train = build(cards, banked.creature_types(path))
    capture = Capture()
    _, status, _ = generate(SEEDS, builders={"current": capture})
    if status["current_valid"] != len(SEEDS):
        raise ValueError(status)
    drafts = list(replay(capture.frames, cards, bank, own, mix))
    samples = []
    fallback = Counter()
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for group, counts in pool.map(
            partial(banked.batch, pair=TRIO),
            [drafts[i::workers] for i in range(workers)],
        ):
            samples.extend(group)
            fallback.update(counts)
    samples.sort(key=lambda r: r["seed"])
    return report(cards, samples, fallback, own, mix, train)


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
