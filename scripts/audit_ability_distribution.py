"""Trace creature ability selection through rendered rules, before stat pricing."""

import argparse
import json
from collections import Counter
from itertools import zip_longest
from pathlib import Path

import numpy as np

from generation.color_budget import ColorBudget
from generation.text_synthesizer import (
    PAYLOAD_ABILITIES,
    TRIGGER_ABILITIES,
    creature_draw,
)
from models.budget_curve import RARITIES
from models.keywords_model import extract_creature_ability_flags
from models.mana_layers import ability_text
from models.mechanics import normalize
from models.rules_core import ABILITY_WORD, CLASSIC, REMINDER, read
from models.vanilla_budget import mana
from scripts.audit_ability_pricing import paragraphs
from scripts.audit_color_generation import YEAR, cell, color
from scripts.audit_draw_variants import GROUPS, classify
from scripts.audit_effect_distributions import FAMILIES, catalogue
from scripts.audit_entry_prices import classify as timing
from scripts.audit_generator_budget import generate
from scripts.audit_rules_gap import Capture
from scripts.effect_text import ENTER, RULES, lines, read_effect

TAGS = TRIGGER_ABILITIES + PAYLOAD_ABILITIES
SLICES = (
    "entry",
    "selected_entry",
    "automatic_entry",
    "primary_draw",
    "unconditional",
    "conditional",
    "plain_entry",
    "multiple_rules",
)
RUNS = 2000
# Compare the explicitly selected subset to all printed instances of each rule.
EXPLICIT = {
    "selected_entry": "entry",
    "selected_primary_draw": "primary_draw",
    "selected_unconditional": "unconditional",
}


def tags(text):
    # Older catalogue records use ~ in place of the source's name.
    flags = extract_creature_ability_flags(text.replace("~", "this creature"))
    return [k for k in TAGS if flags[k]]


def measure(text):
    """One observation per creature. Preserve literal entry separately from body state."""
    raw = REMINDER.sub("", normalize(text))
    literal = sum(
        bool(ENTER.match(ABILITY_WORD.sub("", " ".join(line.split()))))
        for line in raw.splitlines()
    )
    residual = ability_text(text)
    parsed = read(residual)
    keywords = any(k.name in CLASSIC for k in parsed["keywords"])
    count = paragraphs(text)
    flags = tags(text)
    triggers = set(flags).intersection(TRIGGER_ABILITIES)
    payloads = set(flags).intersection(PAYLOAD_ABILITIES)
    kind = timing(residual)
    effect = read_effect(text, "Creature")
    family = effect.family if effect else None
    draw = classify(text)["effect"] if family == "draw" else None
    entry_draw = any(
        (match := ENTER.match(line)) and RULES["draw"].search(line[match.end() :])
        for line in lines(text, "Creature")
    )
    return {
        "blank": not raw.strip(),
        "classic_keyword": keywords,
        "classic_only": keywords and not list(lines(text, "Creature")),
        "multiple_rules": count >= 2,
        "unread_sentence": bool(parsed["unread"]),
        "no_tags": not flags,
        "rules_without_tags": count > 0 and not flags,
        "multiple_effects": len(payloads) >= 2,
        "multiple_triggers": len(triggers) >= 2,
        "more_than_two_tags": len(flags) > 2,
        "trigger_and_effect": bool(triggers and payloads),
        "entry": literal > 0,
        "multiple_entries": literal > 1,
        **{
            k: kind == k
            for k in (
                "paid_entry",
                "conditional_entry",
                "plain_entry",
                "other_condition",
            )
        },
        **{"tag_" + k: k in flags for k in TAGS},
        **{"primary_" + k: family == k for k in FAMILIES},
        **{k: draw == k for k in GROUPS},
        "entry_draw_mention": entry_draw,
        "draw_tag_on_entry_card": "draw" in flags and literal > 0,
        "draw_tag_without_entry": "draw" in flags and literal == 0,
        "draw_with_keyword": bool(draw and keywords),
        "draw_with_extra_rule": bool(draw and count >= 2),
        "draw_with_other_effect": bool(draw and len(payloads) >= 2),
        "unconditional_with_extra_rule": draw == "unconditional" and count >= 2,
        "entry_and_tokens": bool(literal and "tokens" in flags),
        "entry_and_counters": bool(literal and "counters" in flags),
        "entry_and_life": bool(literal and "lifegain" in flags),
        "entry_and_removal": bool(literal and "creature_removal" in flags),
    }


