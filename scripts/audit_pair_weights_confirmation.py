"""Replay the saved weights per timing and effect on drafts no study has used."""

import argparse
import json
from pathlib import Path

from scripts import audit_effect_weights as single
from scripts import audit_pair_weights as paired
from scripts import audit_paragraph_bank as banked
from scripts.audit_effect_distributions import catalogue
from scripts.pair_weights import loaded, saved
from scripts.trigger_mix import Mix

ROOT = Path(__file__).resolve().parents[1]
FIRST = "data/pair_weights_v1.json"
SEEDS = range(561, 601)
PAIR = paired.PAIR
SETS = ("first", "second")


def first():
    """The saved results of the study that fitted the weights."""
    return json.loads((ROOT / FIRST).read_bytes())


def weights(found):
    """The weights as the last study saved them. Nothing is fitted here."""
    return loaded(found["weights"]["values"])


def away(found, pair=PAIR):
    """How far a kind moved away from print. Negative is closer."""
    return -banked.closer(found, pair)


def judged(found):
    """Kinds that the rule compares with its allowance, and its targets."""
    decision = found["decision"]
    names = {*banked.listed(found["kinds"], PAIR), decision["steady"]["kind"]}
    return names | set(decision["targets"])


def beside(old, new):
    """Each kind that either set of drafts judges, on both sets."""
    names = judged(old) | judged(new)
    return {
        name: {
            key: {
                "printed": found["kinds"][name]["printed"],
                **{m: found["kinds"][name][m] for m in PAIR},
                "gap": found["kinds"][name][f"{PAIR[1]}_gap"],
                "change": found["kinds"][name]["change"],
                "away": away(found["kinds"][name]),
            }
            for key, found in zip(SETS, (old, new), strict=True)
            if name in found["kinds"]
        }
        for name in sorted(names)
    }


def confirmed(old, new):
    """Each criterion on both sets of drafts. All must hold on both."""
    criteria = {
        name: {
            key: found["decision"]["criteria"][name]
            for key, found in zip(SETS, (old, new), strict=True)
        }
        for name in sorted(new["decision"]["criteria"])
    }
    return {
        "criteria": criteria,
        "failed": [k for k, v in criteria.items() if not all(v.values())],
        "confirmed": all(all(v.values()) for v in criteria.values()),
    }


def run(path, workers, seeds=SEEDS):
    old = first()
    cards = [r for r in catalogue(path)[2] if r["host"] == "Creature"]
    bank, train, found, kept = single.build(cards, banked.creature_types(path))
    values = weights(old)
    one = Mix(train, found, kept, paired.last_weights())
    two = Mix(train, found, kept, values)
    made = list(paired.replay(single.drafts(seeds), cards, bank, one, two, seeds))
    samples, fallback = paired.redrawn(made, workers)
    new = paired.measured(cards, samples, fallback, one, two, train, seeds)
    return {
        **new,
        "seeds": {
            SETS[0]: [paired.SEEDS.start, paired.SEEDS.stop - 1],
            SETS[1]: [seeds.start, seeds.stop - 1],
        },
        "weights": {"source": FIRST, "values": saved(values)},
        "beside": beside(old, new),
        "confirmation": confirmed(old, new),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--seeds", type=int, nargs=2, metavar=("FROM", "TO"))
    args = parser.parse_args()
    chosen = range(args.seeds[0], args.seeds[1] + 1) if args.seeds else SEEDS
    args.out.write_text(
        json.dumps(
            run(args.catalog, args.workers, chosen),
            sort_keys=True,
            indent=2,
            allow_nan=False,
        )
        + "\n"
    )
