"""Opt-in pilot. Choose a creature's body and ability together from one P+T budget.

Fix the vanilla reference and a price for every ability before choosing anything.
Independent draws ignore that budget. Joint selection draws from the same
proposals and keeps the first combination the budget can pay for.
"""

from collections import Counter, defaultdict
from dataclasses import asdict
from math import floor, isclose, isfinite
from random import Random

from models.budget_curve import forecast as budget_forecast
from models.budget_curve import vanillas
from models.temporal_prices import Evidence, lookup, pick, quantile
from models.vanilla_budget import KEYWORDS, mana
from utils.constants import (
    COLOR_PIE_ABILITIES,
    COLOR_PIE_KEYWORDS,
    COMBAT_KEYWORDS_REQUIRE_POWER,
    INCOMPATIBLE_KEYWORD_PAIRS,
)

MODEL = "joint-affordability-v1"
FEATURES = (*KEYWORDS, "draw")
DRAWBACKS = frozenset({"defender"})
REASONS = ("overspend", "underspend", "invalid_body", "unpriced", "unsupported")


def parts(feature):
    """Split "flying+vigilance" into its abilities."""
    return tuple(feature.split("+"))


def compatible(feature):
    names = [p.capitalize() for p in parts(feature)]
    return len(set(names)) == len(names) and not any(
        pair <= set(names) for pair in INCOMPATIBLE_KEYWORD_PAIRS
    )


def allowed(feature, pips):
    """Entry draw needs both an entry trigger and card draw in a card's colours."""
    if len(parts(feature)) > 1:
        return compatible(feature) and all(allowed(p, pips) for p in parts(feature))
    for colour in set(pips) or {"C"}:
        if feature == "draw":
            if {"self_etb", "draw"} <= COLOR_PIE_ABILITIES[colour]:
                return True
        elif feature.capitalize() in COLOR_PIE_KEYWORDS[colour]:
            return True
    return False


def invalid_body(feature, body):
    power, toughness = body
    return (
        power < 0
        or toughness < 1
        or (
            power == 0
            and any(
                p.capitalize() in COMBAT_KEYWORDS_REQUIRE_POWER for p in parts(feature)
            )
        )
    )


def settle(allowance, feature, price, body, *, bonus=0, draw=0, text=0):
    """Post each item once. Only a declared drawback can raise the budget."""
    raw = allowance + bonus
    whole = floor(raw + draw)
    drawback = next((p for p in parts(feature) if p in DRAWBACKS), None)
    credit = max(0, -price) if drawback else 0
    charge = max(0, price)
    costs = (
        {} if feature == "vanilla" or (drawback and not charge) else {feature: charge}
    )
    if text:
        costs["rules_text"] = text
    return {
        "starting_allowance": allowance,
        "designer_bonus": bonus,
        "drawback_credits": {drawback: credit} if credit else {},
        "power": body[0],
        "toughness": body[1],
        "ability_costs": costs,
        "rounding": raw - whole,
        "remainder": whole + credit - sum(body) - charge - text,
        "uncredited": {feature: -price} if price < 0 and not drawback else {},
    }


def reconcile(ledger):
    if not set(ledger["drawback_credits"]) <= DRAWBACKS:
        raise ValueError("Only a declared drawback can fund the budget")
    available = (
        ledger["starting_allowance"]
        + ledger["designer_bonus"]
        + sum(ledger["drawback_credits"].values())
    )
    used = (
        ledger["power"]
        + ledger["toughness"]
        + sum(ledger["ability_costs"].values())
        + ledger["rounding"]
        + ledger["remainder"]
    )
    if not isclose(available, used, abs_tol=1e-9):
        raise ValueError(f"Ledger does not reconcile: {available} != {used}")


