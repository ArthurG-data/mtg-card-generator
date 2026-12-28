"""Check both vanilla and keyword distributions against the pre-ability snapshot."""

from pathlib import Path

import numpy as np

from models.color_bodies import training_rows
from models.mana_layers import frozen_prices
from scripts.audit_mana_layers import FOLDS

REFERENCE = Path(__file__).resolve().parents[1] / "data/vanilla_keyword_v1.npz"


def check(year, prices):
    """Repeated distributions share a float32 row in the reference archive."""
    with np.load(REFERENCE, allow_pickle=False) as ref:
        expected = ref[str(year)][ref[f"{year}_index"]]
    np.testing.assert_allclose(
        prices,
        expected,
        rtol=0,
        atol=1e-6,
        err_msg=f"Vanilla or keyword forecast changed for the {year} fit",
    )
    return float(np.max(abs(prices - expected)))


def verify():
    rows = training_rows()
    results = {}
    for year, end in (*FOLDS, (2026, 2027)):
        train = [r for r in rows if r["year"] < year]
        if year == 2026:
            # Regression probes for the bundled generator fit, not a test period.
            test = [dict(r, year=year) for r in rows if r["year"] >= 2024]
        else:
            test = [r for r in rows if year <= r["year"] < end]
        results[year] = (len(test), check(year, frozen_prices(train, test)))
    return results


if __name__ == "__main__":
    for year, (cards, error) in verify().items():
        print(f"{year}   {cards:,} cards   maximum probability difference {error:.2g}")
