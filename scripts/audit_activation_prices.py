"""Compare the costs of identical effect text on entry and on activation."""

import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from models.color_bodies import training_rows
from models.mana_layers import SUPPORT, ability_text, example, frozen_prices
from models.mechanics import normalize
from models.rules_core import CLASSIC, REMINDER, keyword_line, payments
from scripts.audit_ability_pricing import (
    SHARES,
    comparison,
    evaluate,
    paragraphs,
    select,
)
from scripts.audit_mana_layers import FOLDS, paired_interval
from scripts.audit_vanilla import development_sample
from scripts.frozen_prices import check

COST = re.compile(
    r"(?:\{(?:\d+|[wubrgc])\})+|\{t\}|sacrifice (?:this creature|(?:a|an|another) [a-z -]+)"
)
ENTRY = "when this creature enters, "
MIN_GROUP = 20


def action(text):
    """Keep one literal effect and only costs the payment reader can itemize."""
    lines = []
    for raw in REMINDER.sub("", normalize(text)).splitlines():
        line = " ".join(raw.split())
        if not line:
            continue
        keywords = keyword_line(line)
        if keywords is None:
            lines.append(line)
        elif any(k.name not in CLASSIC for k in keywords):
            return None
    if len(lines) != 1:
        return None
    line = lines[0]
    if line.startswith(ENTRY):
        return {"group": "entry", "effect": line[len(ENTRY) :].rstrip(".")}
    cost, sep, effect = line.partition(": ")
    if not sep or not effect or not all(COST.fullmatch(x) for x in cost.split(", ")):
        return None
    pay = payments(cost)
    if "sacrifice itself" in pay:
        group = "self"
    elif "sacrifice" in pay:
        group = "other"
    elif "tap" in pay:
        group = "mana_tap" if "mana" in pay else "tap"
    else:
        group = "mana"
    return {
        "group": group,
        "effect": effect.rstrip("."),
        "mana": pay.get("mana", 0),
        "tap": "tap" in pay,
        "sacrifice": next(
            (item for item in cost.split(", ") if item.startswith("sacrifice ")), None
        ),
    }


def catalogue(path):
    _, cards = development_sample(path)
    rows = training_rows()
    features = ((r, c) for p, c in cards if (r := example(p, c)))
    for row, (base, card) in zip(rows, features, strict=True):
        if any(base[k] != v for k, v in row.items()):
            raise ValueError("Changed catalogue")
        text = ability_text(card["text"])
        row.update(action=action(text), single=paragraphs(text) == 1)
    return rows


def group(row):
    return row["action"]["group"] if row["action"] else None


def is_activation(row):
    return group(row) not in (None, "entry")


def choose(rows, metrics):
    def index(mask):
        return select(*(metrics[k][mask].mean(axis=0) for k in ("brier", "rps")))

    activated = np.array([is_activation(r) for r in rows])
    pooled = index(activated)
    choices = {"pooled": pooled}
    for key, n in Counter(group(r) for r in rows if is_activation(r)).items():
        if n >= MIN_GROUP:
            choices[key] = index(np.array([group(r) == key for r in rows]))
    return choices


def policies(row, choices):
    shared = choices["pooled"] if is_activation(row) else 4
    common = 3 if row["single"] and row["rarity"] == "common" else 4
    payment = choices.get(group(row), shared)
    return {
        "baseline": 4,
        "pooled": shared,
        "payment": payment,
        "common": common,
        "combined": payment if is_activation(row) else common,
    }


def context(row):
    return (
        row["pt"],
        row["pips"],
        row["rarity"],
        row["frame"],
        row["family"],
        tuple(row["keys"]),
    )


