"""Measure starting size on the development catalogue and the #41 replay CSV.

Run audit_rules_gap.py --rebuild --cards output/rules-gap to refresh generated.csv.
No generator or fitted price changes. Keep the original text bands for matching.
"""

import argparse
import json
import sys
from collections import Counter
from math import isclose
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from models.creature_size import describe
from models.starting_size import counters
from scripts import audit_generator_budget as sets
from scripts.audit_rules import FROZEN
from scripts.audit_rules_gap import REPORT
from scripts.audit_vanilla import development_sample


def references(path):
    _, sample = development_sample(path)
    counts = Counter()
    unknown = []
    rows = []
    for product, card in sample:
        r = describe(product, card, include_zero=True)
        if r is None:
            continue
        state = counters(card["text"])
        body = r["power"], r["pt"] - r["power"]
        entry = state.on_entry(*body)
        resolved = state.after_triggers(*body)
        if r["pt"] == 0:
            if entry is None:
                unknown.append(r["name"])
                continue
            counts["zero_with_fixed_stats"] += 1
        if entry is None or resolved is None:
            raise ValueError(f"Nonviable reference {r['name']}")
        if r["year"] >= FROZEN:
            rows.append(
                {
                    "mv": r["mv"],
                    "group": r["set"],
                    "words": r["words"],
                    "flying": "flying" in r["abilities"],
                    "printed": r["pt"],
                    "entry": sum(entry),
                    "resolved": sum(resolved),
                }
            )
    return rows, {**counts, "unresolved_zero": sorted(unknown)}


def generated(card, field, stage):
    # The existing replay exports P+T. Generated designs have positive
    # toughness, so adding positive counters needs no assumption about P/T split.
    pt = card[field]
    if pt <= 0:
        raise ValueError("Expected a surviving body in the replay")
    if stage != "printed":
        state = counters(card["text"])
        if state.at_entry < 0 or state.triggered < 0:
            raise ValueError("Negative counters require separate power and toughness")
        pt += 2 * state.at_entry
        if stage == "resolved":
            pt += 2 * state.triggered
    return {**{k: card[k] for k in ("group", "mv", "words", "flying")}, "pt": pt}


def compare(cards, reference, prior):
    results = {}
    for stage in ("printed", "entry", "resolved"):
        real = [
            {**r, "pt": r[stage]}
            for r in reference
            if stage != "printed" or r["printed"] > 0
        ]
        methods = {
            k: [generated(card, k + "_body", stage) for card in cards]
            for k in ("words", "rules")
        }
        scores = {k: sets.matched_gap(group, real) for k, group in methods.items()}
        if stage == "printed":
            for k, score in scores.items():
                if score["cards"] != prior["matched"]["cards"] or not isclose(
                    score["distance"], prior["distance"][k]
                ):
                    raise ValueError("Replay differs from the saved comparison")
        if stage == "resolved":
            scores["distance_reduction"] = sets.advantage(
                {"current": methods["words"], "rules": methods["rules"]},
                real,
                "rules",
                "distance",
            )
        results[stage] = {"reference": len(real), **scores}
    return results


def study(catalog, csv):
    real, coverage = references(catalog)
    replay = pd.read_csv(csv, keep_default_na=False)
    saved = json.loads(REPORT.read_bytes())
    result = {"coverage": coverage}
    for key, seeds in [("2024", sets.SEEDS), ("replication", range(41, 81))]:
        batch = replay[replay.group.isin(seeds)]
        if (
            len(batch) != saved[key]["generated"]
            or batch.duplicated(["group", "pos"]).any()
        ):
            raise ValueError("Incomplete or duplicate replay")
        result[key] = compare(batch.to_dict("records"), real, saved[key])
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--generated", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(study(args.catalog, args.generated), indent=2, allow_nan=False))
