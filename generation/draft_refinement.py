"""An opt-in Limited calibration pass, before assigning archetypes and art."""

from __future__ import annotations

import json
from collections import Counter
from copy import deepcopy
from pathlib import Path

import numpy as np

from generation.set_generator import sample_set_with_stats
from models.draft_quality import clean_rules, design_features, predict
from utils.constants import VALID_RARITIES

ROOT = Path(__file__).resolve().parents[1]


def load_plan(name):
    plan = json.loads((ROOT / "design" / f"{name}.json").read_bytes())
    data = json.loads((ROOT / "data/draft_quality_v1.json").read_bytes())
    return plan, data


def color_evidence(references):
    evidence = json.loads((ROOT / "data/color_evidence_v1.json").read_bytes())
    return {k: evidence[k] for k in references}


def corrected_pool(atlas, plan, data):
    """Remove part of each replicated low-use design's count, never whole types."""
    if not plan["avoid_draft_filler"]:
        return atlas
    adjusted = deepcopy(atlas)
    for code, rarity, primary, mv, n in data["discounts"]:
        hist = adjusted[code]["types"][rarity][primary]
        if n > hist[mv]:
            raise ValueError(
                f"Draft snapshot mismatch at {code}/{rarity}/{primary}/{mv}"
            )
        hist[mv] -= plan["discount"] * n
    return adjusted


def benchmarks(atlas, plan, data):
    """Separate creative references from era and product benchmarks."""
    codes = [
        k
        for k in data["profiles"]
        if atlas[k]["family"] == plan["comparison_family"]
        and int(atlas[k]["release"][:4]) >= plan["since"]
    ]
    result = {}
    for rarity in VALID_RARITIES:
        rows = [
            data["profiles"][code][rarity]
            for code in codes
            if rarity in data["profiles"][code]
        ]
        targets = {}
        for key, axis in [
            ("p90", "comprehension"),
            ("words", "comprehension"),
            ("board", "board"),
            ("synergy", "synergy"),
            ("interaction", "power"),
            ("mv2_pt", "power"),
            ("opening_p90_pp", "bomb_dominance"),
        ]:
            vals = [r[key] for r in rows if r.get(key) is not None]
            if vals:
                targets[key] = round(
                    float(np.percentile(vals, plan["intent_100"][axis])), 4
                )
        result[rarity] = targets
    pace = [data["pace"][k] for k in codes if k in data["pace"]]
    return {
        "products": codes,
        "by_rarity": result,
        "pace_products": len(pace),
        "fast_game_share": float(np.percentile(pace, plan["intent_100"]["aggression"])),
    }


def assess(row, plan, data, targets):
    """A risk score alone cannot trigger a replacement."""
    rarity = row["rarity_name"]
    pt = row["primary_type"]
    mv = int(row["cmc"])
    tags = set(row["type_tags"])
    f = design_features(row)
    text = clean_rules(row["oracle_text"])
    active = (
        rarity in ("common", "uncommon")
        and len(row["colors"]) <= 2
        and pt in ("Creature", "Instant", "Sorcery", "Artifact", "Enchantment")
        and "Land" not in tags
    )
    risk = predict(f, data["model"]) if active else None
    words = len(text.split())
    board = bool(f["activated"] or f["repeat"])
    body = pt == "Creature"
    bounds = data["bodies"].get(f"{rarity}/{min(mv, 7)}") if body else None
    size = int(row["power"]) + int(row["toughness"]) if body else None
    flags = []
    # The stat range is a guardrail only. Small engines and defenders may be intentional.
    if bounds and size > bounds[2] and not f["defender"]:
        flags.append("large_body")
    if (
        bounds
        and size < bounds[0]
        and not (f["tokens"] or f["draw"] or f["arrival"] or f["answer"])
    ):
        flags.append("small_body")
    if words > targets[rarity]["p90"]:
        flags.append("reading_load")
    if (
        active
        and f["narrow"]
        and not (f["answer"] or f["draw"] or f["tokens"] or f["modal"])
    ):
        flags.append("narrow_answer")
    if active and not text and body and bounds and size < bounds[1]:
        flags.append("weak_vanilla")
    protected = (
        not active
        or bool(row.get("reserved", False))
        or len(row["colors"]) > 1
        or bool(tags & {"Vehicle", "Equipment", "Saga", "Aura", "Lesson"})
        or any(f[k] for k in plan["protect"])
        or f["defender"]
        or "sacrifice" in text
        or "spice" in text
        or bool(row.get("is_signpost", False))
    )
    risk_flag = active and risk >= plan["risk_threshold"]
    reason = bool(
        set(flags) & {"weak_vanilla", "large_body", "small_body", "reading_load"}
        or ("narrow_answer" in flags and risk_flag)
    )
    return {
        "flags": flags,
        "risk": risk,
        "high_risk": bool(risk_flag),
        "protected": protected,
        "retry": bool(not protected and reason),
        "words": words,
        "board": board,
        "answer": bool(f["answer"]),
        "synergy": bool(f["synergy"]),
        "size": size,
    }