def prepare(
    prices,
    designs,
    *,
    cost,
    rarity,
    family,
    year,
    frame="Creature",
    premium=None,
    budget=None,
):
    """Gather dated evidence for one slot. A premium replaces the slot's own rarity.

    By default one sampled vanilla sets the budget. Pass budget curve settings to
    draw it from a pooled distribution instead.
    """
    if year < prices["test_start"]:
        raise ValueError("Forecast year predates model selection")
    if premium is not None and not (isfinite(premium) and premium >= 0):
        raise ValueError("Use a finite, nonnegative P+T premium")
    if prices["source"] != designs["source"]:
        raise ValueError("Prices and designs come from different catalogues")
    price = mana(cost)
    if not price or not price[0]:
        raise ValueError("Expected a positive fixed mana cost")
    mv, pips = price
    evidence_rarity = rarity if premium is None else "common"

    pools = defaultdict(list)
    for r in prices["evidence"]:
        if (r["family"], r["rarity"], r["frame"]) == (family, evidence_rarity, frame):
            pools[r["axis"], r["feature"]].append(Evidence(**r))

    def find(axis, feature, cost=None):
        return lookup(
            pools[axis, feature],
            axis=axis,
            feature=feature,
            family=family,
            rarity=evidence_rarity,
            frame=frame,
            cost=cost,
            year=year,
            half_life=prices["fitted"][axis]["half_life"],
        )

    peers = {
        key: c
        for key, c in sorted(designs["cards"].items())
        if c["pt"]
        and c["year"] < year
        and (c["family"], c["rarity"], c["frame"]) == (family, evidence_rarity, frame)
    }
    seen = Counter(c["kind"] for c in peers.values() if set(c["pips"]) == set(pips))
    off_colour = sum(
        n for k, n in seen.items() if k in FEATURES and not allowed(k, pips)
    )
    # One extra count lets a colour-legal ability without a precedent be proposed.
    counts = {f: seen[f] + 1 for f in FEATURES if allowed(f, pips)}
    counts |= {k: n for k, n in sorted(seen.items()) if k not in FEATURES}
    total = sum(counts.values())
    curve = budget and budget_forecast(
        vanillas(designs),
        {
            "mv": mv,
            "pips": pips,
            "rarity": evidence_rarity,
            "family": family,
            "frame": frame,
        },
        year,
        budget,
    )
    return {
        "inputs": {
            "model": MODEL,
            "source": prices["source"],
            "price_version": prices["version"],
            "design_version": designs["version"],
            "cost": cost,
            "mana_value": mv,
            "pips": pips,
            "rarity": rarity,
            "evidence_rarity": evidence_rarity,
            "family": family,
            "frame": frame,
            "year": year,
            "premium": premium,
            "budget": budget,
        },
        "budget": curve,
        "body": None if budget else find("body", "vanilla", cost),
        "stats": {f: find("stats", f) for f in counts if f in FEATURES},
        "mana": {f: find("mana", f) for f in counts if f in FEATURES},
        "features": {k: n / total for k, n in counts.items()},
        "off_colour": off_colour,
        "bodies": [
            {"source": key, "pt": c["pt"], "feature": c["kind"]}
            for key, c in peers.items()
            if (c["mv"], c["pips"]) == price
        ],
    }


def allowance(context, seed):
    if context["budget"]:
        odds = context["budget"]["probabilities"]
        return Random(seed).choices(list(odds), weights=odds.values())[0]
    return sum(pick(context["body"], seed).body)


def _reference(context, seed):
    if context["budget"]:
        return {**context["budget"], "seed": seed, "draw": allowance(context, seed)}
    return quoted(context["body"], seed)


def _top(context, ceiling):
    """The largest budget inside the chosen range, before any designer bonus."""
    if ceiling is None:
        return None
    if not context["inputs"]["budget"] or not 0 < ceiling < 1:
        raise ValueError("A ceiling between 0 and 1 needs a budget distribution")
    return context["budget"] and quantile(context["budget"]["probabilities"], ceiling)


def _fix(context, seed):
    """Set the budget and every price before looking at any combination."""
    return (
        allowance(context, seed),
        Random(f"{seed}:rounding").random(),
        {
            f: pick(found, f"{seed}:{f}").value if found else None
            for f, found in context["stats"].items()
        },
    )


def _judge(context, fixed, feature, body, max_remainder, top=None):
    allowance, draw, prices = fixed
    if feature != "vanilla" and feature not in FEATURES:
        return "unsupported", None
    price = 0 if feature == "vanilla" else prices[feature]
    if price is None:
        return "unpriced", None
    ledger = settle(
        allowance,
        feature,
        price,
        body,
        bonus=context["inputs"]["premium"] or 0,
        draw=draw,
    )
    if invalid_body(feature, body):
        return "invalid_body", ledger
    if ledger["remainder"] + (0 if top is None else top - allowance) < 0:
        return "overspend", ledger
    if max_remainder is not None and ledger["remainder"] > max_remainder:
        return "underspend", ledger
    return None, ledger


def _grid(context, fixed, max_remainder, top=None):
    """Every combination for one card with its probability under independent draws."""
    bodies = Counter(tuple(b["pt"]) for b in context["bodies"])
    for feature, p in context["features"].items():
        for body, n in bodies.items():
            reason, ledger = _judge(context, fixed, feature, body, max_remainder, top)
            yield feature, body, p * n / bodies.total(), reason, ledger


def quoted(found, seed):
    if found is None:
        return None
    return {**found[0], "seed": seed, "draw": asdict(pick(found, seed))}


