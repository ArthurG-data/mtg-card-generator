"""Rebuild the draw selection audit or render figures from the committed counts."""

import argparse
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from models.component_audit import development_cards
from models.limited_atlas import load_atlas, training_pool
from models.mechanics import CANDIDATE, normalize, parse_draw
from scripts.audit_draw import BASELINE, SUMMARY, cue

AUDIT = ROOT / "data/draw_selection_v2.json"
REVIEW = ROOT / "data/draw_review_v2.json"
STRATA = [(g, False) for g in ("repeatable", "single", "uncertain", "other")] + [
    ("repeatable", True),
    ("single", True),
]
SPLITS = ("development", "validation")
LABELS = {"repeatable", "single", "ambiguous", "reference", "replacement"}
FLAGS = {
    "Triggered event": r"^(?:whenever|when|at the beginning)\b",
    "Activation": r"^[^:]+: ",
    "Cost or payment": r"[:]|(?:\bpay|\bsacrifice|\bdiscard)\b.*\bif you do",
    "Restriction": r"\b(?:if|unless|only|as long as|except|no more than)\b",
    "Target": r"\btarget\b",
    "Variable amount": r"\bdraws? (?:x cards?|that many|as many|cards? (?:equal|for each)|a card (?:for each|per ))",
    "Follow-up": r"\bdraws? [^:]*?(?:cards?|that many)(?:,? (?:then|and|unless) |\. [a-z])",
    "Replacement cue": r"\bwould draw\b|\binstead\b",
}
FLAGS = {k: re.compile(v) for k, v in FLAGS.items()}


def wording(line):
    key = hashlib.sha256(("draw26:" + normalize(line.strip())).encode()).hexdigest()[
        :16
    ]
    return key, "validation" if int(key[:8], 16) % 5 == 0 else "development"


def event_family(line):
    """Assign one coarse event using the original prefix, even when parsing fails."""
    prefix = line.partition(", ")[0]
    if prefix.startswith("at the beginning"):
        return "phase or step"
    if prefix.startswith(("when ", "whenever ")):
        for fragment, name in [
            ("damage", "damage"),
            ("attacks", "attack"),
            ("cast", "cast"),
            ("enters", "entry"),
            ("dies", "death"),
            ("draw", "draw"),
        ]:
            if fragment in prefix:
                return name
        return "other trigger"
    return "activation"


def observations(catalog):
    base = json.loads(BASELINE.read_bytes())
    raw = catalog.read_bytes()
    if hashlib.sha256(raw).hexdigest() != base["source"]["catalog_sha256"]:
        raise ValueError("Catalog differs from the pinned component audit")
    counts = Counter()
    for product, card in development_cards(
        training_pool(load_atlas()), json.loads(raw), base["split"], counts
    ):
        spell = bool({"Instant", "Sorcery"}.intersection(card["front"]))
        for index, raw_line in enumerate(card["text"].splitlines(), 1):
            line = normalize(raw_line.strip())
            if not CANDIDATE.search(line):
                continue
            key, split = wording(line)
            old = parse_draw(line, spell=spell, legacy=True)
            item = parse_draw(line, spell=spell)
            if old and old != item:
                raise ValueError("A prior match was lost or changed")
            if item and (
                normalize(item.render()) != line
                or parse_draw(item.render(), spell=spell) != item
            ):
                raise ValueError("Round-trip mismatch")
            yield {
                "key": key,
                "split": split,
                "group": cue(line, spell),
                "text": line,
                "index": index,
                "code": card["code"],
                "card": card["name"],
                "printing": "Reprint" if card["reprint"] else "New",
                "family": product["family"],
                "rarity": card["rarity"],
                "old": bool(old),
                "frequency": item.frequency if item else None,
                "mechanic": item.record() if item else None,
            }
    if counts != base["counts"]:
        raise ValueError("Development population changed")


def sample(rows, split):
    """Eight distinct wordings per original stratum. Never select using new output."""
    selected = defaultdict(dict)

    def order(r):
        return (
            hashlib.sha256(("sample:" + r["key"]).encode()).digest(),
            r["code"],
            r["card"],
            r["index"],
        )

    for row in sorted((r for r in rows if r["split"] == split), key=order):
        pool = selected[row["group"], row["old"]]
        if len(pool) < 8:
            pool.setdefault(row["key"], row)
    return [r for stratum in STRATA for r in selected[stratum].values()]


