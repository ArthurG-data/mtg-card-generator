"""Paired draft replay with the listed effects drawn from print."""

import argparse
import json
from collections import Counter
from pathlib import Path

import numpy as np

from models.rules_core import keyword_line
from scripts import audit_color_generation as audit
from scripts import audit_effect_weights as single
from scripts import audit_own_triggers as owned
from scripts import audit_pair_weights as paired
from scripts import audit_pair_weights_confirmation as confirmation
from scripts import audit_paragraph_bank as banked
from scripts import audit_trigger_mix as mixed
from scripts.audit_ability_census import printed
from scripts.audit_effect_distributions import catalogue
from scripts.audit_set_mechanics import paragraphs_only
from scripts.creature_ability_counts import printed_rows
from scripts.listed_effects import (
    Listed,
    collect,
    composed,
    families,
    label,
    masked,
    masked_wide,
    named,
)
from scripts.own_triggers import Memory, standalone
from scripts.pair_weights import saved
from scripts.paragraph_bank import WINDOW, portable
from scripts.trigger_mix import Mix

ROOT = Path(__file__).resolve().parents[1]
SETS = {"first": range(521, 561), "second": range(561, 601)}
# The second test: drafts the draw had not seen, under the rule as revised.
AGAIN = {"third": range(601, 641), "fourth": range(641, 681)}
PAIRED, LISTED, FULL = "paired", "listed", "full"
TRIO = (PAIRED, LISTED, FULL)
NEW = (LISTED, FULL)
TARGETS = ("effect: grow itself", "effect: grow others")
SHARED = "creatures sharing a paragraph fell"


def build(cards, types, strict=False, tokens=False):
    """The merged bank and draw, and the paragraphs with a listed effect.

    `strict` composes only sound triggers. `tokens` also keeps paragraphs that
    create an artifact token the rules define.
    """
    bank, train, found, kept = single.build(cards, types)
    earlier = [r for r in printed_rows(cards) if WINDOW <= r["year"] < audit.YEAR]
    seen = list(collect(paragraphs_only(earlier)))
    mask = masked_wide if tokens else masked
    held, dropped = portable(seen, set(types), payload=True, mask=mask)
    held, more = standalone([p._replace(text=named(p.text)) for p in held])
    # Clauses may come from paragraphs whose lead is too rare to keep whole.
    loose, _ = portable(seen, set(types), payload=True, mask=mask, lead_sets=1)
    loose, _ = standalone([p._replace(text=named(p.text)) for p in loose])
    made = composed([*kept, *held], loose, seen, strict=strict)
    return (bank, train, found, kept, seen, held, made), dropped + more


def draws(parts, variant, weights, back_off=False):
    """The draw of the editable creatures and the draw of the listed ones, if any."""
    _, train, found, kept, seen, held, made = parts
    mix = Mix(train, found, kept, weights)
    if variant == PAIRED:
        return mix, None
    listed = Listed(seen, held, made, back_off=back_off)
    listed.memory = Memory()
    if variant == FULL:
        mix.own.memory = mix.spare.memory = listed.memory
    return mix, listed


def texts(frames, cards, parts, made, seeds):
    """One variant of the drafts as text, set by set."""
    mix, listed = made
    hook = listed.rewrite if listed else None
    return banked.replay(
        frames, cards, parts[0], seeds, rewrite=mix.rewrite, listed=hook
    )


def replay(frames, cards, parts, made, seeds):
    """The same drafts under the three variants."""
    runs = [texts(frames, cards, parts, made[m], seeds) for m in TRIO]
    for (seed, draw_seed, *head), *rest in zip(*runs, strict=True):
        groups = [head, *(found[2:] for found in rest)]
        yield (
            seed,
            draw_seed,
            *(
                {m: part[i][banked.NEW] for m, part in zip(TRIO, groups, strict=True)}
                for i in range(3)
            ),
        )


def paragraphs(text):
    return {
        line.strip().lower()
        for line in text.splitlines()
        if line.strip() and keyword_line(line.strip().lower()) is None
    }


def sharing(groups):
    """For each set: creatures with a paragraph, and those sharing one in the set."""
    out = []
    for found in groups:
        seen = Counter(p for text in found for p in paragraphs(text))
        with_one = [paragraphs(text) for text in found if paragraphs(text)]
        out.append(
            (len(with_one), sum(any(seen[p] > 1 for p in ps) for ps in with_one))
        )
    return np.array(out, float)


def shared(samples, pair):
    """Creatures per 100 sharing a paragraph with another of their set, and the change."""
    seeds = sorted({r["seed"] for r in samples})
    totals = np.concatenate(
        [
            sharing(
                [r["text"][m] for r in samples if r["seed"] == seed] for seed in seeds
            )
            for m in pair
        ],
        axis=1,
    )

    def rates(t):
        return 100 * np.stack((t[..., 1] / t[..., 0], t[..., 3] / t[..., 2]), axis=-1)

    base, drawn = rates(totals.sum(0)), rates(banked.seed_draws(totals))
    return {
        pair[0]: round(float(base[0]), 3),
        pair[1]: round(float(base[1]), 3),
        "change": banked.interval(base[1] - base[0], drawn[:, 1] - drawn[:, 0]),
    }