def contrast(rows, assignment, controls):
    cells = defaultdict(lambda: defaultdict(list))
    for row in rows:
        side = assignment(row)
        if side is not None:
            cells[row["action"]["effect"], controls(row)][side].append(row)
    deltas = []
    used = Counter()
    for sides in cells.values():
        if len(sides) != 2:
            continue
        deltas.append(
            np.mean([r["extra"] for r in sides[True]])
            - np.mean([r["extra"] for r in sides[False]])
        )
        used.update({"left": len(sides[True]), "right": len(sides[False])})
    out = {"groups": len(deltas), **used}
    if deltas:
        out.update(
            mean=float(np.mean(deltas)),
            median=float(np.median(deltas)),
            cheaper=sum(bool(v < 0) for v in deltas),
        )
        if len(deltas) > 1:
            out["leave_one_out"] = [
                float(fn((sum(deltas) - np.array(deltas)) / (len(deltas) - 1)))
                for fn in (min, max)
            ]
    return out


def matches(rows):
    candidates = [r for r in rows if r["action"]]
    active = [r for r in candidates if is_activation(r)]

    def sacrifice(r):
        return group(r) if group(r) in ("self", "other") else "none"

    def held(r):
        return r["action"]["sacrifice"], r["action"]["tap"]

    # Within the same text and non-mana costs, center both quantities.
    by_cost = defaultdict(list)
    for r in active:
        by_cost[r["action"]["effect"], held(r)].append(r)
    xys = []
    for rs in by_cost.values():
        values = np.array([[r["action"]["mana"], r["extra"]] for r in rs])
        if np.ptp(values[:, 0]) > 0:
            xys.append(values - values.mean(axis=0))
    slope = {"groups": len(xys)}
    if xys:
        x, y = np.concatenate(xys).T
        slope.update(cards=len(x), mana=float((x @ y) / (x @ x)))
    # A limit can appear as a separate sentence in the same paragraph.
    # Compare the identical benefit with and without that specific restriction.
    suffix = ". activate only once each turn"
    repeat = []
    for r in active:
        a = r["action"]
        if group(r) == "self" or (
            "activate only" in a["effect"] and not a["effect"].endswith(suffix)
        ):
            continue
        payload = a["effect"].removesuffix(suffix)
        repeat.append(
            dict(r, limited=payload != a["effect"], action=dict(a, effect=payload))
        )
    out = {
        "once_per_turn_minus_unlimited": contrast(
            repeat, lambda r: r["limited"], lambda r: (held(r), r["action"]["mana"])
        ),
        "activation_minus_entry": contrast(candidates, is_activation, lambda r: None),
        "same_body": contrast(candidates, is_activation, lambda r: r["pt"]),
        "same_body_rarity": contrast(
            candidates, is_activation, lambda r: (r["pt"], r["rarity"])
        ),
        "exact_context": contrast(candidates, is_activation, context),
        "tap_minus_no_tap": contrast(
            active,
            lambda r: r["action"]["tap"],
            lambda r: (r["action"]["sacrifice"], r["action"]["mana"]),
        ),
        "per_activation_mana": slope,
    }
    for payment in ("self", "other"):
        usable = [r for r in active if sacrifice(r) in (payment, "none")]
        out[payment + "_minus_no_sacrifice"] = contrast(
            usable,
            lambda r, p=payment: group(r) == p,
            lambda r: (r["action"]["tap"], r["action"]["mana"]),
        )
    return out


def examples(rows):
    """A few repeated instructions with enough examples to show both directions."""
    out = {}
    for effect in ("draw a card", "draw a card, then discard a card", "scry 1"):
        cases = [r for r in rows if r["action"] and r["action"]["effect"] == effect]
        out[effect] = {}
        for key, active in (("activated", True), ("entry", False)):
            prices = [r["extra"] for r in cases if is_activation(r) == active]
            if prices:
                out[effect][key] = {
                    "cards": len(prices),
                    "printed_extra": float(np.mean(prices)),
                }
    return out


