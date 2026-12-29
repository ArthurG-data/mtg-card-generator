"""Draft replay of the listed draw with sound composed triggers, and with more to write."""

import argparse
import json
from pathlib import Path

from scripts import audit_color_generation as audit
from scripts import audit_effect_weights as single
from scripts import audit_listed_effects as first
from scripts import audit_pair_weights as paired
from scripts import audit_pair_weights_confirmation as confirmation
from scripts import audit_paragraph_bank as banked
from scripts import audit_trigger_mix as mixed
from scripts.audit_ability_census import printed
from scripts.audit_effect_distributions import catalogue
from scripts.pair_weights import saved

FIT = {"fit": range(481, 521)}
SETS = {"first": range(681, 721), "second": range(721, 761)}
PAIRED, SOUND, WIDER = first.PAIRED, "sound", "wider"
TRIO = (PAIRED, SOUND, WIDER)
NEW = (SOUND, WIDER)
# What the wider draw must bring closer to print than the sound draw does.
MORE = ("effect: make artifact", "effect: make creature")
WROTE = "creating an artifact and a creature closer than the sound draw"


def draws(sound, wide, variant, weights):
    """Each variant's bank and draws. The listed draws share their memory."""
    if variant == PAIRED:
        return sound, first.draws(sound, PAIRED, weights)
    parts = wide if variant == WIDER else sound
    return parts, first.draws(parts, first.FULL, weights, back_off=variant == WIDER)


def replay(frames, cards, made, seeds):
    """The same drafts under the three variants."""
    runs = [first.texts(frames, cards, *made[m], seeds) for m in TRIO]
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


def more(rates):
    """Whether the wider draw is closer to print than the sound draw where it adds."""
    return {
        k: {
            "closer": banked.closer(
                {**rates[k], "change": rates[k]["step"]}, (SOUND, WIDER)
            ),
            "step": rates[k]["step"],
            "passed": abs(rates[k][f"{WIDER}_gap"][0])
            < abs(rates[k][f"{SOUND}_gap"][0])
            and banked.settled(rates[k]["step"]),
        }
        for k in MORE
    }


def decide(rates, samples, new):
    """The rule of the second test against the paired draw, and one more for "wider"."""
    result, repeats, share, unread = first.decide(
        rates, samples, (PAIRED, new), steady=False
    )
    if new == WIDER:
        result["more"] = more(rates)
        result["criteria"][WROTE] = all(v["passed"] for v in result["more"].values())
        result["useful"] = all(result["criteria"].values())
    return result, repeats, share, unread


def written(status):
    """Paragraphs with a listed effect, and what the draw did with each."""
    return {
        "paragraphs": status["paragraphs"],
        "rewritten": status["rewritten"],
        "wrote a part": sum(n for k, n in status.items() if "wrote a part" in k),
        "nothing kept does it": sum(n for k, n in status.items() if "no kept" in k),
        "not read back": status["kept the generator's paragraph"],
        "repeated within the set": sum(n for k, n in status.items() if "repeated" in k),
    }


def measured(cards, samples, fallback, made):
    """One set of drafts: the census, both decisions and the checks."""
    reference = printed([r for r in cards if r["year"] >= audit.YEAR])
    rows = {m: banked.records(samples, m) for m in TRIO}
    out = {"variants": {}, "written": {}}
    for new in NEW:
        other = next(m for m in NEW if m != new)
        rates, matched = mixed.census(reference, rows, (PAIRED, other, new))
        decision, repeats, share, unread = decide(rates, samples, new)
        status = made[new][1][1].status
        out["matched"] = matched
        out["written"][new] = written(status)
        out["variants"][new] = {
            "kinds": rates,
            "listed": mixed.listed(rates, (PAIRED, other, new)),
            "decision": decision,
            "repeated_text": repeats,
            "sharing": share,
            "bodies": banked.bodies(samples, (PAIRED, new)),
            "unread": unread,
            "rewritten": sum(r["text"][PAIRED] != r["text"][new] for r in samples),
            "draw": dict(sorted(status.items())),
        }
    out["generated"] = {
        "cards": len(samples),
        "seeds": len({r["seed"] for r in samples}),
    }
    out["body_fallbacks"] = {m: fallback[m] for m in TRIO}
    out["unsupported_mechanics"] = {
        m: sum(r["unsupported"][m] for r in samples) for m in TRIO
    }
    # The first creatures the wider draw writes otherwise than the sound draw.
    out["examples"] = mixed.examples(samples, (PAIRED, SOUND, WIDER))[:12]
    return out


def agreed(found):
    """Each variant's verdict. A criterion must hold on every set of drafts."""
    out = {}
    for v in NEW:
        first_set = next(iter(found.values()))
        criteria = first_set["variants"][v]["decision"]["criteria"]
        held = {
            c: {k: found[k]["variants"][v]["decision"]["criteria"][c] for k in found}
            for c in criteria
        }
        failed = [c for c, by_set in held.items() if not all(by_set.values())]
        out[v] = {"criteria": held, "failed": failed, "useful": not failed}
    return out


def run(path, workers, sets=None):
    sets = sets or SETS
    cards = [r for r in catalogue(path)[2] if r["host"] == "Creature"]
    types = banked.creature_types(path)
    sound, dropped = first.build(cards, types, strict=True)
    wide, lost = first.build(cards, types, strict=True, tokens=True)
    weights = confirmation.weights(confirmation.first())
    out = {
        "bank": {
            SOUND: first.bank_report(sound, dropped),
            WIDER: first.bank_report(wide, lost),
        },
        "weights": {"source": confirmation.FIRST, "values": saved(weights)},
        "printed_sharing": first.printed_sharing(cards),
        "sets": {},
    }
    for key, seeds in sets.items():
        made = {m: draws(sound, wide, m, weights) for m in TRIO}
        found = list(replay(single.drafts(seeds), cards, made, seeds))
        samples, fallback = paired.redrawn(found, workers, TRIO)
        out["sets"][key] = {
            "seeds": [seeds.start, seeds.stop - 1],
            **measured(cards, samples, fallback, made),
        }
        print("Measured", key, flush=True)
    out["decision"] = agreed(out["sets"])
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--fit", action="store_true", help="run on the fit drafts")
    args = parser.parse_args()
    args.out.write_text(
        json.dumps(
            run(args.catalog, args.workers, FIT if args.fit else None),
            sort_keys=True,
            indent=2,
            allow_nan=False,
        )
        + "\n"
    )
