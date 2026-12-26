"""Choose support cards for an Arrakis draft, then audit the final printed rules."""

from __future__ import annotations

import json
import math
import re
from collections import Counter
from pathlib import Path

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import csr_matrix, eye, hstack

from generation.archetype_planner import GUILD_PAIRS
from generation.arrakis import as_slot

LIBRARY = Path(__file__).resolve().parents[1] / "design/arrakis_balance.json"
LIMITED = ("common", "uncommon")
PACK = {"common": 10, "uncommon": 4, "rare": 21 / 24, "mythic": 3 / 24}
SPICE = ("source", "use", "both")
ANSWER = re.compile(
    r"(?:destroy|exile|return) target (?:nonland |tapped |attacking |blocking )?(?:creature|permanent)\b(?! you control| card)"
    r"|damage to (?:any target|target creature)|target creature gets -\d+/-\d+"
    r"|fights? (?:up to one )?target creature|can.t attack or block"
    r"|tap (?:up to two )?target (?:creature|permanent)s?\b(?! you control)|counter target (?:creature )?spell"
)


def traits(r):
    """Evaluate only observable text and stats. An artifact spending itself isn't an outlet."""
    t = r["oracle_text"].lower()
    source = "create a spice token" in t
    reserve = "control a permanent named spice" in t
    spend = bool(re.search(r"sacrifice (?:an|another) artifact", t))
    use = reserve or spend
    creature = "Creature" in r["type_line"].split(" — ")[0].split()
    token = bool(re.search(r"create [^.\n]*creature tokens?", t))
    early = creature and r["cmc"] <= 2 and "defender" not in t
    large = creature and int(r["power"]) >= 4
    answer = bool(ANSWER.search(t))
    extra_land = "land card" in t and "onto the battlefield" in t
    death = bool(
        re.search(r"(?:another|a|one or more) creatures? you control dies?", t)
    )
    swarm = bool(
        re.search(
            r"attack with (?:two|three)|whenever (?:one or more )?creatures? you control attacks?",
            t,
        )
    )
    setup = bool(
        re.search(r"\bmill (?:one|two|three|\d)|\bsurveil \d|discard a card", t)
    )
    return {
        "source": source,
        "use": use,
        "both": source and use,
        "early_creature": early,
        "interaction": answer,
        "cheap_interaction": answer and r["cmc"] <= 3,
        "enabler": {
            "WU": source or bool(re.search(r"\bscry \d", t)),
            "UB": source,
            "BR": source or "sacrifice this artifact" in t,
            "RG": large,
            "GW": early or token,
            "WB": token or (early and ("dies" in t or "enters" in t)),
            "UR": r["primary_type"] != "Land" and 0 < r["cmc"] <= 2,
            "BG": setup,
            "RW": token or early,
            "GU": extra_land,
        },
        "payoff": {
            "WU": "whenever you scry" in t,
            "UB": reserve,
            "BR": spend,
            "RG": "power 4 or greater" in t,
            "GW": "whenever another creature" in t and "enters" in t,
            "WB": death,
            "UR": "second spell" in t,
            "BG": bool(
                re.search(
                    r"(?:card|permanent|creature) (?:with [^.]* )?from your graveyard",
                    t,
                )
            ),
            "RW": swarm,
            "GU": (
                "land you control enters" in t or "land enters under your control" in t
            ),
        },
    }


def features(r, signposts):
    """One column of the coverage matrix, shared by planning and independent recount."""
    f = traits(r)
    rarity = r["rarity_name"]
    flags = {(rarity, k) for k in SPICE if f[k]}
    if (
        rarity not in LIMITED
        or "Legendary" in r["type_line"]
        or r["card_name"] in signposts
    ):
        return flags
    colors = set(r["colors"])
    if len(colors) == 1:
        flags.add((rarity, r["color"]))
    for pair in GUILD_PAIRS:
        if r["primary_type"] == "Land":
            mana = re.findall(
                r"add \{([wubrg])\} or \{([wubrg])\}", r["oracle_text"].lower()
            )
            if any(set((x + y).upper()) == set(pair) for x, y in mana):
                flags.add((pair, "fixing"))
            continue
        if not colors <= set(pair):
            continue
        for role in ("source", "early_creature", "interaction", "cheap_interaction"):
            if f[role]:
                flags.add((pair, role))
        for role in ("enabler", "payoff"):
            if f[role][pair]:
                flags.add((pair, role))
                if rarity == "common":
                    flags.add((pair, "common_" + role))
        if len(colors) == 1 and f["payoff"][pair]:
            flags.add((pair, "payoff_" + r["color"]))
    return flags


def goals(config):
    exact = {
        (rarity, k): n
        for rarity, row in config["spice"].items()
        for k, n in row.items()
    }
    floors = {
        (pair, k): n for pair in GUILD_PAIRS for k, n in config["minimum"].items()
    }
    for pair in GUILD_PAIRS:
        for color in pair:
            floors[pair, "payoff_" + color] = config["minimum_payoffs_per_color"]
    return exact, floors


