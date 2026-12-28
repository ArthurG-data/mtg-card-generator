"""Audit entry payments, explicit conditions and the five-power shortfall."""

import argparse
import json
import re
from pathlib import Path

import numpy as np

from models.color_bodies import training_rows
from models.mana_layers import ability_text, example
from models.mechanics import normalize
from models.rules_core import ABILITY_WORD, DICE, OPEN, QUOTED, REMINDER, describe_rules
from scripts import audit_color_generation as audit
from scripts.audit_ability_pricing import (
    SHARES,
    batch,
    comparison,
    evaluate,
    paragraphs,
    select,
)
from scripts.audit_activation_prices import MIN_GROUP, action
from scripts.audit_activation_sets import drafts, paired
from scripts.audit_mana_layers import FOLDS
from scripts.audit_vanilla import development_sample
from scripts.frozen_prices import check

SEEDS = range(281, 321)
ENTRY = re.compile(
    r"^when(?:ever)? (?:this creature|~|it) enters(?: the battlefield)?, "
)
PAYMENT = re.compile(
    r"^(?:you (?:may )?)?(?:pay|sacrifice|discard)\b|\byou may (?:pay|sacrifice|discard)\b"
)
CONDITION = re.compile(
    r"\b(?:if|unless|as long as|only if)\b|^max speed — |^whenever you commit a crime\b"
)
GROUPS = ("paid_entry", "conditional_entry", "plain_entry", "other_condition")
CONDITIONAL = ("paid_entry", "conditional_entry", "other_condition")


def classify(text):
    """Classify residual text after fixed entry counters have been removed."""
    previous = action(text)
    if previous and previous["group"] != "entry":
        return "activation"
    clauses = []
    for raw in REMINDER.sub("", normalize(text)).splitlines():
        line = " ".join(QUOTED.sub("an ability", raw).split())
        if not line:
            continue
        if clauses and (line.startswith("•") or DICE.match(line)):
            clauses[-1] += " " + line
        else:
            clauses.append(line)
    entry = []
    for clause in clauses:
        clean = ABILITY_WORD.sub("", clause)
        match = ENTRY.match(clean)
        if match:
            entry.append((clause, clean[match.end() :]))
    if entry:
        if any(
            line.startswith("as an additional cost to cast this spell,")
            for line in clauses
        ) or any(PAYMENT.search(body) for _, body in entry):
            return "paid_entry"
        if any(CONDITION.search(line) or OPEN.search(body) for line, body in entry):
            return "conditional_entry"
        return "plain_entry"
    if any(CONDITION.search(line) for line in clauses):
        return "other_condition"
    return "other"


def catalogue(path):
    _, cards = development_sample(path)
    rows = training_rows()
    items = ((r, c) for p, c in cards if (r := example(p, c)))
    for row, (base, card) in zip(rows, items, strict=True):
        if any(base[k] != v for k, v in row.items()):
            raise ValueError("Catalogue differs from the frozen training features")
        text = ability_text(card["text"])
        row.update(name=base["name"], kind=classify(text), single=paragraphs(text) == 1)
    return rows


def select_weights(labels, metrics):
    choices = {}
    for key in GROUPS:
        mask = labels == key
        choices[key] = (
            select(*(metrics[k][mask].mean(axis=0) for k in ("brier", "rps")))
            if mask.sum() >= MIN_GROUP
            else 4
        )
    return choices


def policies(kind, choices):
    idx = choices.get(kind, 4)
    return {
        "baseline": 4,
        "conditional": idx if kind in CONDITIONAL else 4,
        "all_entry": idx,
        "outside_entry": idx if kind == "other_condition" else 4,
    }


def without_shrink(row):
    """Mask only facts about shrinking a creature. Retain the ability stage."""
    return dict(
        row,
        facts={k: v for k, v in row["facts"].items() if not k.endswith("shrink enemy")},
    )


def shrink_probe(year, rows, mask, metrics):
    """Follow-up on expensive black cards. Never use these rows to set weights."""
    selected = [without_shrink(r) for r, keep in zip(rows, mask, strict=True) if keep]
    if not selected:
        return {}
    _, outcomes = batch((year, selected))
    np.testing.assert_allclose(
        [o["five"][0] for o in outcomes], metrics["five"][mask, 0], atol=1e-8
    )
    return {
        row["name"]: {
            key: float(o[key][-1]) for key in ("five", "bias", "rps", "brier")
        }
        for row, o in zip(selected, outcomes, strict=True)
    }


