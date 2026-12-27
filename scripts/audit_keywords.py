"""How does the price of a classic keyword change with mana cost?"""

import argparse
import json
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from models.creature_size import (
    ABILITIES,
    CURRENT,
    SECOND,
    Sizes,
    describe,
    read_text,
    tune,
)
from scripts import audit_generator_budget as audit
from scripts.audit_gap import absolute, average, misses, ranged, squared
from scripts.audit_pairs import compare as pairs
from scripts.audit_size import (
    DESIGNS,
    PERIODS,
    RESERVED,
    YEAR,
    load,
    reserved_rows,
    scorer,
)

TABLE = ROOT / "data/keywords_v1.json"
SUMMARY = ROOT / "data/keyword_prices_v1.json"
REUSED = ROOT / "data/keyword_prices_reused_v1.json"
VERSIONS = {"flat": SECOND, "by_mana": CURRENT}
KEYWORDS = tuple(a for a in ABILITIES if a != "draw")
MANA = range(1, 7)
BANDS = {"1-2": (1, 2), "3": (3, 3), "4": (4, 4), "5+": (5, 99)}
SINCE = 2005
DRAWS = 200
FROZEN_AT = 2024
QUERY = """
SELECT c.card_name, k.keyword_name
FROM card_catalog.unique_cards_ref c
JOIN card_catalog.card_keyword ck USING (unique_card_id)
JOIN card_catalog.keywords_ref k USING (keyword_id)
WHERE c.card_name = ANY(%s)
"""


def shape(keyword, text):
    """Is it printed alone, with a level or cost, as a label, or in a sentence?"""
    for line in text.splitlines():
        for part in re.split("[,;]", " ".join(line.split())):
            if part.strip() == keyword:
                return "plain"
            if found := re.match(rf"{re.escape(keyword)}(?: |—)(.*)", part.strip()):
                rest = found[1]
                if rest.startswith("— "):
                    return "ability word"
                if re.fullmatch(r"\d+", rest):
                    return "level"
                if rest.startswith("{") or "—" in part:
                    return "cost"
    return "sentence"


def export(path):
    """Read the database's keyword table for development creatures only."""
    from data.database import get_conn_string, get_connection
    from scripts.audit_vanilla import development_sample

    base, sample = development_sample(path)
    cards = [(r, c) for p, c in sample if (r := describe(p, c))]
    connection = get_connection(get_conn_string())
    connection.set_session(readonly=True)
    table = defaultdict(set)
    with connection.cursor() as cursor:
        cursor.execute(QUERY, ([c["name"] for _, c in cards],))
        for name, keyword in cursor.fetchall():
            table[name].add(keyword.lower())
    kinds, seen, recent = defaultdict(Counter), Counter(), Counter()
    same = found = listed = 0
    unmatched = []
    for r, c in cards:
        mine = {a for a in read_text(c["text"])[0] if a != "draw"}
        theirs = table[c["name"]] & set(KEYWORDS)
        same += table[c["name"]] == {k.lower() for k in c["kw"]}
        found += len(mine & theirs)
        listed += len(theirs)
        unmatched += [[c["name"], k] for k in sorted(mine ^ theirs)]
        for k in table[c["name"]]:
            kinds[k][shape(k, c["text"])] += 1
            seen[k] += 1
            recent[k] += r["year"] >= 2020
    return {
        "version": 1,
        "source": base["source"],
        "table": "card_catalog.keywords_ref",
        "creatures": len(cards),
        "same_as_catalogue": same,
        "priced_keywords": {"in_table": listed, "read": found, "differ": unmatched},
        "keywords": {
            k: {
                "kind": kinds[k].most_common(1)[0][0],
                "creatures": seen[k],
                "since_2020": recent[k],
            }
            for k in sorted(seen)
        },
    }


