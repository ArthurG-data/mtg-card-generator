"""Rebuild historical coverage from local atlas data or review a generated trace offline."""

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from generation.budget_trace import reconcile
from models.component_audit import audit_history, split_products
from models.limited_atlas import SNAPSHOT, load_atlas, training_pool

SUMMARY = ROOT / "data/component_audit_v1.json"


def history(path):
    atlas = load_atlas()
    pool = training_pool(atlas)
    split = split_products(pool)
    # These three products appear in the bundled v1 creature training snapshot.
    split["legacy_overlap"] = sorted(set(split["holdout"]) & {"EOE", "SPM", "TLA"})
    raw = path.read_bytes()
    result = audit_history(pool, json.loads(raw), split)
    result["source"] = {
        "products": len(atlas),
        "eligible": len(pool),
        "catalog_sha256": hashlib.sha256(raw).hexdigest(),
        "profiles_sha256": hashlib.sha256(SNAPSHOT.read_bytes()).hexdigest(),
    }
    return result


def review(data, trace):
    if trace["schema"] != 1 or not trace["cards"]:
        raise ValueError("Expected a nonempty v1 trace")
    numbers = set()
    for card in trace["cards"]:
        if (
            card["collector_number"] in numbers
            or card["name"] != card["history"][-1]["design"]["name"]
        ):
            raise ValueError("Duplicate collector number or inconsistent final name")
        numbers.add(card["collector_number"])
        for event in card["history"]:
            design = event["design"]
            if design["stat_model"]:
                reconcile(design["stat_model"], design["power"] + design["toughness"])
    template = Path(__file__).with_name("budget_review.html").read_text(encoding="utf8")
    payload = json.dumps([data, trace], separators=(",", ":"), allow_nan=False).replace(
        "<", r"\u003c"
    )
    return template.replace("/*AUDIT_DATA*/", payload)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, help="Local atlas input/tagged.json")
    parser.add_argument(
        "--summary",
        type=Path,
        default=SUMMARY,
        help="Aggregate snapshot to read, or write with --catalog",
    )
    parser.add_argument("--trace", type=Path, help="JSON from run_poc.py --budget-out")
    parser.add_argument("--out", type=Path, help="Write a self-contained HTML review")
    args = parser.parse_args()
    if bool(args.trace) != bool(args.out) or not (args.catalog or args.trace):
        parser.error("Use --catalog to rebuild or --trace and --out to render")
    paths = [
        p.resolve() for p in (args.trace, args.out, args.catalog, args.summary) if p
    ]
    if len(set(paths)) != len(paths):
        parser.error("Input and output paths must be distinct")
    if args.catalog:
        result = history(args.catalog)
        args.summary.write_text(
            json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n",
            encoding="utf8",
        )
    else:
        result = json.loads(args.summary.read_bytes())
    if args.trace:
        html = review(result, json.loads(args.trace.read_bytes()))
        args.out.write_text(html, encoding="utf8")


if __name__ == "__main__":
    main()
