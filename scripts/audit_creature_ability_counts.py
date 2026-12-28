"""Paired draft experiment for slots with missing effects or no ability tags."""

import argparse
import json
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from random import Random

from generation.color_budget import ColorBudget
from generation.text_synthesizer import (
    PAYLOAD_ABILITIES,
    TRIGGER_ABILITIES,
    _default_trigger_effect,
    _wrap_trigger,
)
from models.mana_layers import ability_text
from models.rules_core import REMINDER
from models.vanilla_budget import mana
from scripts import audit_color_generation as audit
from scripts.audit_ability_distribution import compare, measure, tags
from scripts.audit_effect_distributions import catalogue
from scripts.audit_generator_budget import generate
from scripts.audit_linked_creature_effects import (
    eligible,
    prepare_tables,
    rebuild,
    revise,
)
from scripts.audit_rules_gap import Capture
from scripts.creature_ability_counts import (
    STATES,
    Counts,
    describe,
    printed_rows,
    study,
)
from scripts.linked_creature_effects import Model, rows

SEEDS = range(481, 521)
METHODS = ("linked", "count", "timing", "joint", "recent")
# Representatives of clauses that the generator's effect list cannot encode.
STATIC = {
    "W": "As long as you control another creature, this creature gets +0/+2.",
    "U": "As long as you control an artifact, this creature gets +1/+0.",
    "B": "As long as there are three or more creature cards in your graveyard, this creature gets +2/+0.",
    "R": "As long as you control an artifact, this creature gets +2/+0.",
    "G": "As long as you control another creature with power 4 or greater, this creature gets +1/+1.",
    "C": "As long as you control another artifact, this creature gets +1/+0.",
}


def editable(card):
    return (
        not set(card["abilities"]).intersection(PAYLOAD_ABILITIES)
        and "Equipment" not in card["type_tags"]
    )


def targets(probs, old, key, method):
    if method == "linked":
        return old
    n, entry = old
    if method in ("count", "joint", "recent"):
        n = Random(f"{key}:count").choices([k for k, _ in STATES], weights=probs)[0]
    if not n:
        return 0, False
    if method in ("timing", "joint", "recent"):
        start = 2 * n - 1
        entry = Random(f"{key}:entry").random() < probs[start + 1] / sum(
            probs[start : start + 2]
        )
    return n, entry


class Fill:
    """Back off from same-color and rarity to pooled non-entry paragraph types."""

    def __init__(self, train):
        self.pool = Counter()
        self.local = defaultdict(Counter)
        for r in train:
            for kind in r["desc"].kinds:
                if kind != "entry":
                    self.pool[kind] += 1
                    self.local[r["color"], r["rarity"]][kind] += 1

    def draw(self, card, used, key):
        colors = card["colors"]
        lead = colors[0] if colors else "C"
        group = audit.color(mana(card["mana_cost"])[1]), card["rarity_name"]
        local = self.local[group]
        choices = sorted(self.pool.keys() - used)
        weights = [local[k] + 20 * self.pool[k] / self.pool.total() for k in choices]
        kind = Random(key).choices(choices, weights=weights)[0]
        if kind == "mechanic":
            line = "Cycling {2}"
        elif kind == "activation":
            line = "{2}: This creature gets +0/+1 until end of turn. Activate only once each turn."
        elif kind == "event":
            line = "Whenever you cast a noncreature spell, this creature gets +1/+0 until end of turn. This ability triggers only once each turn."
        else:
            line = STATIC[lead]
        return kind, line


def change(card, target, fill, key):
    old = describe(card["oracle_text"])
    if old.state == target:
        return card
    n, entry = target
    offset = int(bool(card["keywords"]))
    original = card["oracle_text"].splitlines()
    lines = original[:offset]
    triggers = [k for k in TRIGGER_ABILITIES if k in card["abilities"]]
    keep = []
    if entry:
        colors, cmc, rarity = card["colors"], card["cmc"], card["rarity_name"]
        effect = _default_trigger_effect(colors, cmc, rarity)
        lines.append(_wrap_trigger("self_etb", effect, colors, cmc))
        keep.append("self_etb")
    used = set()
    for tag, line in zip(triggers, original[offset:], strict=True):
        if tag != "self_etb" and len(lines) - offset < n:
            lines.append(line)
            keep.append(tag)
            used.add("activation" if tag == "activated" else "event")
    while len(lines) - offset < n:
        kind, line = fill.draw(card, used, f"{key}:fill:{len(used)}")
        used.add(kind)
        lines.append(line)
        if kind == "activation":
            keep.append("activated")
    text = "\n".join(lines)
    parsed = describe(text)
    if parsed.state != target or parsed.payload or parsed.evergreen != old.evergreen:
        raise ValueError((target, parsed, text))
    return dict(card, oracle_text=text, abilities=keep)