def audit(rows, signposts, config):
    flags = [features(r, signposts) for r in rows]
    sizes = Counter(r["rarity_name"] for r in rows)
    exact, floors = goals(config)
    counts = Counter(k for col in flags for k in col)
    mismatches = {
        f"{g}/{role}": counts[g, role] - n
        for (g, role), n in exact.items()
        if counts[g, role] != n
    }
    shortages = {
        f"{g}/{role}": n - counts[g, role]
        for (g, role), n in floors.items()
        if counts[g, role] < n
    }
    pairs = {}
    for pair in GUILD_PAIRS:
        pairs[pair] = {}
        for role in (*config["minimum"], *("payoff_" + c for c in pair)):
            cards = [
                r for r, col in zip(rows, flags, strict=True) if (pair, role) in col
            ]
            n = Counter(r["rarity_name"] for r in cards)
            expected = sum(PACK[k] * n[k] / sizes[k] for k in n)
            # Zero hits in one pack, sampling designs without replacement per rarity.
            miss = 1.0
            for k in LIMITED:
                draw = min(PACK[k], sizes[k])
                miss *= math.comb(sizes[k] - n[k], draw) / math.comb(sizes[k], draw)
            pairs[pair][role] = {
                "count": len(cards),
                "common": n["common"],
                "expected_per_pod": round(24 * expected, 2),
                "absent_from_pod": round(miss**24, 6),
                "cards": sorted(r["card_name"] for r in cards),
            }
    return {
        "by_rarity": {k: {role: counts[k, role] for role in SPICE} for k in PACK},
        "per_pack": {
            role: round(
                sum(PACK[k] * counts[k, role] / sizes[k] for k in PACK if sizes[k]), 4
            )
            for role in SPICE
        },
        "spice_deviation": mismatches,
        "shortages": shortages,
        "pairs": pairs,
    }


def choose(rows, options, signposts, config, seed, review):
    """Minimize swaps subject to rarity totals, fixed cards, role targets and support."""
    all_rows = rows + options
    flags = [features(r, signposts) for r in all_rows]
    size = len(all_rows)
    rng = np.random.default_rng(np.random.SeedSequence(seed, spawn_key=(7,)))
    # A small independent random cost lets comparable designs rotate across seeds.
    cost = rng.uniform(0, 0.08, size)
    cost[len(rows) :] += 1
    # Prefer retiring flagged designs and redundant effects before unique ones.
    assessed = {r["card"] for r in review if r["retry"] or r["high_risk"]}
    printed = Counter((r["primary_type"], r["oracle_text"]) for r in rows)
    for i, r in enumerate(rows):
        if r["card_name"] in assessed:
            cost[i] += 0.20
        if printed[r["primary_type"], r["oracle_text"]] > 1:
            cost[i] += 0.08
    exact, floors = goals(config)
    sizes = Counter(r["rarity_name"] for r in rows)
    # Slack makes smaller custom sets usable. Report any misses in the final audit.
    matrix = []
    lower = []
    upper = []
    weights = []
    for (group, role), n in (exact | floors).items():
        matrix.append([(group, role) in col for col in flags])
        lower.append(n)
        upper.append(n if (group, role) in exact else np.inf)
        weights.append(1000 if (group, role) in exact else 100)
    # Limit color drift in the common and uncommon pools without locking distribution.
    for k in sorted(LIMITED):
        for color in "WUBRG":
            matrix.append([(k, color) in col for col in flags])
            target = config["mono_targets"][k] * sizes[k] / config["rarities"][k]
            lower.append(max(0, round(target) - 2))
            upper.append(round(target) + 2)
            weights.append(0.25)
    slack = eye(len(matrix))
    soft = LinearConstraint(
        hstack([csr_matrix(matrix, dtype=float), slack, -slack]), lower, upper
    )
    hard = np.zeros((len(PACK), size + 2 * len(matrix)))
    for i, k in enumerate(PACK):
        hard[i, :size] = [r["rarity_name"] == k for r in all_rows]
    totals = [sizes[k] for k in PACK]
    locked = [int(r["reserved"]) for r in rows] + [0] * (
        size - len(rows) + 2 * len(matrix)
    )
    result = milp(
        np.r_[cost, weights, weights],
        integrality=np.r_[np.ones(size), np.zeros(2 * len(matrix))],
        bounds=Bounds(locked, np.r_[np.ones(size), np.full(2 * len(matrix), np.inf)]),
        constraints=[LinearConstraint(hard, totals, totals), soft],
    )
    if not result.success:
        raise ValueError(f"Arrakis balance optimization failed: {result.message}")
    return result.x[:size] > 0.5


def balance(df, plan, profile, seed, review):
    config = json.loads(LIBRARY.read_bytes())
    signs = {r["signpost"] for r in profile["pairs"].values()}
    rows = df.to_dict("records")
    names = {r["card_name"] for r in rows}
    library = [c for c in config["cards"] if c["name"] not in names]
    options = [dict(as_slot(c), rarity_name=c["rarity"]) for c in library]
    keep = choose(rows, options, signs, config, seed, review)
    changes = []
    support = []
    for k in PACK:
        remove = [
            i for i, r in enumerate(rows) if not keep[i] and r["rarity_name"] == k
        ]
        add = [
            i
            for i, r in enumerate(options)
            if keep[len(rows) + i] and r["rarity_name"] == k
        ]
        for i, j in zip(remove, add, strict=True):
            for col, val in options[j].items():
                df.at[df.index[i], col] = val
            support.append(library[j])
            changes.append(
                {
                    "removed": rows[i]["card_name"],
                    "added": options[j]["card_name"],
                    "rarity": k,
                }
            )
    plan["support"] = support
    profile["balance"] = {
        "targets": config["spice"],
        "minimum": config["minimum"],
        "minimum_payoffs_per_color": config["minimum_payoffs_per_color"],
        "changes": changes,
        "before": audit(rows, signs, config),
        "after": audit(df.to_dict("records"), signs, config),
    }
    return df