def reviewed(rows, labels):
    if len(rows) != 48 or len(labels) != 48:
        raise ValueError("Expected six strata of eight lines")
    results = defaultdict(Counter)
    for row, review in zip(rows, labels, strict=True):
        label = review["label"]
        if label not in LABELS or any(
            review[k] != row[k] for k in ("key", "code", "card", "index")
        ):
            raise ValueError("Review labels no longer align with the sample")
        stats = results[label]
        stats["reviewed"] += 1
        stats["prior_matches"] += int(row["old"])
        stats["new_matches"] += int(bool(row["frequency"]))
        stats["frequency_errors"] += int(
            bool(row["frequency"]) and row["frequency"] != label
        )
        stats["cue_agrees"] += int(row["group"] == label)
    return dict(results)


def tally(rows):
    before = sum(r["old"] for r in rows)
    after = sum(bool(r["frequency"]) for r in rows)
    return {
        "total": len(rows),
        "before": before,
        "after": after,
        "excluded": len(rows) - after,
    }


def partition(rows, axis):
    groups = defaultdict(list)
    for row in rows:
        groups[row[axis]].append(row)
    return {k: tally(v) for k, v in sorted(groups.items())}


def summarize(rows, labels):
    summary = {}
    for split in ("all", *SPLITS):
        part = [r for r in rows if split == "all" or r["split"] == split]
        rep = [r for r in part if r["group"] == "repeatable"]
        gaps = [r for r in rep if not r["old"]]
        flags = {
            k: tally([r for r in gaps if regex.search(r["text"])])
            for k, regex in FLAGS.items()
        }
        matched = {}
        for axis in ("rarity", "family", "printing"):
            matched[axis] = partition(rep, axis)
        unique = {}
        for r in rep:
            previous_row = unique.setdefault(r["key"], r)
            if any(previous_row[k] != r[k] for k in ("text", "old", "frequency")):
                raise ValueError("Conflicting interpretations for a repeated wording")
        summary[split] = {
            "mentions": tally(part),
            "contexts": partition(part, "group"),
            "repeatable_wordings": tally(list(unique.values())),
            "repeatable_by": matched,
            "event_family": partition(
                [dict(r, event=event_family(r["text"])) for r in rep], "event"
            ),
            "repeatable_by_printing": {
                p: {
                    k: partition([r for r in rep if r["printing"] == p], k)
                    for k in ("family", "rarity")
                }
                for p in ("New", "Reprint")
            },
            "initial_gaps": tally(gaps),
            "flags": flags,
        }
        if split != "all":
            summary[split]["review"] = reviewed(sample(rows, split), labels[split])
    previous = json.loads(SUMMARY.read_bytes())
    for group, base in previous["groups"].items():
        observed = summary["all"]["contexts"][group]
        if (observed["total"], observed["before"]) != (
            base["mentions"],
            base.get("matched", 0),
        ):
            raise ValueError("Mismatch with original draw audit")
    return {
        "source": previous["source"],
        "products": previous["products"],
        "observations": previous["observations"],
        **summary,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path)
    parser.add_argument("--summary", type=Path, default=AUDIT)
    parser.add_argument("--graphs", type=Path)
    parser.add_argument(
        "--inspect", type=Path, help="Local sample with complete lines and labels"
    )
    args = parser.parse_args()
    paths = [
        p.resolve()
        for p in (args.catalog, args.summary, args.inspect, BASELINE, SUMMARY, REVIEW)
        if p
    ]
    if len(set(paths)) != len(paths) or (args.inspect and not args.catalog):
        parser.error("Use distinct paths and supply --catalog with --inspect")
    if args.catalog:
        rows = list(observations(args.catalog))
        labels = json.loads(REVIEW.read_bytes())
        report = summarize(rows, labels)
        args.summary.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
        if args.inspect:
            examples = [
                dict(r, label=l["label"])
                for s in SPLITS
                for r, l in zip(sample(rows, s), labels[s], strict=True)
            ]
            args.inspect.write_text(json.dumps(examples, indent=2) + "\n")
    else:
        report = json.loads(args.summary.read_bytes())
    if args.graphs:
        from scripts.draw_selection_figures import figures

        figures(report, args.graphs)
    for split in ("all", *SPLITS):
        print(split, report[split]["contexts"]["repeatable"])


if __name__ == "__main__":
    main()
