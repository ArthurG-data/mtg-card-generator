"""Rarity changes among observed reprints, kept separate from original designs."""

from collections import Counter, defaultdict
from itertools import pairwise

from models.vanilla_budget import RARITIES, era

# A name alone cannot establish that the underlying design stayed fixed.
DESIGN = (
    "cost",
    "mv",
    "color",
    "front",
    "subs",
    "supers",
    "layout",
    "power",
    "toughness",
    "kw",
    "text",
)


def transitions(histories, products, families=None):
    """Filter before pairing so a special release cannot reset the regular baseline."""
    bins = defaultdict(Counter)
    for history in histories.values():
        selected = [
            (code, r)
            for code, r in history
            if families is None or products[code]["family"] in families
        ]
        for (a, old), (b, new) in pairwise(selected):
            previous, current = products[a], products[b]
            if previous["release"] >= current["release"]:
                raise ValueError(
                    "Rarity changes require distinct, increasing release dates"
                )
            period = era(int(current["release"][:4]))
            bins[period, current["family"]][old, new] += 1
    records = []
    for (period, family), matrix in sorted(bins.items()):
        down = sum(
            n
            for (old, new), n in matrix.items()
            if RARITIES.index(old) > RARITIES.index(new)
        )
        same = sum(n for (old, new), n in matrix.items() if old == new)
        total = sum(matrix.values())
        records.append(
            {
                "era": period,
                "family": family,
                "total": total,
                "down": down,
                "same": same,
                "up": total - down - same,
                "matrix": {
                    old: {new: matrix[old, new] for new in RARITIES} for old in RARITIES
                },
            }
        )
    return records


def rarity_history(rows):
    """Use the entire eligible development panel, including reprints and spells."""
    products = {}
    by_name = defaultdict(list)
    for product, card in rows:
        code = card["code"]
        products[code] = {"release": product["release"], "family": product["family"]}
        by_name[card["name"]].append(card)
    histories = {}
    for name, printings in by_name.items():
        if len(printings) < 2:
            continue
        printings.sort(key=lambda c: products[c["code"]]["release"])
        for card in printings[1:]:
            if not card["reprint"] or any(card[k] != printings[0][k] for k in DESIGN):
                raise ValueError(f"Check design identity for {name}")
        histories[name] = [[c["code"], c["rarity"]] for c in printings]
    return {
        "products": products,
        "histories": histories,
        "all": transitions(histories, products),
        "regular": transitions(histories, products, {"core", "expansion"}),
    }
