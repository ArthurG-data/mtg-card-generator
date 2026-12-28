"""Check both directions of the color budget using only bundled features."""

import argparse
import json
from pathlib import Path

import numpy as np

from models.color_bodies import BodyAvailability, body_weights, training_rows
from models.mana_layers import COLOR_POWER, MANA_BASELINE, POWER_CUTOFF, forecast, score
from scripts.audit_mana_layers import metrics, paired_interval
from scripts.audit_mana_stats import COLORS


def study():
    rows = training_rows()
    train = [r for r in rows if r["year"] < 2024]
    test = [r for r in rows if r["year"] >= 2024]
    mv = np.array([r["mv"] for r in test])
    locked = forecast(MANA_BASELINE, train, test)[-1]
    prices = forecast(COLOR_POWER, train, test)[-1]
    low = np.array([r["pt"][0] <= POWER_CUTOFF for r in test])
    np.testing.assert_allclose(prices[low], locked[low], atol=1e-10, rtol=0)
    results = {
        "training_cards": len(train),
        "cards": len(test),
        "through_four": int(low.sum()),
        "mana": {
            MANA_BASELINE: metrics(score(locked, mv)),
            COLOR_POWER: metrics(score(prices, mv)),
        },
    }
    # Use all supported starting bodies here, before generator-specific combat filters.
    model = BodyAvailability(train, 2024)
    choices = body_weights(
        train, [(r, model.probabilities(r["pips"], r["rarity"])) for r in test]
    )
    records = []
    for r, options in zip(test, choices, strict=True):
        if not options:
            continue
        bodies = np.array(list(options))
        rarity_counts = model.pooled[r["rarity"]]
        pooled = np.array(
            [rarity_counts[b] * v["mana_probability"] for b, v in options.items()]
        )
        pooled /= pooled.sum()
        color = np.array([v["probability"] for v in options.values()])
        records.append(
            (
                r,
                [
                    (
                        float(np.sum((weights @ bodies - r["pt"]) ** 2)),
                        float(weights @ (bodies[:, 0] >= 5)),
                    )
                    for weights in (pooled, color)
                ],
            )
        )
    results["bodies"] = {}
    for key in ("all", *COLORS, "other"):
        selected = [
            (r, v)
            for r, v in records
            if key == "all"
            or (r["pips"][0] if len(set(r["pips"])) == 1 else "other") == key
        ]
        stats = np.array([v for _, v in selected])
        sets = [r["set"] for r, _ in selected]
        results["bodies"][key] = {
            "cards": len(sets),
            "sets": len(set(sets)),
            "observed_five_plus": float(
                np.mean([r["pt"][0] >= 5 for r, _ in selected])
            ),
            "change_90": paired_interval(sets, stats[:, 1, 0] - stats[:, 0, 0]),
            **{
                name: {
                    "squared_error": float(stats[:, i, 0].mean()),
                    "five_plus": float(stats[:, i, 1].mean()),
                }
                for i, name in enumerate(("pooled", "color"))
            },
        }
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.write_text(
        json.dumps(study(), indent=2, sort_keys=True, allow_nan=False) + "\n"
    )