def printed_sharing(cards):
    """The same share in each printed set of the test period, pooled."""
    groups = {}
    for r in cards:
        if r["year"] >= audit.YEAR:
            groups.setdefault(r["set"], []).append(r["text"])
    found = sharing(groups.values()).sum(0)
    return round(100 * found[1] / found[0], 3)


def decide(rates, samples, pair, steady=True):
    """The plan's criteria for one variant against the paired draw.

    The first rule holds granting a keyword still. The second judges it with the
    other common kinds.
    """
    repeats = banked.repeated(samples, pair)
    unread = sum("card: unread text" in v for *_, v in banked.records(samples, pair[1]))
    status = {"valid": True, "read back": unread == 0}
    rule = owned.decide if steady else banked.decide
    result = rule(rates, repeats, status, pair, TARGETS)
    share = shared(samples, pair)
    result["criteria"][SHARED] = share["change"][2] < 0
    result["useful"] = all(result["criteria"].values())
    return result, repeats, share, unread


def measured(cards, samples, fallback, made, steady=True):
    """One set of drafts: the census, both decisions and the checks."""
    reference = printed([r for r in cards if r["year"] >= audit.YEAR])
    rows = {m: banked.records(samples, m) for m in TRIO}
    out = {"variants": {}}
    for new in NEW:
        other = next(m for m in NEW if m != new)
        rates, matched = mixed.census(reference, rows, (PAIRED, other, new))
        decision, repeats, share, unread = decide(rates, samples, (PAIRED, new), steady)
        out["matched"] = matched
        out["variants"][new] = {
            "kinds": rates,
            "listed": mixed.listed(rates, (PAIRED, other, new)),
            "decision": decision,
            "repeated_text": repeats,
            "sharing": share,
            "bodies": banked.bodies(samples, (PAIRED, new)),
            "unread": unread,
            "rewritten": sum(r["text"][PAIRED] != r["text"][new] for r in samples),
            "draw": dict(sorted(made[new][1].status.items())),
        }
    out["generated"] = {
        "cards": len(samples),
        "seeds": len({r["seed"] for r in samples}),
    }
    out["body_fallbacks"] = {m: fallback[m] for m in TRIO}
    out["unsupported_mechanics"] = {
        m: sum(r["unsupported"][m] for r in samples) for m in TRIO
    }
    # The first creatures the listed draw changed.
    out["examples"] = mixed.examples(samples, (FULL, PAIRED, LISTED))[:12]
    return out


def bank_report(parts, dropped):
    *_, seen, held, made = parts
    printed_, kept, wrote = Counter(), Counter(), Counter()
    for p in seen:
        printed_[label(families(p.text))] += 1
    for p in held:
        kept[label(families(p.text))] += 1
    for text in {p.text for p in made}:
        wrote[label(families(text))] += 1
    return {
        "paragraphs": len(seen),
        "kept": len(held),
        "distinct": len({p.text for p in held}),
        "composed": len({p.text for p in made}),
        "dropped": dict(sorted(dropped.items())),
        "effects": {
            key: {
                "printed": n,
                "kept": kept[key],
                "distinct": len(
                    {p.text for p in held if label(families(p.text)) == key}
                ),
                "composed": wrote[key],
            }
            for key, n in printed_.most_common()
        },
    }


def agreed(found):
    """Each variant's verdict. A criterion must hold on every set of drafts."""
    criteria = next(iter(found.values()))["variants"][LISTED]["decision"]["criteria"]
    out = {}
    for v in NEW:
        held = {
            c: {k: found[k]["variants"][v]["decision"]["criteria"][c] for k in found}
            for c in criteria
        }
        failed = [c for c, by_set in held.items() if not all(by_set.values())]
        out[v] = {"criteria": held, "failed": failed, "useful": not failed}
    return out


def run(path, workers, sets=None, steady=True):
    sets = sets or SETS
    cards = [r for r in catalogue(path)[2] if r["host"] == "Creature"]
    parts, dropped = build(cards, banked.creature_types(path))
    weights = confirmation.weights(confirmation.first())
    out = {
        "bank": bank_report(parts, dropped),
        "weights": {"source": confirmation.FIRST, "values": saved(weights)},
        "printed_sharing": printed_sharing(cards),
        "sets": {},
    }
    for key, seeds in sets.items():
        made = {m: draws(parts, m, weights) for m in TRIO}
        found = list(replay(single.drafts(seeds), cards, parts, made, seeds))
        samples, fallback = paired.redrawn(found, workers, TRIO)
        out["sets"][key] = {
            "seeds": [seeds.start, seeds.stop - 1],
            **measured(cards, samples, fallback, made, steady),
        }
        print("Measured", key, flush=True)
    out["decision"] = agreed(out["sets"])
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--seeds", type=int, nargs=2, metavar=("FROM", "TO"))
    parser.add_argument("--again", action="store_true", help="run the second test")
    args = parser.parse_args()
    chosen = AGAIN if args.again else None
    if args.seeds:
        chosen = {"check": range(args.seeds[0], args.seeds[1] + 1)}
    args.out.write_text(
        json.dumps(
            run(args.catalog, args.workers, chosen, steady=not args.again),
            sort_keys=True,
            indent=2,
            allow_nan=False,
        )
        + "\n"
    )