def alternatives(frames, cards):
    earlier = [r for r in cards if r["year"] < audit.YEAR]
    train = [r for r in printed_rows(earlier) if not r["desc"].payload]
    tables = prepare_tables(frames, Model(rows(earlier)))
    model = Counts(train, audit.YEAR)
    recent = Counts(train, audit.YEAR, "recent")
    fill = Fill(train)
    for seed, (frame, draw_seed) in zip(SEEDS, frames, strict=True):
        variants = {m: frame.copy() for m in METHODS}
        queries = []
        slots = []
        for pos, (idx, c) in enumerate(
            zip(frame.index, frame.to_dict("records"), strict=True)
        ):
            if not eligible(c):
                continue
            key = f"{seed}:{pos}"
            base = revise(c, tables, "prerequisites", key)
            if editable(c):
                mv, pips = mana(c["mana_cost"])
                queries.append(
                    {
                        "mv": mv,
                        "color": audit.color(pips),
                        "rarity": c["rarity_name"],
                        "desc": describe(c["oracle_text"]),
                    }
                )
                slots.append((idx, c, key))
            elif base is not c:
                for variant in variants.values():
                    for field in ("oracle_text", "abilities"):
                        variant.at[idx, field] = base[field]
        for (idx, c, key), q, probs, short in zip(
            slots, queries, model.predict(queries), recent.predict(queries), strict=True
        ):
            for m in METHODS[1:]:
                target = targets(
                    short if m == "recent" else probs, q["desc"].state, key, m
                )
                candidate = change(c, target, fill, key)
                for field in ("oracle_text", "abilities"):
                    variants[m].at[idx, field] = candidate[field]
        yield seed, draw_seed, variants


def metrics(text):
    desc = describe(text)
    n, entry = desc.state
    flags = measure(text)
    return {
        "blank": desc.blank,
        "zero": n == 0,
        "one": n == 1,
        "multiple_rules": n == 2,
        "no_paragraph": desc.narrow == 0,
        "multiple_paragraphs": desc.narrow == 2,
        "second_from_mechanic": n == 2 and desc.narrow < 2,
        "multiple_without_payload": n == 2 and not desc.payload,
        "multiple_with_payload": n == 2 and desc.payload,
        "entry": entry,
        "multiple_entries": flags["multiple_entries"],
        "entry_without_payload": entry and not desc.payload,
        "mechanic": "mechanic" in desc.kinds,
        "cycling": any(
            line.lower().startswith("cycling ") for line in text.splitlines()
        ),
        "tag_draw": flags["tag_draw"],
        "unconditional": flags["unconditional"],
        "conditional": flags["conditional"],
        "activation": "activation" in desc.kinds,
        "no_tag_rules": bool(n and not tags(ability_text(text))),
    }


def observe(seed, variants):
    results = []
    for cards in zip(*(variants[m].to_dict("records") for m in METHODS), strict=True):
        base = cards[0]
        if not eligible(base):
            continue
        mv, pips = mana(base["mana_cost"])
        r = {
            "seed": seed,
            "mv": mv,
            "color": audit.color(pips),
            "rarity": base["rarity_name"],
            "editable": editable(base),
            "rules": {},
            "text": {},
        }
        cache = {}
        for m, c in zip(METHODS, cards, strict=True):
            if any(
                c[k] != base[k]
                for k in ("keywords", "type_line", "rarity_name", "mana_cost")
            ):
                raise ValueError("Changed slot")
            text = c["oracle_text"]
            if text != base["oracle_text"] and not r["editable"]:
                raise ValueError("Changed a protected effect")
            if text not in cache:
                cache[text] = metrics(text)
            r["rules"][m] = cache[text]
            r["text"][m] = text
            r[m] = audit.starting(c)
        if (
            r["rules"]["count"]["zero"] != r["rules"]["joint"]["zero"]
            or r["rules"]["count"]["one"] != r["rules"]["joint"]["one"]
        ):
            raise ValueError("Unpaired count")
        results.append(r)
    return results