def trace(card, observed):
    """Reconcile the renderer's ordered pairs with actual instructions."""
    chosen = card["abilities"]
    triggers = [k for k in TRIGGER_ABILITIES if k in chosen]
    payloads = [k for k in PAYLOAD_ABILITIES if k in chosen]
    if len(chosen) != len(triggers) + len(payloads) or len(chosen) > 2:
        raise ValueError("Unexpected selection vocabulary or cap")
    rules = card["oracle_text"].splitlines()[int(bool(card["keywords"])) :]
    if "Equipment" in card["type_tags"]:
        rules = rules[:-2]
    origins = Counter()
    for (trigger, payload), line in zip(
        zip_longest(triggers, payloads), rules, strict=True
    ):
        entry = bool(ENTER.match(normalize(line)))
        if trigger:
            if entry != (trigger == "self_etb"):
                raise ValueError("Rendered timing differs from the selected trigger")
            source = "paired" if payload else "default"
        elif entry:
            source = "automatic"
        elif payload == "ramp" and line.startswith("{T}: Add "):
            source = "mana_activation"
        else:
            raise ValueError("Unknown unpaired instruction")
        origins[source] += 1
        if entry:
            origins[source + "_entry"] += 1
    if sum(origins[k + "_entry"] for k in ("paired", "default", "automatic")) != (
        int(observed["entry"]) + int(observed["multiple_entries"])
    ):
        raise ValueError("Inconsistent entry count")
    selected = "self_etb" in chosen
    return {
        **{"sampled_" + k: k in chosen for k in TAGS},
        "sampled_keyword": bool(card["keywords"]),
        "trigger_only": bool(triggers and not payloads),
        "payload_only": bool(payloads and not triggers),
        "both_selected": bool(triggers and payloads),
        "neither_selected": not chosen,
        "selected_entry": selected,
        "paired_entry": bool(origins["paired_entry"]),
        "default_entry": bool(origins["default_entry"]),
        "automatic_entry": bool(origins["automatic_entry"]),
        "selected_primary_draw": selected and observed["primary_draw"],
        "selected_unconditional": selected and observed["unconditional"],
        "automatic_unconditional": not selected and observed["unconditional"],
    }, origins


def record(group, mv, pips, rarity, values):
    return (group, cell({"mv": mv, "color": color(pips), "rarity": rarity}), values)


def printed(rows):
    sample, draws = [], []
    for r in rows:
        v = measure(r["text"])
        sample.append(record(r["set"], r["mv"], r["pips"], r["rarity"], v))
        if v["primary_draw"]:
            probe = creature_draw(
                "self_etb", list(dict.fromkeys(r["pips"])), r["mv"], r["rarity"]
            ).render()
            draws.append(
                {
                    "name": r["name"],
                    "kind": next(k for k in GROUPS if v[k]),
                    "tags": tags(r["text"]),
                    "draw_template": classify(probe)["effect"],
                }
            )
    return sample, draws


def capture(first):
    observer = Capture()
    _, status, _ = generate(range(first, first + 40), builders={"current": observer})
    if status["current_valid"] != 40 or len(observer.frames) != 40:
        raise ValueError(f"Invalid draft batch {status}")
    return [frame for frame, _ in observer.frames]


def synthetic(frames, first, budget):
    sample, instructions = [], Counter()
    for seed, frame in enumerate(frames, first):
        for card in frame.to_dict("records"):
            if (
                card["rarity_name"] not in RARITIES
                or "Creature" not in card["type_line"]
            ):
                continue
            mv, pips = mana(card["mana_cost"])
            v = measure(card["oracle_text"])
            selected, origins = trace(card, v)
            instructions.update(origins)
            prepared = budget._prepare(card)
            fallback = isinstance(prepared, str) or not prepared[1]
            v.update(
                selected,
                fallback=fallback,
                fallback_draw=fallback and v["primary_draw"],
                **{"fallback_" + k: fallback and v[k] for k in GROUPS},
            )
            sample.append(record(seed, mv, pips, card["rarity_name"], v))
    return sample, dict(instructions)


def counts(rows):
    return {
        "cards": len(rows),
        "groups": len({g for g, _, _ in rows}),
        "counts": {k: sum(bool(v[k]) for _, _, v in rows) for k in rows[0][2]},
    }


def cube(rows, cells, fields):
    groups = {g: i for i, g in enumerate(sorted({g for g, _, _ in rows}))}
    data = np.zeros((len(groups), len(cells), len(fields) + 1))
    for group, key, v in rows:
        if key in cells:
            data[groups[group], cells[key]] += [1, *(v.get(k, False) for k in fields)]
    return data