def summarize(rows, runs):
    report = {"shares": SHARES.tolist()}
    development = []
    for year, end in FOLDS:
        test = [r for r in rows if year <= r["year"] < end]
        if year == 2010:
            prices = frozen_prices([r for r in rows if r["year"] < year], test)
        else:
            prices, values = runs[year]
        check(year, prices)
        extra = np.array([r["mv"] for r in test]) - prices[1] @ SUPPORT
        scored = [dict(r, extra=float(x)) for r, x in zip(test, extra, strict=True)]
        development.extend(scored)
        out = {"matches": matches(scored)}
        report[str(year)] = out
        if year == 2010:
            continue
        metrics = {k: np.array([v[k] for v in values]) for k in values[0]}
        if year == 2020:
            choices = choose(test, metrics)
            report["choices"] = choices
        sets = np.array([r["set"] for r in test])
        active = np.array([is_activation(r) for r in test])
        masks = {
            "all": np.ones(len(test), bool),
            "activated": active,
            "common_activated": active
            & np.array([r["rarity"] == "common" for r in test]),
            "uncommon_activated": active
            & np.array([r["rarity"] == "uncommon" for r in test]),
            "black_five_six": np.array(
                [r["mv"] in (5, 6) and set(r["pips"]) == {"B"} for r in test]
            ),
        }
        for key in ("entry", "mana", "tap", "mana_tap", "self", "other"):
            masks[key] = np.array([group(r) == key for r in test])
        retained = active & ~masks["self"]
        limited = np.array(
            [bool(r["action"]) and "only once" in r["action"]["effect"] for r in test]
        )
        masks["source_retained"] = retained
        masks["once_limit"] = retained & limited
        masks["no_tap_or_once_limit"] = (
            retained
            & ~limited
            & np.array([not (r["action"] or {}).get("tap") for r in test])
        )
        out["groups"] = {}
        assignments = [policies(r, choices) for r in test]
        indices = {k: np.array([d[k] for d in assignments]) for k in assignments[0]}
        for name, mask in masks.items():
            if not mask.any():
                continue
            bias = metrics["bias"][mask, -1]
            record = {
                "cards": int(mask.sum()),
                "printed_extra": float(extra[mask].mean()),
                "addition": float(metrics["increment"][mask].mean()),
                "bias": float(bias.mean()),
                "bias_90": paired_interval(sets[mask], bias),
            }
            out["groups"][name] = record
            if name in ("activated", "mana", "tap", "mana_tap", "self", "other"):
                record["grid"] = {
                    k: metrics[k][mask].mean(axis=0).tolist() for k in ("rps", "brier")
                }
            if name in (
                "all",
                "activated",
                "common_activated",
                "uncommon_activated",
                "black_five_six",
            ):
                record["vs_common"] = {
                    k: comparison(
                        sets[mask],
                        metrics[k][mask, indices["common"][mask]],
                        metrics[k][mask, indices["combined"][mask]],
                    )
                    for k in ("rps", "brier")
                }
                for policy in ("pooled", "payment", "common", "combined"):
                    idx = indices[policy]
                    record[policy] = {
                        k: comparison(
                            sets[mask],
                            metrics[k][mask, -1],
                            metrics[k][mask, idx[mask]],
                        )
                        for k in ("rps", "brier")
                    }
                    record[policy]["changed"] = int((idx[mask] != 4).sum())
                    if name == "black_five_six":
                        record[policy]["five_power"] = float(
                            metrics["five"][mask, idx[mask]].sum()
                        )
    report["examples"] = examples(development)
    report["combined_matches"] = matches(development)
    report["recent_matches"] = matches([r for r in development if r["year"] >= 2020])
    return report


if __name__ == "__main__":
    from scripts.audit_activation_sets import drafts, summarize_sets

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    rows = catalogue(args.catalog)
    report = summarize(rows, evaluate(rows, args.workers))
    report["generation"] = summarize_sets(drafts(args.workers), report["choices"])
    args.out.write_text(
        json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n"
    )
