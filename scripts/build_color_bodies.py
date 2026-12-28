"""Export only the numerical and categorical features needed for offline generation."""

import argparse
import gzip
import json
from pathlib import Path

from models.mana_layers import example
from scripts.audit_vanilla import development_sample

FIELDS = (
    "set",
    "year",
    "mv",
    "pips",
    "rarity",
    "frame",
    "family",
    "pt",
    "stage",
    "keys",
    "words",
    "facts",
)
OUTPUT = Path(__file__).resolve().parents[1] / "data" / "color_bodies_v1.json.gz"


def snapshot(path):
    base, cards = development_sample(path)
    rows = [
        [r[k] for k in FIELDS]
        for product, card in cards
        if (r := example(product, card))
    ]
    data = {"source": base["source"], "fields": FIELDS, "rows": rows}
    raw = json.dumps(
        data, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()
    return gzip.compress(raw, mtime=0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=OUTPUT)
    args = parser.parse_args()
    args.out.write_bytes(snapshot(args.catalog))
