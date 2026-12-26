"""Leave each eligible product out of both the parent and the local profile pool."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from models.limited_atlas import (
    FEATURES,
    feature_matrix,
    load_atlas,
    peer_weights,
    training_pool,
)
from utils.constants import type_priority


def evaluate(pool: dict) -> dict:
    """Test the peer distribution alone, without user anchors or saved model data."""
    values = feature_matrix(pool)
    # Each empirical marginal is a CDF with jumps at the observed values.
    order = np.argsort(values, axis=0)
    sorted_values = np.take_along_axis(values, order, axis=0)
    widths = np.diff(sorted_values, axis=0)
    # Score the joint type/mana distribution within each rarity. Give each
    # product equal influence, even if it was a large reprint collection.
    rarities = ("common", "uncommon", "rare", "mythic")
    cells = [(rarity, t) for rarity in rarities for t in type_priority if t != "Battle"]
    counts = np.array(
        [
            [r["types"].get(rarity, {}).get(t, [0] * 7) for rarity, t in cells]
            for r in pool.values()
        ],
        float,
    )
    groups = {rarity: np.array([c[0] == rarity for c in cells]) for rarity in rarities}
    scores = {"global": [], "hierarchical": []}
    for i, (code, row) in enumerate(pool.items()):
        train = {k: r for k, r in pool.items() if k != code}
        for name, weights in (
            ("global", np.full(len(train), 1 / len(train))),
            ("hierarchical", peer_weights(train, row["family"], row["recipe"])),
        ):
            weights = np.insert(weights, i, 0)
            cdf = weights[order].cumsum(axis=0)
            crps = (((cdf[:-1] - (sorted_values[:-1] >= values[i])) ** 2) * widths).sum(
                axis=0
            )
            loss = 0
            for mask in groups.values():
                table = counts[:, mask, :].reshape(len(pool), -1)
                n = table.sum(axis=1)
                eligible = weights * (n > 0)
                # Add half a design across the whole joint table to avoid log(0).
                probs = (table + 0.5 / table.shape[1]) / (n[:, None] + 0.5)
                prediction = eligible @ probs / eligible.sum()
                loss -= table[i] @ np.log(prediction)
            scores[name].append([*crps, loss / counts[i].sum()])
    result = {"held_out_products": len(pool)}
    for name, values in scores.items():
        means = np.mean(values, axis=0)
        result[name] = {
            "feature_crps": dict(zip(FEATURES, means[:-1].tolist(), strict=True)),
            "joint_nats_per_design": float(means[-1]),
        }
    return result


if __name__ == "__main__":
    print(json.dumps(evaluate(training_pool(load_atlas())), indent=2, allow_nan=False))
