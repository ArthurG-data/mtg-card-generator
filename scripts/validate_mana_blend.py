"""Score the frozen size blend on the three previously opened expansions and MBC."""

import argparse
import json
from collections import Counter
from pathlib import Path

import numpy as np

from models.component_audit import development_cards
from models.limited_atlas import load_atlas, training_pool
from models.mana_layers import MANA_BASELINE, example, forecast, score
from scripts.audit_mana_layers import metrics
from scripts.audit_vanilla import development_sample

EXPANSIONS = ("EOE", "SPM", "TLA")
# Last development fold from audit_recent_mana, fitted on 2010–23 forecasts.
LOCKED_SHARE = (0.9644213500322303, 0.5344677759006803, 0.3350259722619046)


def check_split(split, pool):
    dev = set(split["development"])
    later = set(split["holdout"])
    if (
        set(EXPANSIONS) != set(split["legacy_overlap"])
        or not set(EXPANSIONS) <= later
        or split["later_other"] != ["MBC"]
        or "MBC" in later
        or dev & (later | {"MBC"})
        or max(pool[k]["release"] for k in dev)
        >= min(pool[k]["release"] for k in (*EXPANSIONS, "MBC"))
    ):
        raise ValueError("Expected the original development and evaluation split")


def frozen_blend(locked, neighbors, pt):
    alpha = np.asarray(LOCKED_SHARE)[np.digitize(pt, [5, 8]), None]
    return alpha * locked + (1 - alpha) * neighbors


def compare(rows, locked, neighbors):
    sets = np.array([r["set"] for r in rows])
    pt = np.array([sum(r["pt"]) for r in rows])
    actual = np.array([r["mv"] for r in rows])
    expansions = np.isin(sets, EXPANSIONS)
    groups = {
        "expansions": expansions,
        **{k: sets == k for k in (*EXPANSIONS, "MBC")},
        **{"without_" + k: expansions & (sets != k) for k in EXPANSIONS},
        "small": expansions & (pt <= 4),
        "medium": expansions & (pt > 4) & (pt < 8),
        "large": expansions & (pt >= 8),
        "above_ten": expansions & (pt > 10),
    }
    predictions = {
        "locked": locked,
        "neighbors": neighbors,
        "blend": (locked + neighbors) / 2,
        "weighted": frozen_blend(locked, neighbors, pt),
    }
    scores = {k: score(v, actual) for k, v in predictions.items()}
    return {
        name: {
            "cards": int(mask.sum()),
            **{k: metrics(v[mask]) for k, v in scores.items() if mask.any()},
        }
        for name, mask in groups.items()
    }


def validate(path):
    base, sample = development_sample(path)
    pool = training_pool(load_atlas())
    check_split(base["split"], pool)
    train = [r for p, c in sample if (r := example(p, c))]
    later = development_cards(
        pool,
        json.loads(path.read_bytes()),
        {"development": [*EXPANSIONS, "MBC"]},
        Counter(),
    )
    test = [r for p, c in later if (r := example(p, c))]
    if not set(EXPANSIONS) <= {r["set"] for r in test}:
        raise ValueError("Missing expansion examples")
    if {r["name"] for r in train} & {r["name"] for r in test}:
        raise ValueError("Repeated training design in evaluation sample")
    queries = [{k: v for k, v in r.items() if k != "mv"} for r in test]
    locked = forecast(MANA_BASELINE, train, queries)[-1]
    neighbors = forecast("neighbors", train, queries)[-1]
    return {
        "source": base["source"],
        "train_cards": len(train),
        "model": MANA_BASELINE,
        "locked_share": LOCKED_SHARE,
        "scores": compare(test, locked, neighbors),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.write_text(
        json.dumps(validate(args.catalog), indent=2, sort_keys=True, allow_nan=False)
        + "\n"
    )
