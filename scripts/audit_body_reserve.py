"""Compare historical body reserves on the same first drafts and allowances."""

import argparse
import json
import sys
from collections import Counter, defaultdict
from math import ceil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from generation.budget_builder import MIN_CARDS
from generation.effect_budget import EffectBudget
from models.creature_size import describe
from models.starting_size import counters
from scripts import audit_effect_budget as audit

FROZEN = audit.FROZEN
BATCHES = (*audit.BATCHES, 161)


def historical_bodies(cards):
    history = defaultdict(list)
    for product, card in cards:
        if int(product["release"][:4]) >= FROZEN:
            continue
        r = describe(product, card, include_zero=True)
        if not r:
            continue
        start = counters(card["text"]).on_entry(r["power"], r["pt"] - r["power"])
        if start is not None:
            for pips in (r["pips"], None):
                history[r["mv"], pips, card["rarity"]].append(sum(start))
    return {k: sorted(v) for k, v in history.items()}


def reserve(history, slot, percentile):
    for pips, source in ((slot["pips"], "exact"), (None, "pooled")):
        sizes = history.get((slot["mv"], pips, slot["rarity"]), ())
        if len(sizes) >= MIN_CARDS:
            return sizes[ceil(len(sizes) * percentile / 100) - 1], source
    return 1, "unsupported"


def shortlist(sizes, floor, *, protect):
    """Keep the largest possible body if dropping all effects is undesirable."""
    if protect and sizes:
        floor = min(floor, max(sizes))
    return [i for i, size in enumerate(sizes) if size >= floor]


class ReserveAudit(EffectBudget):
    def __init__(self, history, percentile, keep_text=False):
        super().__init__(FROZEN)
        self.history = history
        self.percentile = percentile
        self.keep_text = keep_text
        self.counts = Counter()
        self.switches = Counter()

    def _select(self, slot, seed, lines, effects, plain):
        # The control and intervention see identical quotes, including rounding.
        original = super()._select(slot, seed, lines, effects, plain)
        floor, source = reserve(self.history, slot, self.percentile)
        sizes = [sum(result["body"]) for _, _, _, result in effects]
        protect = not plain or (self.keep_text and not "".join(lines).strip())
        indices = shortlist(sizes, floor, protect=protect)
        eligible = [effects[i] for i in indices]
        choice = super()._select(slot, seed, lines, eligible, plain)
        before, after = original[0].name, choice[0].name
        self.counts[source] += 1
        self.counts["filtered"] += int(len(eligible) < len(effects))
        self.counts["all_below"] += int(bool(sizes) and max(sizes) < floor)
        self.counts["below_floor"] += int(sum(choice[2]["body"]) < floor)
        if before != after:
            self.counts["switched"] += 1
            self.counts["to_body"] += int(after == "body")
            self.switches[f"{before} -> {after}"] += 1
        return choice


def compare(frames, real, history, expected=None):
    builders = {
        "pilot": EffectBudget(FROZEN),
        "quarter": ReserveAudit(history, 25),
        "median": ReserveAudit(history, 50),
        "quarter_keep_text": ReserveAudit(history, 25, keep_text=True),
        "median_keep_text": ReserveAudit(history, 50, keep_text=True),
    }
    result = audit.batch(frames, real, builders)
    if expected is not None and result["pilot"] != expected:
        raise ValueError("The pilot no longer reproduces the paired control")
    for name, builder in builders.items():
        if name != "pilot":
            result[name]["reserve"] = dict(builder.counts)
            result[name]["switches"] = dict(builder.switches)
    return result


def study(catalog):
    _, cards = audit.development_sample(catalog)
    history = historical_bodies(cards)
    real = audit.reference(catalog)
    previous = json.loads((ROOT / "data/effect_budget_v1.json").read_bytes())
    out = {"printed": len(real), "rates": audit.rates(real)}
    for start in BATCHES:
        capture = audit.Capture()
        audit.sets.generate(range(start, start + 40), builders={"current": capture})
        expected = previous.get(str(start), {}).get("pilot")
        out[str(start)] = compare(capture.frames, real, history, expected)
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.write_text(
        json.dumps(study(args.catalog), indent=2, allow_nan=False, sort_keys=True)
        + "\n"
    )