def describe(rows, checks):
    result = {}
    for rarity in VALID_RARITIES:
        pairs = [
            (r, c)
            for r, c in zip(rows, checks, strict=True)
            if r["rarity_name"] == rarity
        ]
        if not pairs:
            continue
        words = [c["words"] for _, c in pairs]
        bodies = [
            c["size"] for r, c in pairs if c["size"] is not None and r["cmc"] == 2
        ]
        result[rarity] = {
            "words": float(np.mean(words)),
            "p90": float(np.percentile(words, 90)),
            "board": float(np.mean([c["board"] for _, c in pairs])),
            "synergy": float(np.mean([c["synergy"] for _, c in pairs])),
            "interaction": float(
                np.mean([c["answer"] and r["cmc"] <= 2 for r, c in pairs])
            ),
            "mv2_pt": float(np.mean(bodies)) if bodies else None,
        }
    return {
        "by_rarity": result,
        "flags": dict(Counter(flag for c in checks for flag in c["flags"])),
        "risk_flags": sum(c["high_risk"] for c in checks),
        "retry_slots": sum(c["retry"] for c in checks),
    }


def mark_redundant_spells(cards, checks):
    # A strictly cheaper copy of a single-color spell makes the costly version
    # a particularly poor pick. Keep different speeds and colored demands apart.
    def signature(r):
        pips = tuple(
            sorted(
                s
                for s in r["mana_cost"].split("}")
                if s[1:] in ("W", "U", "B", "R", "G")
            )
        )
        return r["primary_type"], pips, r["oracle_text"]

    costs = {}
    for r in cards:
        if r["primary_type"] in ("Instant", "Sorcery"):
            key = signature(r)
            costs[key] = min(costs.get(key, r["cmc"]), r["cmc"])
    for r, c in zip(cards, checks, strict=True):
        if (
            r["primary_type"] in ("Instant", "Sorcery")
            and costs[signature(r)] < r["cmc"]
        ):
            c["flags"].append("cheaper_copy")
            c["retry"] = not c["protected"]


def refine(df, plan, data, report, seed, sampling):
    """Try bounded, deterministic alternatives. Preserve each slot and the base RNG."""
    targets = report["benchmarks"]["by_rarity"]
    cards = df.to_dict("records")
    checks = [assess(r, plan, data, targets) for r in cards]
    mark_redundant_spells(cards, checks)
    report["before"] = describe(cards, checks)
    changes = []
    report["changes"] = changes
    slots = [i for i, c in enumerate(checks) if c["retry"]]
    rng = np.random.default_rng(np.random.SeedSequence(seed, spawn_key=(2,)))
    tries = plan["tries"]
    if slots and plan["avoid_draft_filler"]:
        options = sample_set_with_stats(
            **sampling, rng=rng, fixed_slots=df.iloc[np.repeat(slots, tries)]
        )
        records = options.to_dict("records")
        existing = Counter(r["oracle_text"] for r in cards if r["oracle_text"])
        for offset, i in enumerate(slots):
            old = checks[i]
            # Accept the first safe alternative. Maximizing the model would erase variety.
            alternatives = records[offset * tries : (offset + 1) * tries]
            if "narrow_answer" in old["flags"] and cards[i]["primary_type"] in (
                "Instant",
                "Sorcery",
            ):
                # Preserve access to the answer even when no valid target exists.
                alternatives = [
                    {
                        **cards[i],
                        "oracle_text": cards[i]["oracle_text"] + "\nCycling {2}",
                    }
                ]
            for option in alternatives:
                check = assess(option, plan, data, targets)
                if check["flags"] or check["risk"] > max(
                    old["risk"], plan["risk_threshold"]
                ):
                    continue
                if old["high_risk"] and check["risk"] >= old["risk"]:
                    continue
                if (
                    check["board"]
                    and not old["board"]
                    or old["answer"]
                    and not check["answer"]
                ):
                    continue
                if not option["oracle_text"] and cards[i]["oracle_text"]:
                    continue
                if option["oracle_text"] and existing[option["oracle_text"]]:
                    continue
                if (
                    old["size"] is not None
                    and "large_body" not in old["flags"]
                    and check["size"] < old["size"]
                ):
                    continue
                if "small_body" in old["flags"] and option["stats"] <= old["size"]:
                    continue
                if "large_body" in old["flags"] and option["stats"] >= old["size"]:
                    continue
                changes.append(
                    {
                        "card": cards[i]["card_name"],
                        "reason": old["flags"],
                        "before": old,
                        "after": check,
                        "original_rules": cards[i]["oracle_text"],
                        "new_rules": option["oracle_text"],
                    }
                )
                existing[cards[i]["oracle_text"]] -= 1
                existing[option["oracle_text"]] += 1
                for col in [
                    "power",
                    "toughness",
                    "stats",
                    "abilities",
                    "keywords",
                    "kit_stat_cost",
                    "oracle_text",
                    *(["_stat_trace"] if "_stat_trace" in df else []),
                ]:
                    df.at[df.index[i], col] = option[col]
                    cards[i][col] = option[col]
                checks[i] = check
                break
    update_review(df, plan, data, report)
    return df


def update_review(df, plan, data, report):
    """Recount final quality flags after any changes to the card pool."""
    cards = df.to_dict("records")
    targets = report["benchmarks"]["by_rarity"]
    checks = [assess(r, plan, data, targets) for r in cards]
    mark_redundant_spells(cards, checks)
    report["after"] = describe(cards, checks)
    report["review"] = [
        dict(card=r["card_name"], **c)
        for r, c in zip(cards, checks, strict=True)
        if c["flags"] or c["high_risk"]
    ]