def rates(p, g):
    """Group x feature totals. Reweight printed cell means by generated counts."""
    weights = g[:, :1]
    expected = p[:, 1:] / p[:, :1] * weights
    return np.stack([expected.sum(axis=0), g[:, 1:].sum(axis=0)]) * (
        100 / weights.sum()
    )


def compare(reference, draft, runs=RUNS):
    pc, gc = [Counter(k for _, k, _ in rows) for rows in (reference, draft)]
    cells = {k: i for i, k in enumerate(sorted(k for k in gc if pc[k] >= 5))}
    if not cells:
        raise ValueError("No shared cells")
    fields = sorted(draft[0][2])
    comparators = [EXPLICIT.get(k, k) for k in fields]
    shared = {
        k
        for k, source in zip(fields, comparators, strict=True)
        if source in reference[0][2]
    }
    p = cube(reference, cells, comparators)
    g = cube(draft, cells, fields)
    a, b = p.sum(axis=0), g.sum(axis=0)
    high = np.array([key[1] >= 3 for key in cells])

    def estimates(left, right):
        full = rates(left, right)
        if high.all() or not high.any():
            return full
        # The two cost bands share sets and seeds. Contrast them within each draw.
        contrast = rates(left[high], right[high]) - rates(left[~high], right[~high])
        return np.hstack((full, contrast))

    base = estimates(a, b)
    # Positive cluster weights preserve the fixed common support even for rare cells.
    rng = np.random.default_rng(21)
    gaps = []
    for _ in range(runs):
        rp, rg = [np.tensordot(rng.exponential(size=len(x)), x, axes=1) for x in (p, g)]
        left, right = estimates(rp, rg)
        gaps.append(right - left)
    lo, hi = np.quantile(gaps, [0.05, 0.95], axis=0)

    def interval(i):
        return [round(float(t), 3) for t in (base[1, i] - base[0, i], lo[i], hi[i])]

    matched = {}
    for i, k in enumerate(fields):
        item = {
            "generated": round(float(base[1, i]), 3),
            "hits": int(b[:, i + 1].sum()),
        }
        if k in shared:
            item.update(
                printed=round(float(base[0, i]), 3),
                printed_hits=int(a[:, i + 1].sum()),
                gap_90=interval(i),
            )
        matched[k] = item
    slices = {}
    for axis, name in enumerate(("color", "mana", "rarity", "band")):
        labels = [
            (key[axis] if axis < 3 else ("1-2" if key[1] <= 2 else "3+"))
            for key in cells
        ]
        for value in sorted(set(labels)):
            use = [label == value for label in labels]
            pair = rates(a[use], b[use])
            slices[f"{name} {value}"] = {
                "printed": int(a[use, 0].sum()),
                "generated": int(b[use, 0].sum()),
                "rates": {
                    k: pair[:, fields.index(k)].round(3).tolist()
                    if k in shared
                    else round(float(pair[1, fields.index(k)]), 3)
                    for k in SLICES
                    if k in fields
                },
            }
    return {
        "cells": len(cells),
        "printed": int(a[:, 0].sum()),
        "generated": int(b[:, 0].sum()),
        "rates": matched,
        "gap_3plus_minus_1to2_90": {
            k: interval(i + len(fields))
            for i, k in enumerate(fields)
            if k in SLICES and k in shared and base.shape[1] > len(fields)
        },
        "slices": slices,
    }


def study(path):
    _, _, cards = catalogue(path)
    rows = [r for r in cards if r["host"] == "Creature" and r["year"] >= 2020]
    recent, probes = printed([r for r in rows if r["year"] >= YEAR])
    early, _ = printed([r for r in rows if r["year"] < YEAR])
    result = {
        "recent": counts(recent),
        "earlier": counts(early),
        "recent_draws": probes,
        "units": "cards per 100 matched creatures",
        "gap_90": "generated minus printed, p05, p95",
        "slice_order": ["printed", "generated"],
        "printed_comparators_for_selected": EXPLICIT,
        "cluster_draws": RUNS,
    }
    budget = ColorBudget(YEAR)
    for first in (361, 401):
        sample, origins = synthetic(capture(first), first, budget)
        batch = {
            "raw": counts(sample),
            "instructions": origins,
            "recent": compare(recent, sample),
        }
        if first == 361:
            batch["earlier"] = compare(early, sample)
        result[f"{first}-{first + 39}"] = batch
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.write_text(
        json.dumps(study(args.catalog), indent=2, sort_keys=True, allow_nan=False)
        + "\n"
    )
