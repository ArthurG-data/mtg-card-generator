"""Reduce a local Limited Atlas study to public, aggregate generator inputs."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from utils.constants import type_priority

RARITIES = ("common", "uncommon", "rare", "mythic")


def build(atlas: Path):
    def rows(table):
        with (atlas / "output" / f"{table}.csv").open(encoding="utf8") as f:
            yield from csv.DictReader(f)

    cards = json.loads((atlas / "input" / "tagged.json").read_bytes())
    links = defaultdict(list)
    for r in rows("networks"):
        links[r["code"]].append((r["link"], r["signal_A"], r["signal_B"]))

    for row in rows("sets"):
        code = row["code"]
        pool = cards[code]
        if len(pool) != int(row["n"]):
            raise ValueError(f"Catalog and set totals disagree for {code}")
        # Pack observations include inserts. Design distributions use native fronts.
        slots = float(row["nonbasic_slots"])
        features = {
            name: round(float(row[name]) / slots, 6)
            for name in (
                "creatures",
                "early_bodies",
                "interaction",
                "fixing",
                "gold",
                "words",
            )
        }
        features["nonland_mv"] = float(row["nonland_mv"])
        types = {}
        roles = {link: {} for link, _, _ in links[code]}
        for card in pool:
            rarity = card["rarity"]
            if card["src"] != code or rarity not in RARITIES:
                continue
            primary = min(
                card["front"], key=lambda t: type_priority.get(t, 100), default=None
            )
            if primary not in type_priority or primary == "Battle":
                continue
            hist = types.setdefault(rarity, {}).setdefault(primary, [0] * 7)
            hist[min(6, int(card["mv"]))] += 1
            for link, a, b in links[code]:
                # Neither, A only, B only, both. Never double-count a design.
                state = int(a in card["tags"]) + 2 * int(b in card["tags"])
                roles[link].setdefault(rarity, [0] * 4)[state] += 1
        yield {
            "code": code,
            "family": row["family"],
            "recipe": row["recipe"],
            "release": row["release"],
            "features": features,
            "types": types,
            "roles": roles,
            "signals": {link: [a, b] for link, a, b in links[code]},
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("atlas", type=Path)
    parser.add_argument(
        "--output", type=Path, default=ROOT / "data/limited_atlas_v1.jsonl"
    )
    args = parser.parse_args()
    content = "".join(
        json.dumps(r, separators=(",", ":"), sort_keys=True) + "\n"
        for r in build(args.atlas)
    )
    args.output.write_text(content, encoding="utf8")
