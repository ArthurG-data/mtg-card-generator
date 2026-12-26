"""Draft an exported Arrakis set with eight bots per table and build 40-card decks."""

import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from generation.draft_simulation import Pool, run


def read_packs(pool, path):
    ids = {r["name"]: i for i, r in enumerate(pool.cards)}
    packs = np.full((24, 15), -1, dtype=int)
    with path.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            i, j = int(row["pack"]) - 1, int(row["card"]) - 1
            if not (0 <= i < 24 and 0 <= j < 15) or packs[i, j] != -1:
                raise ValueError(
                    "Expected unique pack and card positions from 1–24 and 1–15"
                )
            packs[i, j] = ids[row["name"]]
    if (packs < 0).any():
        raise ValueError("Missing cards in pack list")
    for pack in packs:
        counts = Counter(pool.cards[c]["rarity"] for c in pack)
        if len(set(pack)) != 15 or counts["common"] != 10 or counts["uncommon"] != 4:
            raise ValueError("Expected 15 distinct cards in a 10/4/1 pack")
    if sum(pool.cards[c]["rarity"] == "mythic" for c in packs.ravel()) != 3:
        raise ValueError("Expected three mythics across the 24 packs")
    return packs.reshape(3, 8, 15)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "cards", type=Path, help="JSON from run_poc.py --theme arrakis --export-json"
    )
    parser.add_argument("--pods", type=int, default=2000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--pack-list",
        type=Path,
        help="Replay a 24-pack CSV instead of dealing new packs",
    )
    parser.add_argument(
        "--compare",
        action="store_true",
        help="Replay every deal without synergy bonuses during picks",
    )
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        deck = json.loads(args.cards.read_bytes())
        pool = Pool(deck["data"])
        packs = read_packs(pool, args.pack_list) if args.pack_list else None
        result = {"set": deck.get("set_name"), "designs": pool.n}
        for strategy in ["synergy", "baseline"] if args.compare else ["synergy"]:
            report = run(
                pool,
                args.pods,
                args.seed,
                synergy=strategy == "synergy",
                trace=True,
                fixed_packs=packs,
            )
            result[strategy] = report
            all_seats = report["summary"]["all"]
            print(
                f"{strategy} · {all_seats['seats']:,} seats · supported plan {all_seats['has_plan']:.1%} · ordinary cards only {all_seats['independent_plan']:.1%} · mana ready {all_seats['mana_ready']:.1%}"
            )
    except (ValueError, KeyError, OSError) as exc:
        parser.error(str(exc))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    main()