def batch(drafts):
    budget = ColorBudget(audit.YEAR)
    cache = {}
    result = []
    status = Counter()
    for seed, draw_seed, variants in drafts:
        status.update(rebuild(budget, draw_seed, variants, cache))
        result.extend(observe(seed, variants))
        print("Validated", seed, flush=True)
    return result, status


def diversity(rows):
    """Fraction of nonblank rules texts repeated within the same set."""
    groups = defaultdict(Counter)
    for group, text in rows:
        normalized = " ".join(REMINDER.sub("", text).lower().split())
        if normalized and describe(text).kinds:
            groups[group][normalized] += 1
    total = sum(g.total() for g in groups.values())
    duplicates = sum(g.total() - len(g) for g in groups.values())
    return {
        "texts": total,
        "extra_copies": duplicates,
        "extra_percent": round(100 * duplicates / total, 3),
    }


def state_pair(v):
    return (int(v["one"]) + 2 * int(v["multiple_rules"]), int(v["entry"]))


def report(cards, samples, status):
    real = [
        dict(c, color=audit.color(c["pips"]), values=metrics(c["text"]))
        for c in cards
        if c["year"] >= audit.YEAR
    ]
    reference = [(r["set"], audit.cell(r), r["values"]) for r in real]
    variants = {}
    for m in METHODS:
        proposed = [(r["seed"], audit.cell(r), r["rules"][m]) for r in samples]
        check = compare(reference, proposed)
        variants[m] = {
            "rates": check["rates"],
            "slices": {k: v["rates"] for k, v in check["slices"].items()},
            "entry_gradient_gap": check["gap_3plus_minus_1to2_90"]["entry"],
            "fallback": status[m],
            "new_body": sum(r[m] != r["linked"] for r in samples),
            "new_text": sum(r["text"][m] != r["text"]["linked"] for r in samples),
            "diversity": diversity((r["seed"], r["text"][m]) for r in samples),
            "raw": {k: sum(v[k] for _, _, v in proposed) for k in proposed[0][2]},
        }
    # Reuse the existing two-dimensional histogram comparison for (count, entry).
    observed = [dict(r, pt=state_pair(r["values"])) for r in real]
    simulated = [
        dict(r, **{m: state_pair(r["rules"][m]) for m in METHODS}) for r in samples
    ]
    joint = audit.compare(observed, simulated, methods=METHODS)
    return {
        "seeds": [SEEDS.start, SEEDS.stop - 1],
        "cards": len(samples),
        "editable": sum(r["editable"] for r in samples),
        "matched": {k: check[k] for k in ("printed", "generated", "cells")},
        "rates": "per 100 matched cards, slices ordered printed then generated",
        "gap_90": "generated minus printed, p05, p95",
        "printed_diversity": diversity((r["set"], r["text"]) for r in real),
        "variants": variants,
        "count_entry": {m: {k: joint[m][k] for k in ("tv", "brier")} for m in METHODS},
        "count_entry_tv_change_90": audit.uncertainty(
            observed, simulated, methods=METHODS
        ),
        "bodies": audit.compare(real, samples, methods=METHODS),
        "body_tv_change_90": audit.uncertainty(real, samples, methods=METHODS),
    }


def run(path, workers):
    cards = [r for r in catalogue(path)[2] if r["host"] == "Creature"]
    capture = Capture()
    _, status, _ = generate(SEEDS, builders={"current": capture})
    if status["current_valid"] != len(SEEDS):
        raise ValueError(status)
    drafts = list(alternatives(capture.frames, cards))
    samples = []
    fallback = Counter()
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for group, counts in pool.map(
            batch, [drafts[i::workers] for i in range(workers)]
        ):
            samples.extend(group)
            fallback.update(counts)
    samples.sort(key=lambda r: r["seed"])
    return {
        "printed": study(printed_rows(cards)),
        "drafts": report(cards, samples, fallback),
    }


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
