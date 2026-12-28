"""Measure alternative uses of expensive printed creatures in development sets."""

import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from models.mana_layers import example
from scripts.audit_mana_layers import paired_interval
from scripts.audit_mana_stats import fit_contrasts
from scripts.audit_mana_tiers import context
from scripts.audit_vanilla import development_sample

CYCLE = re.compile(
    r"^(?P<land>plains|island|swamp|mountain|forest|basic land|artifact land)?cycling\s+"
)
SUBSTITUTE = re.compile(
    r"^(?:affinity for |(?:convoke|improvise|delve|assist|emerge)\b)"
)
ALT = re.compile(
    r"^(?:(?:ninjutsu|evoke|blitz|dash|madness|bestow|plot|foretell|surge|spectacle)\s+|suspend \d+\s*—\s*)"
)
GRAVE = re.compile(
    r"^(?:unearth|encore|escape|embalm|eternalize|scavenge|renew)\b"
    r"|(?:cast|return|put) this card from your graveyard"
    r"|exile this card from your graveyard:|this card is in your graveyard"
)
HAND = re.compile(r"(?:discard this card|exile this card from your hand):")
ROUTES = (
    "cycling",
    "landcycling",
    "reduction",
    "alternate",
    "hand",
    "graveyard",
    "other",
    "any",
    "early",
    "early_other",
)


def payment(text):
    """Fixed mana payment at the start of an activation or alternative cost."""
    cost = re.match(r"(?:\{(?:\d+|[wubrgc]|[wubrg]/[wubrg])\})+(?!\{)", text)
    if not cost:
        return None
    return sum(
        int(s) if s.isdigit() else 1 for s in re.findall(r"\{([^}]+)\}", cost[0])
    )


def classify(text, mv):
    """Separate self-cost changes, lower payments, hand effects and graveyard use."""
    options = {k: False for k in ROUTES}

    def record(kind, amount):
        if amount is None or amount >= mv:
            return
        options[kind] = True
        if amount <= 3:
            options["early"] = True
            if kind not in ("cycling", "landcycling"):
                options["early_other"] = True

    for raw in text.lower().splitlines():
        line = re.sub(r"\([^()]*\)", "", raw).strip()
        if not line:
            continue
        if GRAVE.search(line):
            options["graveyard"] = True
        if SUBSTITUTE.match(line) or re.search(
            r"this spell costs \{[\dx]+\} less to cast", line
        ):
            options["reduction"] = True
        if m := CYCLE.match(line):
            record("landcycling" if m["land"] else "cycling", payment(line[m.end() :]))
        elif m := ALT.match(line):
            cost = payment(line[m.end() :])
            if cost is not None and line.startswith("foretell "):
                cost = max(2, cost)
            record("alternate", cost)
        elif re.match(r"^(?:disguise|morph|megamorph)\s*\{", line):
            record("alternate", 3)
        elif "rather than pay this spell's mana cost" in line:
            if line.startswith("you may sacrifice "):
                record("alternate", 0)
            elif line.startswith("you may pay "):
                record("alternate", payment(line.removeprefix("you may pay ")))
        elif HAND.search(line):
            record("hand", payment(line.split("—", 1)[-1].strip()))
        elif line.startswith("reinforce "):
            record("hand", payment(line.partition("—")[2].strip()))
    options["other"] = any(options[k] for k in ("reduction", "alternate", "hand"))
    options["any"] = options["other"] or options["cycling"] or options["landcycling"]
    return options


def compare(rows, threshold=6):
    high = np.array([r["mv"] >= threshold for r in rows])
    slots = np.column_stack((~high, high)).astype(float)
    covariates = [context(r, "body", True) for r in rows]
    out = {
        "low": int((~high).sum()),
        "high": int(high.sum()),
        "sets": len({r["set"] for r in rows}),
    }
    for name in ROUTES:
        flag = np.array([r["routes"][name] for r in rows])
        contrast, _ = fit_contrasts(rows, slots, flag.astype(float), covariates)
        out[name] = {
            "low": int(flag[~high].sum()),
            "high": int(flag[high].sum()),
            **contrast(np.array([-1, 1])),
        }
    return out