def design(context, seed, *, max_remainder=None, ceiling=None):
    """Return both methods for one card, including every failed joint attempt.

    A ceiling such as 0.9 compares spending with that quantile of the budget
    distribution. The ledger still shows the sampled budget.
    """
    top = _top(context, ceiling)
    supported = bool(context["budget"] or context["body"])
    record = {
        "inputs": {
            **context["inputs"],
            "seed": seed,
            "max_remainder": max_remainder,
            "ceiling": ceiling,
        },
        "status": "no_reference",
        "reference": _reference(context, seed) if supported else None,
        "quotes": {f: quoted(q, f"{seed}:{f}") for f, q in context["stats"].items()},
        "attempts": [],
        "independent": None,
        "joint": None,
        "extra_mana_comparison": None,
    }
    if not supported:
        return record
    if not context["bodies"]:
        record["status"] = "no_body"
        return record
    fixed = _fix(context, seed)
    rng = Random(f"{seed}:proposals")

    def propose():
        feature = rng.choices(
            list(context["features"]), weights=context["features"].values()
        )[0]
        body = rng.choice(context["bodies"])
        reason, ledger = _judge(
            context, fixed, feature, tuple(body["pt"]), max_remainder, top
        )
        return {
            "feature": feature,
            "body": body["pt"],
            "body_source": body["source"],
            "reason": reason,
            "ledger": ledger,
        }

    attempts = record["attempts"]
    attempts.append(propose())
    record["independent"] = attempts[0]
    if all(reason for *_, reason, _ in _grid(context, fixed, max_remainder, top)):
        record["status"] = "nothing_affordable"
        return record
    while attempts[-1]["reason"]:
        attempts.append(propose())
    record["status"] = "selected"
    record["joint"] = attempts[-1]
    feature = attempts[-1]["feature"]
    if feature != "vanilla":
        record["extra_mana_comparison"] = quoted(
            context["mana"][feature], f"{seed}:{feature}"
        )
    return record


def judge(context, seed, feature, body, *, ceiling=None):
    """Give the reason one named design fails, or None if it fits."""
    top = _top(context, ceiling)
    return _judge(context, _fix(context, seed), feature, tuple(body), None, top)[0]


def outlook(context, seeds, *, max_remainder=None, ceiling=None):
    """Average exact choice probabilities over many seeded budgets and price lists."""
    top = _top(context, ceiling)
    names = ("features", "stats", "remainder")
    joint = {name: Counter() for name in names}
    outcomes, paid, quoted = Counter(), Counter(), Counter()
    printed = Counter()
    originals = Counter((b["feature"], tuple(b["pt"])) for b in context["bodies"])
    cards = blocked = 0
    for seed in seeds:
        cards += 1
        fixed = _fix(context, seed)
        quoted.update({f: max(0, v) for f, v in fixed[2].items() if v is not None})
        for (feature, body), n in originals.items():
            reason, _ = _judge(context, fixed, feature, body, max_remainder, top)
            printed[reason or "accepted"] += n
        accepted = []
        for feature, body, p, reason, ledger in _grid(
            context, fixed, max_remainder, top
        ):
            outcomes[reason or "accepted"] += p
            if reason is None:
                accepted.append((feature, body, p, ledger))
        total = sum(p for _, _, p, _ in accepted)
        if not total:
            blocked += 1
            continue
        for feature, body, p, ledger in accepted:
            share = p / total
            joint["features"][feature] += share
            joint["stats"][sum(body)] += share
            joint["remainder"][ledger["remainder"]] += share
            paid[feature] += share * sum(ledger["ability_costs"].values())
    chosen = cards - blocked
    bodies = Counter(sum(b["pt"]) for b in context["bodies"])
    return {
        "cards": cards,
        "nothing_affordable": blocked,
        "outcomes": {k: v / cards for k, v in sorted(outcomes.items())},
        # The same cards supplied the prices, so this check favours the budget rule.
        "printed": {
            "cards": originals.total(),
            "outcomes": {
                k: n / cards / originals.total() for k, n in sorted(printed.items())
            },
        },
        "independent": {
            "features": context["features"],
            "stats": {k: n / bodies.total() for k, n in sorted(bodies.items())},
        },
        "joint": {
            name: {k: v / chosen for k, v in sorted(mass.items())}
            for name, mass in joint.items()
        },
        "mean_charge": {
            f: {
                "quoted": quoted[f] / cards,
                "selected": paid[f] / joint["features"][f]
                if joint["features"][f]
                else None,
            }
            for f, found in context["stats"].items()
            if found
        },
    }
