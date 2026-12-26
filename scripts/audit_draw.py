"""Audit draw mechanics on development products and the generator's design grid."""

import argparse
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from itertools import combinations, product
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from generation.text_synthesizer import TRIGGER_ABILITIES, creature_draw
from models.component_audit import development_cards, parse_line
from models.limited_atlas import load_atlas, training_pool
from models.mechanics import CANDIDATE, normalize, parse_draw

SUMMARY = ROOT / "data/draw_audit_v1.json"
BASELINE = ROOT / "data/component_audit_v1.json"
ACTION = re.compile(
    r"\bdraws? (?:(?:a|an additional|one|two|three|four|five|six|seven|eight|x|that many|\d+) )?cards?\b"
)
ENTRY = re.compile(
    r"^when (?:this \w+|~) (?:enters|dies|is put into a graveyard from the battlefield)\b"
)


def cue(line, spell):
    """Group by surface clues independently of the exact mechanics parser."""
    if line.startswith(("when ", "whenever ", "at the beginning ")):
        # Ignore a draw in the event itself unless the payload also draws.
        if not ACTION.search(line.partition(", ")[2]):
            return "other"
        if ENTRY.match(line):
            return "single"
        if line.startswith(
            ("whenever ", "at the beginning of your ", "at the beginning of each ")
        ):
            return "repeatable"
        return "uncertain"
    if not ACTION.search(line):
        return "other"
    cost, sep, _ = line.partition(": ")
    if sep and cost.startswith(("{", "sacrifice ", "pay ")):
        if re.search(r"sacrifice (?:this \w+|~)(?:,|$)", cost):
            return "single"
        if re.search(r"\b(?:exile|discard|return) (?:this |~)", cost):
            return "uncertain"
        return "repeatable"
    if spell and not sep and not line.startswith("•"):
        return "single"
    return "uncertain"


def historical(path):
    base = json.loads(BASELINE.read_bytes())
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != base["source"]["catalog_sha256"]:
        raise ValueError("Use the catalog pinned by the component audit")
    counts = Counter()
    rows = development_cards(
        training_pool(load_atlas()), json.loads(raw), base["split"], counts
    )
    groups = defaultdict(Counter)
    examples = {}
    for _, card in rows:
        spell = bool({"Instant", "Sorcery"}.intersection(card["front"]))
        for text in card["text"].splitlines():
            line = normalize(text.strip())
            if not CANDIDATE.search(line):
                continue
            group = cue(line, spell)
            stats = groups[group]
            stats["mentions"] += 1
            old = parse_line(line)
            if old and old.get("effect") == "draw":
                stats["baseline"] += 1
            item = parse_draw(line, spell=spell, legacy=True)
            status = "unresolved"
            if item:
                status = "matched"
                if group in ("single", "repeatable") and item.frequency != group:
                    raise ValueError(f"Check frequency cue for {line}")
                stats["matched"] += 1
                rendered = item.render()
                if (
                    normalize(rendered) == line
                    and parse_draw(rendered, spell=spell, legacy=True) == item
                ):
                    stats["roundtrip"] += 1
                stats["reprints"] += int(card["reprint"])
            examples.setdefault(
                group + "_" + status,
                {
                    "set": card["code"],
                    "name": card["name"],
                    "text": line,
                    "mechanic": item.record() if item else None,
                },
            )
    if counts != base["counts"]:
        raise ValueError("Development population changed")
    return {
        "source": base["source"]["catalog_sha256"],
        "products": len(base["split"]["development"]),
        "observations": counts["included"],
        "groups": dict(groups),
        "examples": examples,
    }


def generation_grid():
    """One case for each input combination, including colourless and gold cards."""
    colors = [list(p) for n in range(4) for p in combinations("WUBRG", n)]
    variants = defaultdict(set)
    counts = defaultdict(Counter)
    for event, pips, mv, rarity in product(
        TRIGGER_ABILITIES, colors, range(11), ("common", "uncommon", "rare", "mythic")
    ):
        item = creature_draw(event, pips, mv, rarity)
        variants[event].add(item)
        counts[event]["cases"] += 1
        parsed = parse_draw(item.render())
        if parsed == item:
            counts[event]["roundtrip"] += 1
    for event, items in variants.items():
        counts[event]["distinct"] = len(items)
        counts[event]["baseline"] = sum(
            (parse_line(normalize(item.render())) or {}).get("effect") == "draw"
            for item in items
        )
        counts[event]["recovered"] = sum(
            parse_draw(item.render()) == item for item in items
        )
    return dict(counts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--catalog",
        type=Path,
        help="Rebuild the historical snapshot from atlas/input/tagged.json",
    )
    parser.add_argument("--summary", type=Path, default=SUMMARY)
    parser.add_argument("--graphs", type=Path, help="Output directory for PNG figures")
    args = parser.parse_args()
    if args.catalog:
        if args.summary.resolve() == args.catalog.resolve():
            parser.error("Catalog and summary must be separate")
        summary = historical(args.catalog)
        args.summary.write_text(
            json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf8"
        )
    else:
        summary = json.loads(args.summary.read_bytes())
    grid = generation_grid()
    print(json.dumps({"history": summary["groups"], "generation": grid}, indent=2))
    if args.graphs:
        from scripts.draw_figures import figures

        figures(summary, grid, args.graphs)


if __name__ == "__main__":
    main()
