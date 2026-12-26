"""Rebuild the vanilla budget and timing comparisons from the pinned catalog."""

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from models.component_audit import development_cards
from models.limited_atlas import SNAPSHOT, load_atlas, training_pool
from models.rarity_history import rarity_history
from models.vanilla_budget import classify, study


def development_sample(path):
    base = json.loads((ROOT / "data/component_audit_v1.json").read_bytes())
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != base["source"]["catalog_sha256"]:
        raise ValueError("Use the catalog pinned by the component audit")
    if (
        hashlib.sha256(SNAPSHOT.read_bytes()).hexdigest()
        != base["source"]["profiles_sha256"]
    ):
        raise ValueError("Use the atlas pinned by the component audit")
    counts = Counter()
    rows = list(
        development_cards(
            training_pool(load_atlas()), json.loads(raw), base["split"], counts
        )
    )
    if counts != base["counts"]:
        raise ValueError("Check the development sample before estimating")
    return base, rows


def historical(path):
    base, rows = development_sample(path)
    cards = [card for p, c in rows if (card := classify(p, c))]
    if len({c.name for c in cards}) != len(cards):
        raise ValueError("Check the sample or repeated names before estimating")
    return {
        "version": 1,
        "source": base["source"],
        "development": base["split"]["development"],
        **study(cards),
        "reprints": rarity_history(rows),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path)
    parser.add_argument(
        "--summary", type=Path, default=ROOT / "data/vanilla_budget_v1.json"
    )
    parser.add_argument("--graphs", type=Path)
    parser.add_argument("--card", help="Inspect primary matches by exact card name")
    args = parser.parse_args()
    if args.catalog:
        data = historical(args.catalog)
        args.summary.write_text(
            json.dumps(data, sort_keys=True, ensure_ascii=False) + "\n"
        )
    else:
        data = json.loads(args.summary.read_bytes())
    if args.graphs:
        from scripts.vanilla_figures import figures

        figures(data, args.graphs)

    def describe(key):
        c = data["cards"][key]
        pt = "/".join(map(str, c["pt"])) if c["pt"] else c["kind"]
        return f"{key} {c['cost']} {pt}"

    found = False
    panel = data["reprints"]
    if args.card in panel["histories"]:
        found = True
        for code, rarity in panel["histories"][args.card]:
            product = panel["products"][code]
            print(product["release"], code, product["family"], rarity)
    for name, report in data["comparisons"].items():
        base = report["same_family"]
        if args.card:
            for group in base["matches"]:
                for a, b, d in group:
                    if args.card in (
                        data["cards"][a]["name"],
                        data["cards"][b]["name"],
                    ):
                        found = True
                        print(name, describe(a), "->", describe(b), f"{d:+}")
        else:
            print(
                name,
                f"{base['matched']}/{base['eligible']} matched, {base['groups']} groups, mean {base['mean']}",
            )

    if args.card and not found:
        print("No primary comparison for this card.")


if __name__ == "__main__":
    main()