def errors(creatures, sizes, gaps):
    weight, out = sizes["flat"].weight, {}
    named = sizes["by_mana"].creatures
    for period, (a, z) in PERIODS.items():
        ids = [i for i in gaps["flat"] if a <= creatures[i]["year"] < z]
        groups = {
            "all": ids,
            "with_keyword": [i for i in ids if named[i]["abilities"]],
            "flying": [i for i in ids if "flying" in named[i]["abilities"]],
        }
        flat, curved = (squared(gaps[k], weight) for k in VERSIONS)
        out[period] = {
            name: {
                "error": {k: squared(g, weight)(some) for k, g in gaps.items()},
                "absolute_miss": {k: absolute(g, some) for k, g in gaps.items()},
                "average": {k: average(g)(some) for k, g in gaps.items()},
                "error_removed": ranged(
                    creatures,
                    gaps,
                    some,
                    lambda s, a=flat, b=curved: 1 - b(s) / a(s),
                ),
            }
            for name, some in groups.items()
        }
    return out


def own_price(sizes, coef, ability, mv):
    """P+T given up beside a creature that differs only in this keyword.

    A budget also charges a shared part for having any ability at all.
    """
    j = sizes.start + ABILITIES.index(ability)
    return -float(coef[j] + coef[j - len(ABILITIES)] * (mv - 3) / 2)


def curves(creatures):
    """Fitted price at each mana cost, with ranges from refitting on resampled sets."""
    groups = defaultdict(list)
    for r in creatures:
        groups[r["set"]].append(r)
    sets, rng = sorted(groups), random.Random(1)
    setting = CURRENT["half_life"], CURRENT["shrink"]

    def measure(some):
        sizes = Sizes(some)
        coef = sizes.fit(YEAR, *setting)
        return {(a, m): own_price(sizes, coef, a, m) for a in KEYWORDS for m in MANA}

    value = measure(creatures)
    draws = [
        measure([r for s in rng.choices(sets, k=len(sets)) for r in groups[s]])
        for _ in range(DRAWS)
    ]

    def limits(function):
        return [
            float(np.quantile([function(d) for d in draws], q)) for q in (0.05, 0.95)
        ]

    out = {}
    for a in KEYWORDS:

        def slope(d, a=a):
            return (d[a, 6] - d[a, 1]) / 5

        out[a] = {
            "price": [value[a, m] for m in MANA],
            "range_90": [limits(lambda d, a=a, m=m: d[a, m]) for m in MANA],
            "per_mana": slope(value),
            "per_mana_range_90": limits(slope),
        }
    return out


def observed(creatures):
    """P+T given up by cost band, assuming no curve. One keyword is hidden at a time."""
    named, out = Sizes(creatures).creatures, {}
    for a in KEYWORDS:
        hidden = [
            {**r, "abilities": [b for b in r["abilities"] if b != a], "mixed": []}
            for r in named
        ]
        sizes = Sizes(hidden)
        gap = sizes.x @ sizes.fit(YEAR, None, 1) - sizes.y
        out[a] = {}
        for band, (lo, hi) in BANDS.items():
            some = [
                float(gap[i])
                for i, r in enumerate(named)
                if a in r["abilities"] and r["year"] >= SINCE and lo <= r["mv"] <= hi
            ]
            out[a][band] = {
                "cards": len(some),
                "price": mean(some) if some else None,
                "error": float(np.std(some) / len(some) ** 0.5) if some else None,
            }
    return out


def flying_gap(rows, low, high):
    """How much smaller flyers are than other creatures at the same mana value."""
    some = [r for r in rows if low <= r["mv"] <= high]
    groups = defaultdict(lambda: ([], []))
    for r in some:
        groups[r["mv"]][r["flying"]].append(r["pt"])
    usable = [v for v in groups.values() if all(v)]
    n = sum(len(v[1]) for v in usable)
    return {
        "flyers": n,
        "gap": sum(len(v[1]) * (mean(v[0]) - mean(v[1])) for v in usable) / n,
    }


