"""Rank what printed creatures do by how often they do it, beside the generator."""

import argparse
import json
from collections import defaultdict
from pathlib import Path

from models.budget_curve import RARITIES
from models.mechanics import normalize
from models.rules_core import ABILITY_WORD, REMINDER, describe_rules, keyword_line
from models.vanilla_budget import mana
from scripts.audit_ability_distribution import compare, record
from scripts.audit_color_generation import YEAR
from scripts.audit_effect_distributions import catalogue
from scripts.audit_generator_budget import generate
from scripts.audit_rules_gap import Capture
from scripts.audit_set_mechanics import SEEDS, alternatives
from scripts.creature_ability_counts import KEYS, describe

FAMILIES = ("card", "keyword", "mechanic", "word", "timing", "effect", "pair")
# Creatures per 100 from which a kind counts as common.
COMMON = 5.0
EARLIER = 2020
HISTORY = 2010
# The latest offline experiment on the same drafts.
VARIANT = "vocabulary"
STATIC = "always"
EXAMPLES = 3


def kinds(text):
    """Every kind of rule the readers find on one creature."""
    plain = REMINDER.sub("", normalize(text))
    _, _, _, trace = describe_rules(text)
    count = len(describe(text).kinds)
    found = {
        "card: blank": not plain.strip(),
        "card: unread text": bool(trace["unread"]),
        "card: no ability beside keywords": count == 0,
        "card: one ability": count == 1,
        "card: two or more abilities": count >= 2,
    }
    for k in trace["keywords"]:
        evergreen = k["name"] in KEYS
        found[("keyword: " if evergreen else "mechanic: ") + k["name"]] = True
        found["keyword: any" if evergreen else "mechanic: any"] = True
    for line in plain.splitlines():
        line = " ".join(line.split())
        if ABILITY_WORD.match(line) and keyword_line(line) is None:
            found["word: " + line.partition(" — ")[0]] = True
            found["word: any"] = True
    for c in trace["effects"]:
        when = "static" if c["when"] == STATIC else c["when"]
        found["timing: " + when] = True
        found["effect: " + c["effect"]] = True
        found[f"pair: {when} / {c['effect']}"] = True
    return {k for k, v in found.items() if v}


def printed(rows):
    return [
        record(r["set"], r["mv"], r["pips"], r["rarity"], kinds(r["text"]))
        for r in rows
    ]


def drafted(seed, frame):
    """Common and uncommon creatures of one generated draft."""
    for card in frame.to_dict("records"):
        if card["rarity_name"] in RARITIES and "Creature" in card["type_line"]:
            mv, pips = mana(card["mana_cost"])
            text = card["oracle_text"]
            # A creature without rules can arrive as a missing value.
            found = kinds(text if isinstance(text, str) else "")
            yield record(seed, mv, pips, card["rarity_name"], found)


def table(rows, names):
    """The same yes or no fields on every creature, as the comparison expects."""
    return [(g, key, {n: n in found for n in names}) for g, key, found in rows]


def rate(rows, name):
    return round(100 * sum(name in found for _, _, found in rows) / len(rows), 3)


def census(reference, earlier, shipped, variant):
    """Matched rates per 100 creatures for every kind seen anywhere."""
    names = sorted(
        set().union(
            *(found for rows in (reference, shipped, variant) for *_, found in rows)
        )
    )
    left = table(reference, names)
    main = compare(left, table(shipped, names))
    other = compare(left, table(variant, names))
    out = {}
    for name in names:
        a, b = main["rates"][name], other["rates"][name]
        out[name] = {
            "family": name.partition(": ")[0],
            "printed": a["printed"],
            "printed_hits": a["printed_hits"],
            "earlier": rate(earlier, name),
            "generated": a["generated"],
            "generated_hits": a["hits"],
            "gap": a["gap_90"],
            VARIANT: b["generated"],
            f"{VARIANT}_gap": b["gap_90"],
        }
    matched = {k: main[k] for k in ("cells", "printed", "generated")}
    return out, matched