def summarize(rows, runs):
    report = {"shares": SHARES.tolist()}
    for year, end in FOLDS[1:]:
        prices, values = runs[year]
        check(year, prices)
        test = [r for r in rows if year <= r["year"] < end]
        if len(test) != len(values):
            raise ValueError("Incomplete replay")
        metrics = {k: np.array([r[k] for r in values]) for k in values[0]}
        labels = np.array([r["kind"] for r in test])
        if year == 2020:
            choices = select_weights(labels, metrics)
            report["choices"] = choices
        sets = np.array([r["set"] for r in test])
        high = np.array([r["mv"] in (5, 6) for r in test])
        black = np.array([set(r["pips"]) == {"B"} for r in test])
        actual = np.array([r["pt"][0] >= 5 for r in test])
        common = np.array([r["rarity"] == "common" for r in test])
        single = np.array([r["single"] for r in test])
        active = np.isin(labels, GROUPS)
        shrink = np.array(["enters: shrink enemy" in r["facts"] for r in test])
        entry = np.isin(labels, GROUPS[:3])
        masks = {
            "black_entry": black & high & entry,
            "black_shrink": black & high & shrink,
            "others_shrink": ~black & high & shrink,
            "black_remaining": black & high & ~entry,
            "black_entry_no_shrink": black & high & entry & ~shrink,
            "all_shrink": shrink,
            "all": np.ones(len(test), bool),
            "low": np.array([r["mv"] <= 3 for r in test]),
            "common": common,
            "uncommon": ~common,
            "single": active & single,
            "multiple": active & ~single,
            "black_five_six": black & high,
            "others_five_six": ~black & high,
            "other_colors": ~black,
            **{k: labels == k for k in GROUPS},
        }
        assignments = {
            k: np.array([policies(kind, choices)[k] for kind in labels])
            for k in ("conditional", "all_entry", "outside_entry")
        }
        period = {}
        for name, mask in masks.items():
            if not mask.any():
                continue
            record = {
                "cards": int(mask.sum()),
                "observed": int(actual[mask].sum()),
                "expected": metrics["five"][mask].sum(axis=0).tolist(),
                "bias": float(metrics["bias"][mask, -1].mean()),
                "added_mana": float(metrics["increment"][mask].mean()),
            }
            if name in GROUPS or name.startswith("black_"):
                record["grid"] = {
                    k: metrics[k][mask].mean(axis=0).tolist() for k in ("rps", "brier")
                }
            for policy, idx in assignments.items():
                record[policy] = {
                    k: comparison(
                        sets[mask], metrics[k][mask, -1], metrics[k][mask, idx[mask]]
                    )
                    for k in ("rps", "brier")
                }
                record[policy]["bias"] = float(metrics["bias"][mask, idx[mask]].mean())
                record[policy]["five"] = float(metrics["five"][mask, idx[mask]].sum())
                record[policy]["changed"] = int((idx[mask] != 4).sum())
            period[name] = record
        traces = []
        parts = {}
        for key in sorted(set(labels[high & black])):
            mask = high & black & (labels == key)
            parts[key] = {
                "cards": int(mask.sum()),
                "observed": int(actual[mask].sum()),
                "keywords": float(metrics["five"][mask, 0].sum()),
                "full": float(metrics["five"][mask, -1].sum()),
                "bias": float(metrics["bias"][mask, -1].mean()),
            }
        for i in np.flatnonzero(high & black):
            row = test[i]
            traces.append(
                {
                    **{
                        k: row[k]
                        for k in (
                            "set",
                            "name",
                            "mv",
                            "pt",
                            "rarity",
                            "kind",
                            "keys",
                            "facts",
                        )
                    },
                    "probabilities": metrics["five"][i].tolist(),
                    "keywords": float(metrics["five"][i, 0]),
                    "full": float(metrics["five"][i, -1]),
                    "bias": float(metrics["bias"][i, -1]),
                    "addition": float(metrics["increment"][i]),
                }
            )
        report[str(year)] = {
            "groups": period,
            "black_breakdown": parts,
            "without_shrink": shrink_probe(year, test, masks["black_shrink"], metrics),
            "trace": traces,
        }
    return report


def entry_policy(text, row, choices):
    kind = classify(text)
    row["kind"] = kind
    row["shrink"] = "enters: shrink enemy" in describe_rules(text)[2]
    return policies(kind, choices)


def summarize_sets(drafts, choices):
    real = [
        dict(r, color=audit.color(r["pips"]))
        for r in training_rows()
        if r["year"] >= audit.YEAR
    ]
    samples = [
        r for draft in drafts for r in paired(draft, choices, assign=entry_policy)
    ]
    methods = ("baseline", "default", "conditional", "all_entry", "outside_entry")

    def coverage(rows):
        return {
            "kinds": {
                k: sum(r["kind"] == k for r in rows)
                for k in (*GROUPS, "activation", "other")
            },
            "entry_shrink": sum(r["shrink"] for r in rows),
            "fallback": sum(bool(r.get("fallback")) for r in rows),
            "changed_bodies": {
                k: sum(r[k] != r["baseline"] for r in rows) for k in methods[1:]
            },
            "five": {k: sum(int(r[k][0] >= 5) for r in rows) for k in methods},
        }

    return {
        "seeds": [d[0] for d in drafts],
        "coverage": coverage(samples),
        "black_five_six": coverage(
            [r for r in samples if r["color"] == "B" and r["mv"] in (5, 6)]
        ),
        "all": audit.compare(real, samples, methods=methods),
        "tv_change_90": audit.uncertainty(real, samples, methods=methods),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    rows = catalogue(args.catalog)
    report = summarize(rows, evaluate(rows, args.workers))
    report["generation"] = summarize_sets(
        drafts(args.workers, seeds=SEEDS), report["choices"]
    )
    args.out.write_text(
        json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n"
    )