def counts(rows):
    return {
        "cards": len(rows),
        **{name: sum(r["routes"][name] for r in rows) for name in ROUTES},
    }


def matched(rows):
    """One vote per design context represented on both sides of six mana."""
    groups = defaultdict(lambda: ([], []))
    for r in rows:
        key = (r["set"], r["pips"], r["rarity"], r["frame"])
        groups[key][r["mv"] >= 6].append([r["routes"][k] for k in ROUTES])
    sets, differences = [], []
    cards = 0
    for key, (low, high) in groups.items():
        if not low or not high:
            continue
        cards += len(low) + len(high)
        sets.append(key[0])
        differences.append(np.mean(high, axis=0) - np.mean(low, axis=0))
    result = {"cards": cards, "groups": len(sets), "sets": len(set(sets))}
    if differences:
        for name, delta in zip(ROUTES, np.array(differences).T, strict=True):
            result[name] = {
                "gap": float(delta.mean()),
                "range_90": paired_interval(sets, delta),
            }
    return result


def study(catalog):
    base, cards = development_sample(catalog)
    rows = []
    checks = Counter()
    for p, c in cards:
        if int(p["release"][:4]) < 2010 or not (r := example(p, c)):
            continue
        r["routes"] = classify(c["text"], r["mv"])
        rows.append(r)
        kw = set(c["kw"])
        if "Cycling" in kw:
            checks["cycling_tags"] += 1
            checks["cheaper_cycling"] += (
                r["routes"]["landcycling"] or r["routes"]["cycling"]
            )
        if "Landcycling" in kw:
            checks["landcycling_tags"] += 1
            checks["cheaper_landcycling"] += r["routes"]["landcycling"]
    recent = [r for r in rows if r["year"] >= 2020]
    main = [r for r in recent if 4 <= r["mv"] <= 7]
    by_cost = {str(m): counts([r for r in recent if r["mv"] == m]) for m in range(1, 8)}
    by_cost["8+"] = counts([r for r in recent if r["mv"] >= 8])
    comparisons = {
        "recent": compare(main),
        "2010s": compare([r for r in rows if r["year"] < 2020 and 4 <= r["mv"] <= 7]),
        "2020_23": compare([r for r in main if r["year"] < 2024]),
        "2024_25": compare([r for r in main if r["year"] >= 2024]),
        "seven_vs_six": compare([r for r in main if r["mv"] in (6, 7)], threshold=7),
        "six_vs_five": compare([r for r in main if r["mv"] in (5, 6)]),
        "no_cyclers": compare(
            [
                r
                for r in main
                if not (r["routes"]["cycling"] or r["routes"]["landcycling"])
            ]
        ),
    }
    land_sets = {r["set"] for r in main if r["routes"]["landcycling"]}
    omissions = {
        s: compare([r for r in main if r["set"] != s])
        for s in sorted({r["set"] for r in main})
    }
    return {
        "source": base["source"],
        "checks": checks,
        "by_cost": by_cost,
        "matched": matched(main),
        "no_landcycling_sets": compare([r for r in main if r["set"] not in land_sets]),
        "comparisons": comparisons,
        "leave_one_set_out": {
            k: [
                min(v[k]["estimate"] for v in omissions.values()),
                max(v[k]["estimate"] for v in omissions.values()),
            ]
            for k in ROUTES
        },
        "six_seven_by_set": {
            s: counts([r for r in main if r["set"] == s and r["mv"] >= 6])
            for s in omissions
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.write_text(
        json.dumps(study(args.catalog), indent=2, sort_keys=True, allow_nan=False)
        + "\n"
    )
