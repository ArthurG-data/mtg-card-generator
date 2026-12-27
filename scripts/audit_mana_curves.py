"""Compare five vanilla stat curves under the locked chronological splits."""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from models.mana_layers import (
    BODY_CURVES,
    MANA_BASELINE,
    SUPPORT,
    example,
    forecast_layers,
    score,
)
from scripts.audit_mana_layers import FOLDS, metrics, run_method
from scripts.audit_mana_stats import COLORS, check_baseline, evaluation_sample
from scripts.audit_recent_mana import summarize
from scripts.audit_vanilla import development_sample

ROOT = Path(__file__).resolve().parents[1]


def select_curve(scores):
    """Select by printed mana RPS on the middle period alone."""
    return min(BODY_CURVES, key=lambda name: scores["2020"][name]["rps"])


def probe_curves(rows):
    """One colored symbol, the other stat fixed at 3, no abilities."""
    vanilla = [r for r in rows if r["stage"] == 0 and r["year"] < 2024]
    result = {"training_cards": len(vanilla)}
    for color in COLORS:
        same = [r for r in vanilla if set(r["pips"]) == {color}]
        result[color] = {}
        for axis, stat in enumerate(("power", "toughness")):
            test = [
                {
                    "year": 2024,
                    "stage": 0,
                    "rarity": "common",
                    "frame": "Creature",
                    "family": "expansion",
                    "pips": color,
                    "pt": (3, n) if axis else (n, 3),
                }
                for n in range(1, 7)
            ]
            table = {"above_three": sum(r["pt"][axis] > 3 for r in same)}
            for body in ("green_power", *BODY_CURVES):
                dist = forecast_layers(("student",), vanilla, test, body=body)[0]
                table[body] = (dist @ SUPPORT).tolist()
            result[color][stat] = table
    return result


def study(catalog, workers):
    base, cards = development_sample(catalog)
    saved = json.loads((ROOT / "data/mana_baseline_v1.json").read_bytes())
    if saved["model"] != MANA_BASELINE or saved["source"] != base["source"]:
        raise ValueError("Baseline model or catalogue changed")
    rows = [r for p, c in cards if (r := example(p, c))]
    actual, sets, tier, groups = evaluation_sample(rows)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        jobs = {
            "locked": pool.submit(run_method, MANA_BASELINE, rows),
            "neighbors": pool.submit(run_method, "neighbors", rows),
            **{k: pool.submit(run_method, "hybrid", rows, body=k) for k in BODY_CURVES},
        }
        final = {k: job.result()[0][-1] for k, job in jobs.items()}
    scores = score(final["locked"], actual)
    check_baseline(
        {k: {"cards": int(m.sum()), **metrics(scores[m])} for k, m in groups.items()},
        saved["scores"],
    )
    test = [r for a, b in FOLDS for r in rows if a <= r["year"] < b]
    size = np.array([sum(r["pt"]) for r in test])
    recent = groups["2020"] | groups["2024"]
    groups["recent"] = recent
    slices = {
        "small": size <= 4,
        "medium": (size > 4) & (size < 8),
        "large": size >= 8,
        "eight_to_ten": (size >= 8) & (size <= 10),
        "above_ten": size > 10,
        "at_most_ten": size <= 10,
        "vanilla": tier == 0,
        "keyword": tier == 1,
        "other": tier == 2,
        **{c: groups[c] for c in COLORS},
    }
    for period in ("recent", "2024"):
        for name, mask in slices.items():
            groups[f"{period}_{name}"] = groups[period] & mask
    # Sensitivity to the one recent 12/8 and the two vanillas above ten.
    groups["recent_vanilla_without_12_8"] = (
        recent & (tier == 0) & np.array([r["pt"] != (12, 8) for r in test])
    )
    groups["recent_vanilla_at_most_ten"] = recent & (tier == 0) & (size <= 10)
    groups["recent_other_above_ten"] = recent & (tier == 2) & (size > 10)
    results = {
        name: summarize(
            {k: v[mask] for k, v in final.items()}, actual[mask], sets[mask]
        )
        for name, mask in groups.items()
        if mask.any()
    }
    return {
        "model": MANA_BASELINE,
        "source": base["source"],
        "choice_from_2020_23": select_curve(results),
        "scores": results,
        "vanilla_probes": probe_curves(rows),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    args.out.write_text(
        json.dumps(
            study(args.catalog, args.workers), allow_nan=False, indent=2, sort_keys=True
        )
        + "\n"
    )
