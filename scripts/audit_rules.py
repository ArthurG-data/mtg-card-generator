"""Rebuild development-only features and compare rules-aware budgets."""

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np

from generation.budget_builder import BudgetBuilder
from models.creature_size import CURRENT, Sizes, describe
from models.rules_budget import AMOUNTS, DATA, READER, RULES, RuleSizes, load_rules
from models.rules_core import CLASSIC, describe_rules
from scripts import audit_generator_budget as sets
from scripts.audit_gap import misses
from scripts.audit_size import PERIODS, YEAR, load
from scripts.audit_vanilla import development_sample


def extract(path):
    base, sample = development_sample(path)
    names, rows = {}, []
    counts = Counter()
    check = CLASSIC | {"ward", "toxic", "scry", "surveil"}
    matches = {k: Counter() for k in sorted(check)}
    for product, card in sample:
        if not (r := describe(product, card)):
            continue
        abilities, words, facts, trace = describe_rules(card["text"])
        encoded = [
            [names.setdefault(k, len(names)), n] for k, n in sorted(facts.items())
        ]
        rows.append([r["set"], r["name"], abilities, words, encoded])
        if r["words"]:
            counts["with_other_text"] += 1
            counts["unread"] += bool(trace["unread"])
            counts["some_fact"] += any(k != "unread" for k in facts)
        expected = {k.lower() for k in card["kw"]} & check
        found = (
            {k["name"] for k in trace["keywords"]}
            | {c["effect"] for c in trace["effects"]}
        ) & check
        for k in expected | found:
            matches[k]["catalogue"] += k in expected
            matches[k]["read"] += k in found
            matches[k]["both"] += k in expected & found
    return {
        "source": base["source"],
        "names": list(names),
        "counts": counts,
        "matches": matches,
        "rows": rows,
    }


SUMMARY = ROOT / "data/rules_study_v1.json"
VERSIONS = {"words": CURRENT, "reader": READER, "amounts": AMOUNTS, "rules": RULES}
FROZEN = 2024


def backtest():
    data, creatures = load()
    parsed = load_rules(data, creatures)
    codes = np.unique([r["set"] for r in creatures], return_inverse=True)[1]
    errors = {}
    for name, setting in VERSIONS.items():
        model = (
            Sizes(creatures, setting) if name == "words" else RuleSizes(parsed, setting)
        )
        gaps = misses(model, 2010, YEAR)
        errors[name] = np.array(
            [model.weight[i] * gaps.get(i, 0) ** 2 for i in range(len(parsed))]
        )

    def group(mask):
        groups = np.unique(codes[mask])
        draws = np.random.default_rng(21).choice(groups, (1000, len(groups)))
        totals = {
            k: np.bincount(codes[mask], weights=v[mask]) for k, v in errors.items()
        }

        def gain(first, last):
            a, b = totals[first], totals[last]
            samples = 1 - b[draws].sum(axis=1) / a[draws].sum(axis=1)
            return {
                "value": float(1 - b.sum() / a.sum()),
                "range_90": np.quantile(samples, [0.05, 0.95]).tolist(),
            }

        return {
            "cards": int(mask.sum()),
            "sets": len(groups),
            "error": {k: float(v[mask].mean()) for k, v in errors.items()},
            "reader": gain("words", "reader"),
            "amounts": gain("reader", "amounts"),
            "color": gain("amounts", "rules"),
            "total": gain("words", "rules"),
        }

    numbered = np.array(
        [any(k.startswith("amount: ") for k in r["facts"]) for r in parsed]
    )
    flyers = np.array(["flying" in r["abilities"] for r in parsed])
    out = {}
    for name, (a, z) in PERIODS.items():
        mask = (a <= model.year) & (model.year < z)
        out[name] = {
            "all": group(mask),
            "numbered": group(mask & numbered),
            "flyers": group(mask & flyers),
        }
    return out


def generated():
    builders = {
        "current": None,
        "words": BudgetBuilder(FROZEN, setting=CURRENT),
        "rules": BudgetBuilder(FROZEN, setting=RULES),
    }
    rows, status, same = sets.generate(sets.SEEDS, builders=builders)
    reference = sets.printed(load()[1], FROZEN)
    by_length = {}
    for band in ("none", "short", "long"):

        def select(group, band=band):
            return [r for r in group if sets.lengths(r["words"]) == band]

        printed = select(reference)
        by_length[band] = {
            "printed": len(printed),
            "generated": len(select(rows["rules"])),
        }
        if any(len(v) >= sets.MIN_PRINTED for v in sets.cells(printed).values()):
            by_length[band].update(
                {
                    k: sets.matched_gap(select(group), printed)
                    for k, group in rows.items()
                }
            )
    return {
        "by_length": by_length,
        "same_cards": same,
        "status": status,
        "seeds": len(sets.SEEDS),
        "size": sets.SIZE,
        "before": FROZEN,
        "printed": len(reference),
        "cards": len(rows["rules"]),
        "matched": {
            name: sets.matched_gap(group, reference) for name, group in rows.items()
        },
        "closer": sets.advantage(
            {"current": rows["words"], "rules": rows["rules"]},
            reference,
            "rules",
            "distance",
        ),
    }


def prices():
    builder = BudgetBuilder(setting=RULES)

    def price(text, color="U"):
        slot = {"mv": 3, "pips": color, "rarity": "common"}
        return sum(builder.sizes.price_rules(slot, YEAR, text)[1].values())

    def enters(line):
        return price("When this creature enters, " + line + ".")

    return {
        "flying": {c: price("Flying", c) for c in "WUBRG"},
        "scry": [enters(f"scry {n}") for n in (1, 2, 3)],
        "draw": [enters("draw " + n) for n in ("a card", "two cards", "three cards")],
        "token": [
            enters(f"create a {n}/{n} green Elf creature token") for n in (1, 2, 3)
        ],
        "life": [enters(f"you gain {n} life") for n in (1, 2, 3)],
        "ward": [price(f"Ward {{{n}}}") for n in (1, 2, 3)],
        "cycling": [price(f"Cycling {{{n}}}") for n in (1, 2, 3)],
        "toxic": [price(f"Toxic {n}") for n in (1, 2, 3)],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extract", type=Path, help="Re-read the pinned catalogue")
    parser.add_argument("--rebuild", action="store_true")
    parser.add_argument("--graphs", type=Path)
    parser.add_argument("--text", help="Show one three-mana common's rules and prices")
    parser.add_argument("--color", choices=list("WUBRG"), default="U")
    args = parser.parse_args()
    if args.extract:
        table = extract(args.extract)
        DATA.write_text(json.dumps(table, separators=(",", ":")) + "\n")
    if args.rebuild:
        result = {
            "settings": VERSIONS,
            "periods": backtest(),
            "prices": prices(),
            "generated": generated(),
        }
        SUMMARY.write_text(json.dumps(result, sort_keys=True, allow_nan=False) + "\n")
    if args.graphs:
        from scripts.rules_figures import figures

        figures(json.loads(SUMMARY.read_bytes()), args.graphs)
    if args.text:
        slot = {"mv": 3, "pips": args.color, "rarity": "common"}
        abilities, cost, trace = BudgetBuilder(setting=RULES).sizes.price_rules(
            slot, YEAR, args.text.replace("\\n", "\n")
        )
        print(
            json.dumps(
                {"abilities": abilities, "prices": cost, "rules": trace}, indent=2
            )
        )
    if not any((args.extract, args.rebuild, args.graphs, args.text)):
        parser.error("Choose --extract, --rebuild, --graphs or --text")


if __name__ == "__main__":
    main()
