"""Play simplified expedition races between decks from the same draft table."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from generation.draft_matchups import run
from generation.draft_simulation import Pool


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cards", type=Path, help="Arrakis JSON export")
    parser.add_argument("--pods", type=int, default=128)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--compare",
        action="store_true",
        help="Also replace fully unsupported cards with the next draw",
    )
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.cards.resolve() == args.out.resolve():
        parser.error("Choose a separate output file")
    try:
        deck = json.loads(args.cards.read_bytes())
        report = run(Pool(deck["data"]), args.pods, args.seed, args.compare)
        report["set"] = deck.get("set_name")
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(
            json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf8"
        )
    except (KeyError, ValueError, OSError) as exc:
        parser.error(str(exc))
    print(
        f"Expedition model · {report['games_per_policy']:,} games per policy · {len(report['inert'])} unsupported designs"
    )
    for pair, stats in report["keep"]["pairs"].items():
        if not stats["games"]:
            continue
        row = report["coverage"][pair]
        extra = (
            f" · replace {report['replace']['pairs'][pair]['score']:.1%}"
            if args.compare
            else ""
        )
        print(
            f"{pair} · {row['seats']} decks · score {stats['score']:.1%}{extra} · unsupported spells {row['inert'] / max(1, row['spells']):.1%}"
        )


if __name__ == "__main__":
    main()