def generated(creatures):
    from generation.budget_builder import BudgetBuilder

    builders = {
        "current": None,
        **{k: BudgetBuilder(FROZEN_AT, setting=v) for k, v in VERSIONS.items()},
    }
    rows, status, same = audit.generate(audit.SEEDS, builders=builders)
    reference = audit.printed(creatures, FROZEN_AT)
    spans = {"1-3": (1, 3), "4+": (4, 6)}
    return {
        "status": status,
        "same_cards": same,
        "flying": {
            k: {
                name: {
                    **flying_gap(some, *span),
                    "range_90": audit.ranged(
                        some, lambda x, s=span: flying_gap(x, *s)["gap"]
                    ),
                }
                for name, span in spans.items()
            }
            for k, some in {"printed": reference, **rows}.items()
        },
        "matched": {
            **{k: audit.matched_gap(v, reference) for k, v in rows.items()},
            "floor": audit.floor(rows["current"], reference),
        },
        "advantage": {
            k: audit.advantage(rows, reference, k, "distance") for k in VERSIONS
        },
    }


def study(data, creatures):
    designs = json.loads(DESIGNS.read_bytes())
    sizes = {k: Sizes(creatures, v) for k, v in VERSIONS.items()}
    gaps = {k: misses(s, 2010, YEAR) for k, s in sizes.items()}
    return {
        "version": 1,
        "source": data["source"],
        "settings": VERSIONS,
        "chosen": tune(sizes["by_mana"], scorer(sizes["by_mana"], designs))["chosen"],
        "periods": errors(creatures, sizes, gaps),
        "simple_cards": {
            k: {n: scorer(s, designs)(s.setting, *p) for n, p in PERIODS.items()}
            for k, s in sizes.items()
        },
        "pairs": {
            k: {n: pairs(s, designs, *p)["pair"]["crps"] for n, p in PERIODS.items()}
            for k, s in sizes.items()
        },
        "curves": curves(creatures),
        "observed": observed(creatures),
        "generated": generated(creatures),
    }


def reused(path, creatures):
    """Score the three sets opened in earlier tests. They are supporting evidence."""
    base, new = reserved_rows(path)
    everything = creatures + new
    start, stop = min(r["year"] for r in new), max(r["year"] for r in new) + 1
    gaps, sizes = {}, {k: Sizes(everything, v) for k, v in VERSIONS.items()}
    for k, s in sizes.items():
        gaps[k] = {
            i: v for i, v in misses(s, start, stop).items() if i >= len(creatures)
        }
    flat, curved = (squared(gaps[k], sizes["flat"].weight) for k in VERSIONS)
    ids = sorted(gaps["flat"])
    named = [i for i in ids if sizes["by_mana"].creatures[i]["abilities"]]
    return {
        "version": 1,
        "source": base["source"],
        "sets": list(RESERVED),
        "cards": {"all": len(ids), "with_keyword": len(named)},
        "error_removed": {
            "all": 1 - curved(ids) / flat(ids),
            "with_keyword": 1 - curved(named) / flat(named),
        },
        "error_removed_by_set": {
            s: 1 - curved(some) / flat(some)
            for s in RESERVED
            for some in [[i for i in ids if everything[i]["set"] == s]]
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--database", type=Path, help="Export the keyword table for this catalogue"
    )
    parser.add_argument("--rebuild", action="store_true", help="Rerun the study")
    parser.add_argument("--reused", type=Path, help="Score the three opened sets")
    parser.add_argument("--graphs", type=Path)
    args = parser.parse_args()
    if not any(vars(args).values()):
        parser.error("Choose --database, --rebuild, --reused or --graphs")
    if args.database:
        TABLE.write_text(json.dumps(export(args.database), sort_keys=True) + "\n")
    data, creatures = load()
    if args.rebuild:
        SUMMARY.write_text(json.dumps(study(data, creatures), sort_keys=True) + "\n")
    if args.reused:
        result = reused(args.reused, creatures)
        REUSED.write_text(json.dumps(result, sort_keys=True) + "\n")
    if args.graphs:
        from scripts.keyword_figures import figures

        figures(
            json.loads(SUMMARY.read_bytes()),
            json.loads(TABLE.read_bytes()),
            args.graphs,
        )


if __name__ == "__main__":
    main()
