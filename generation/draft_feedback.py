"""Optional Arrakis support swaps, selected on drafts and checked on fresh pods."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from generation.archetype_planner import GUILD_PAIRS
from generation.arrakis import as_slot
from generation.arrakis_balance import LIBRARY, LIMITED, SPICE, audit, features
from generation.draft_simulation import Pool, run

EXTRA = Path(__file__).resolve().parents[1] / "design/arrakis_feedback.json"
MIN_SEATS = 100
MAX_TRIALS = 4
METRICS = (
    "seats",
    "independent_plan",
    "stranded_deck",
    "no_payoff",
    "short_pool",
    "mana_ready",
)


def _draft(rows, signs, pods, seed):
    cards = []
    for row in rows:
        name = row["card_name"]
        card = dict(
            row, name=name, rarity=row["rarity_name"], is_signpost=name in signs
        )
        for key in ("power", "toughness"):
            if pd.isna(card[key]):
                card[key] = None
        cards.append(card)
    result = run(Pool(cards), pods, seed)
    summary = {
        group: {k: result["summary"][group][k] for k in METRICS}
        for group in (*GUILD_PAIRS, "all")
    }
    usage = {c["name"]: c["played"] / max(1, c["picked"]) for c in result["cards"]}
    return summary, usage


def _below(summary, target):
    return sorted(
        (p for p in GUILD_PAIRS if summary[p]["independent_plan"] < target),
        key=lambda p: summary[p]["independent_plan"],
    )


def _loss(summary, target):
    return sum(
        max(0, target - summary[p]["independent_plan"]) ** 2 for p in GUILD_PAIRS
    )


def _sparse(summary):
    return any(summary[p]["seats"] < MIN_SEATS for p in GUILD_PAIRS)


def _reject(base, after, pairs, target):
    """Compare cumulative changes with the untouched pool, including on holdout."""
    if _sparse(base) or _sparse(after):
        return "insufficient_seats"
    for p in GUILD_PAIRS:
        if after[p]["seats"] < 0.85 * base[p]["seats"]:
            return f"{p}_seat_loss"
        gain = after[p]["independent_plan"] - base[p]["independent_plan"]
        if p in pairs and gain < 0.01:
            return f"{p}_insufficient_gain"
        if gain < -0.04:
            return f"{p}_regression"
    for key, direction in (
        ("independent_plan", 1),
        ("mana_ready", 1),
        ("stranded_deck", -1),
        ("short_pool", -1),
    ):
        if direction * (after["all"][key] - base["all"][key]) < -0.005:
            return f"overall_{key}"
    if _loss(after, target) >= _loss(base, target):
        return "no_reduction_in_shortfall"
    return None


def _proposals(rows, library, signs, usage, pair, metrics):
    """Find one replaceable slot per design. Preserve every existing role."""
    available = []
    names = {r["card_name"] for r in rows}
    for i, row in enumerate(rows):
        if (
            row["rarity_name"] in LIMITED
            and not row["reserved"]
            and row["card_name"] not in signs
            and "Legendary" not in row["type_line"]
            and row["primary_type"] != "Land"
        ):
            available.append((i, row, features(row, signs)))
    preferred = (
        "enabler" if metrics["stranded_deck"] > metrics["no_payoff"] else "payoff"
    )
    options = []
    for design in library:
        rarity = design["rarity"]
        if (
            rarity not in LIMITED
            or design["name"] in names
            or pair not in design["pairs"]
        ):
            continue
        slot = dict(as_slot(design), rarity_name=rarity)
        new = features(slot, signs)
        matches = []
        for i, row, old in available:
            if any(row[k] != slot[k] for k in ("rarity_name", "color", "primary_type")):
                continue
            gap = abs(slot["cmc"] - row["cmc"])
            if (
                gap > 1
                or not old <= new
                or any((rarity, k) in new - old for k in SPICE)
            ):
                continue
            gains = {
                role
                for group, role in new - old
                if group == pair and role in ("enabler", "payoff")
            }
            if gains:
                rank = (
                    preferred not in gains,
                    rarity != "common",
                    gap,
                    usage[row["card_name"]],
                    i,
                )
                matches.append((rank, i, sorted(gains)))
        if matches:
            rank, i, roles = min(matches)
            options.append((rank, i, design, slot, roles))
    return sorted(options, key=lambda o: o[0])[:MAX_TRIALS]


def balance(df, plan, profile, seed, *, pods=1024, rounds=5, target=0.70):
    """Commit the entire proposed pool only after one independent validation."""
    if pods < 1 or rounds < 1 or not 0 < target <= 1:
        raise ValueError("Choose positive pods and rounds and a target in (0, 1]")
    config = json.loads(LIBRARY.read_bytes())
    library = config["cards"] + json.loads(EXTRA.read_bytes())
    signs = {r["signpost"] for r in profile["pairs"].values()}
    search, check = map(
        int,
        np.random.SeedSequence(seed, spawn_key=(8,)).generate_state(2, dtype=np.uint64),
    )
    original = df.to_dict("records")
    rows = original.copy()
    base, usage = _draft(rows, signs, pods, search)
    current = base
    report = profile["feedback"] = {
        "target": target,
        "max_rounds": rounds,
        "pods": pods,
        "seed": search,
        "before": base,
        "rounds": [],
        "changes": [],
        "accepted": False,
    }
    if _sparse(base):
        report["stop"] = "insufficient_seats"
        return df
    selected = []
    targeted = set()
    for _ in range(rounds):
        weak = _below(current, target)
        if not weak:
            report["stop"] = "target_met"
            break
        trials = []
        winner = None
        for pair in weak:
            for _, i, design, slot, roles in _proposals(
                rows, library, signs, usage, pair, current[pair]
            ):
                candidate = rows.copy()
                candidate[i] = slot
                summary, played = _draft(candidate, signs, pods, search)
                reason = _reject(base, summary, targeted | {pair}, target)
                if not reason:
                    reason = _reject(current, summary, {pair}, target)
                change = {
                    "pair": pair,
                    "roles": roles,
                    "removed": rows[i]["card_name"],
                    "added": design["name"],
                    "rarity": design["rarity"],
                }
                trials.append(
                    {
                        **change,
                        "rate": summary[pair]["independent_plan"],
                        "rejected": reason,
                    }
                )
                if not reason and (
                    winner is None or _loss(summary, target) < _loss(winner[0], target)
                ):
                    winner = summary, played, i, design, slot, change
            if winner:
                break
        step = {"trials": trials}
        report["rounds"].append(step)
        if not winner:
            report["stop"] = "no_safe_improvement"
            break
        current, usage, i, design, slot, change = winner
        rows[i] = slot
        selected.append((i, design, slot))
        targeted.add(change["pair"])
        step.update(proposed=change, after=current)
    else:
        report["stop"] = "round_limit" if _loss(current, target) else "target_met"

    if not selected:
        return df
    before, _ = _draft(original, signs, pods * 4, check)
    after, _ = _draft(rows, signs, pods * 4, check)
    reason = _reject(before, after, targeted, target)
    report["validation"] = {
        "seed": check,
        "pods": pods * 4,
        "before": before,
        "proposed": after,
        "rejected": reason,
    }
    final = before if reason else after
    report["validation"]["final_below_target"] = (
        None if _sparse(final) else _below(final, target)
    )
    if reason:
        return df
    result = df.copy()
    for i, design, slot in selected:
        for col, val in slot.items():
            result.at[result.index[i], col] = val
    profile["balance"]["after"] = audit(result.to_dict("records"), signs, config)
    plan["support"].extend(design for _, design, _ in selected)
    report["changes"] = [
        step["proposed"] for step in report["rounds"] if "proposed" in step
    ]
    report["accepted"] = True
    return result