def settled(found):
    """Whether the gap's interval excludes zero."""
    _, low, high = found["gap"]
    return low > 0 or high < 0


def ranking(found):
    """Common kinds by family, kinds only the generator makes, and where to start."""
    specific = {k: v for k, v in found.items() if not k.endswith(": any")}
    common = {
        family: sorted(
            (
                k
                for k, v in specific.items()
                if v["family"] == family and v["printed"] >= COMMON
            ),
            key=lambda k: -specific[k]["printed"],
        )
        for family in FAMILIES
    }
    return {
        "common": common,
        "generated_only": sorted(
            (
                k
                for k, v in specific.items()
                if v["generated"] >= COMMON and v["printed"] < COMMON
            ),
            key=lambda k: -specific[k]["generated"],
        ),
        "order": sorted(
            (
                k
                for k, v in specific.items()
                if max(v["printed"], v["generated"]) >= COMMON and settled(v)
            ),
            key=lambda k: -abs(specific[k]["gap"][0]),
        ),
    }


def mechanics(rows):
    """Named mechanics and ability words by the creatures and sets that carry them."""
    seen = defaultdict(list)
    for r in rows:
        for name in kinds(r["text"]):
            family, _, mechanic = name.partition(": ")
            if family in ("mechanic", "word") and mechanic != "any":
                seen[family, mechanic].append(r)
    return sorted(
        (
            {
                "name": name,
                "kind": family,
                "creatures": len(found),
                "sets": len({r["set"] for r in found}),
                "first": min(r["year"] for r in found),
                "last": max(r["year"] for r in found),
                "since_2020": sum(r["year"] >= EARLIER for r in found),
            }
            for (family, name), found in seen.items()
        ),
        key=lambda m: (-m["creatures"], m["name"]),
    )


def examples(rows, names):
    """The first printed creatures, by name, that show each kind."""
    found = defaultdict(list)
    for r in sorted(rows, key=lambda r: r["name"]):
        for name in kinds(r["text"]) & set(names):
            if len(found[name]) < EXAMPLES:
                found[name].append(r["name"])
    return dict(found)


def run(path):
    cards = [r for r in catalogue(path)[2] if r["host"] == "Creature"]
    reference = printed([r for r in cards if r["year"] >= YEAR])
    earlier = printed([r for r in cards if EARLIER <= r["year"] < YEAR])
    capture = Capture()
    _, status, _ = generate(SEEDS, builders={"current": capture})
    if status["current_valid"] != len(SEEDS):
        raise ValueError(status)
    shipped = [
        row
        for seed, (frame, _) in zip(SEEDS, capture.frames, strict=True)
        for row in drafted(seed, frame)
    ]
    variant = [
        row
        for seed, _, variants, _, _ in alternatives(capture.frames, cards)
        for row in drafted(seed, variants[VARIANT])
    ]
    found, matched = census(reference, earlier, shipped, variant)
    history = [r for r in cards if r["year"] >= HISTORY]
    ranked = ranking(found)
    listed = [k for v in ranked["common"].values() for k in v] + ranked["order"]
    return {
        "samples": {
            "printed": {
                "cards": len(reference),
                "sets": len({g for g, *_ in reference}),
            },
            "earlier": {"cards": len(earlier), "sets": len({g for g, *_ in earlier})},
            "generated": {"cards": len(shipped), "seeds": len(SEEDS)},
            VARIANT: {"cards": len(variant), "seeds": len(SEEDS)},
            "matched": matched,
            "history": {
                "cards": len(history),
                "sets": len({r["set"] for r in history}),
            },
        },
        "intervals": "estimate, p05, p95 from reweighting whole printed sets and seeds",
        "common_from": COMMON,
        "kinds": found,
        **ranked,
        "examples": examples([r for r in cards if r["year"] >= YEAR], listed),
        "mechanics": mechanics(history),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.write_text(
        json.dumps(run(args.catalog), sort_keys=True, indent=2, allow_nan=False) + "\n"
    )
