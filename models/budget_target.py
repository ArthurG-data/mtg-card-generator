"""Opt-in pilot. Choose an ability, then buy the body with what the budget leaves.

The sampled budget is a target. A card spends all of it, so nothing is rejected
for overspending and the designer's ability mix survives.
"""

from collections import Counter
from math import exp, floor, isfinite
from random import Random

from models.budget_curve import RARITIES, vanillas
from models.creature_size import ABILITIES, forecast, quote
from models.joint_affordability import (
    DRAWBACKS,
    FEATURES,
    allowance,
    allowed,
    compatible,
    invalid_body,
    parts,
    prepare,
    quoted,
    settle,
)

MODEL = "budget-target-v1"
BUDGET = {"shape": "t5", "spread": 0.25, "matches": 2}
SHAPE = {"matches": 1, "colour": 3, "size": 1}
STATUSES = ("built", "cannot_pay", "unpriced", "unsupported")


def canonical(feature):
    """Name a pair the same way whichever ability comes first."""
    return "+".join(sorted(parts(feature)))


def _check_mix(mix, pips, known=FEATURES, most=1):
    if not mix or not all(isfinite(w) and w >= 0 for w in mix.values()):
        raise ValueError("Use nonnegative weights for at least one ability")
    if not sum(mix.values()):
        raise ValueError("Use weights with a positive total")
    for feature in mix:
        if feature != "vanilla" and not set(parts(feature)) <= set(known):
            raise ValueError(f"Unknown ability: {feature}")
        if len(parts(feature)) > most:
            raise ValueError(f"Too many abilities for this model: {feature}")
        if feature != "vanilla" and not compatible(feature):
            raise ValueError(f"These abilities do not work together: {feature}")
        if feature != "vanilla" and not allowed(feature, pips):
            raise ValueError(f"{feature} is outside this card's colours")


def shapes(designs, year):
    return [
        {**c, "source": key}
        for key, c in sorted(designs["cards"].items())
        if c["pt"]
        and c["year"] < year
        and c["rarity"] in RARITIES
        and c["kind"] in (*FEATURES, "vanilla")
    ]


def simple_creatures(sizes, year):
    """Printed cards with at most two abilities and no other rules text."""
    return [
        {
            "source": f"{r['set']} {r['name']}",
            "kind": "+".join(r["abilities"]) or "vanilla",
            "pips": r["pips"],
            "rarity": "uncommon" if r["uncommon"] else "common",
            "pt": [r["power"], r["pt"] - r["power"]],
        }
        for r in sizes.creatures
        if r["year"] < year and not r["words"] and len(r["abilities"]) <= 2
    ]


def _printed_mix(cards, slot):
    """Abilities and pairs seen in these colours. Every legal single stays possible."""
    seen = Counter(
        c["kind"]
        for c in cards
        if c["rarity"] == slot["rarity"] and set(c["pips"]) == set(slot["pips"])
    )
    counts = {f: 1 for f in FEATURES if allowed(f, slot["pips"])}
    for kind, n in sorted(seen.items()):
        if kind == "vanilla" or allowed(kind, slot["pips"]):
            counts[kind] = counts.get(kind, 0) + n
    total = sum(counts.values())
    return {f: n / total for f, n in counts.items()}


def plan(
    prices,
    designs,
    *,
    cost,
    rarity,
    family,
    year,
    frame="Creature",
    premium=None,
    mix=None,
    budget=None,
    shape=None,
    sizes=None,
):
    """Gather evidence for one slot. Without a mix, use abilities seen in its colours.

    Pass `sizes` to take the budget and every price from the year-aware model. It
    also prices pairs such as "flying+vigilance".
    """
    if sizes and budget:
        raise ValueError("Choose a budget curve or the year-aware model, not both")
    context = prepare(
        prices,
        designs,
        cost=cost,
        rarity=rarity,
        family=family,
        year=year,
        frame=frame,
        premium=premium,
        budget=budget or BUDGET,
    )
    if sizes:
        slot = {
            "mv": context["inputs"]["mana_value"],
            "pips": context["inputs"]["pips"],
            "rarity": context["inputs"]["evidence_rarity"],
            "family": family,
            "frame": frame,
        }
        context["budget"] = forecast(
            sizes, vanillas(designs), slot, year, sizes.setting
        )
        context["inputs"] |= {"budget": sizes.setting, "prices": "yearly"}
        printed = simple_creatures(sizes, year)
        context["features"] = _printed_mix(printed, slot)
    if mix is not None:
        merged = Counter()
        for feature, weight in mix.items():
            merged[canonical(feature)] += weight
        known, most = (ABILITIES, 2) if sizes else (FEATURES, 1)
        _check_mix(merged, context["inputs"]["pips"], known, most)
        total = sum(merged.values())
        context["features"] = {f: w / total for f, w in merged.items() if w}
    if sizes:
        context["stats"] = {
            f: context["budget"] and quote(sizes, slot, year, f, sizes.setting)
            for f in context["features"]
            if f != "vanilla"
        }
    context["inputs"] |= {
        "model": MODEL,
        "mix": "designer" if mix else "historical",
        "shape": shape or SHAPE,
    }
    context["shapes"] = printed if sizes else shapes(designs, year)
    return context


def share_power(pt, total):
    """Resize a printed body, keeping its balance and at least one toughness."""
    size = sum(pt)
    power = min(total - 1, (2 * pt[0] * total + size) // (2 * size))
    return power, total - power


def likeness(kind, feature):
    """Share of abilities in common: 1 for the same card text, 0 for none."""
    ours, theirs = set(parts(feature)), set(parts(kind))
    # A creature that cannot attack should not copy an attacker's body.
    if not ours & DRAWBACKS <= theirs:
        return 0
    return len(ours & theirs) / len(ours | theirs)


def shape_weights(cards, feature, pips, total, setting):
    """Prefer nearby sizes and the same colours. Trust the same ability as it recurs."""

    def near(c):
        colour = setting["colour"] * (set(c["pips"]) == set(pips))
        gap = abs(sum(c["pt"]) - total) / setting["size"]
        return (1 + colour) / (1 + setting["colour"]) * exp(-gap)

    close = [near(c) for c in cards]
    same = [likeness(c["kind"], feature) for c in cards]
    matching = sum(w * s for w, s in zip(close, same, strict=True) if s)
    others = sum(close) - matching if min(same) < 1 else 0
    only_same = not others or DRAWBACKS & set(parts(feature))
    share = 1 if only_same else matching / (matching + setting["matches"])
    if not matching:
        share = 0
    return [
        (share * w * s / matching if s else 0)
        + ((1 - share) * w * (1 - s) / others if s < 1 else 0)
        for w, s in zip(close, same, strict=True)
    ]


def bodies(cards, feature, pips, total, setting=SHAPE, min_power=0):
    """Legal bodies worth exactly this total, with the printed card behind each."""
    if total < 1:
        return []
    weights = shape_weights(cards, feature, pips, total, setting)
    return [
        (c["source"], body, w)
        for c, w in zip(cards, weights, strict=True)
        if not invalid_body(feature, body := share_power(c["pt"], total))
        and body[0] >= min_power
    ]


def _options(context, feature, total):
    inputs = context["inputs"]
    return bodies(context["shapes"], feature, inputs["pips"], total, inputs["shape"])


def build(context, seed):
    """Fix the ability, then the budget and price, then spend the rest on a body."""
    record = {
        "inputs": {**context["inputs"], "seed": seed},
        "status": "no_budget",
        "feature": None,
        "budget": None,
        "price": None,
        "card": None,
        "extra_mana_comparison": None,
    }
    if context["budget"] is None:
        return record
    names = sorted(context["features"])
    feature = Random(f"{seed}:ability").choices(
        names, weights=[context["features"][f] for f in names]
    )[0]
    budget = {**context["budget"], "seed": seed, "draw": allowance(context, seed)}
    record |= {"feature": feature, "budget": budget}
    price = 0
    if feature != "vanilla":
        if feature not in context["stats"]:
            return record | {"status": "unsupported"}
        record["price"] = quoted(context["stats"][feature], f"{seed}:{feature}")
        if record["price"] is None:
            return record | {"status": "unpriced"}
        price = record["price"]["draw"]["value"]
        record["extra_mana_comparison"] = quoted(
            context["mana"].get(feature), f"{seed}:{feature}"
        )
    terms = {
        "bonus": context["inputs"]["premium"] or 0,
        "draw": Random(f"{seed}:rounding").random(),
    }
    total = settle(budget["draw"], feature, price, (0, 0), **terms)["remainder"]
    options = _options(context, feature, total)
    if not options:
        return record | {"status": "cannot_pay"}
    source, body, _ = Random(f"{seed}:shape").choices(
        options, weights=[w for *_, w in options]
    )[0]
    record["card"] = {
        "feature": feature,
        "body": list(body),
        "shape_source": source,
        "ledger": settle(budget["draw"], feature, price, body, **terms),
    }
    return record | {"status": "built"}


def subtract(budget, feature, prices):
    """Exact distribution of what is left after the ability is paid for."""
    left = Counter()
    for amount, p in budget.items():
        for price, q in prices.items():
            spend = price if DRAWBACKS & set(parts(feature)) else max(0, price)
            left[amount - spend] += p * q
    return dict(sorted(left.items()))


def _with_bonus(odds, bonus):
    whole, part = floor(bonus), bonus - floor(bonus)
    raised = Counter()
    for amount, p in odds.items():
        raised[amount + whole] += p * (1 - part)
        if part:
            raised[amount + whole + 1] += p * part
    return raised


def outlook(context):
    """Exact shares, without sampling, of what this slot would produce."""
    if context["budget"] is None:
        return None
    budget = _with_bonus(
        context["budget"]["probabilities"], context["inputs"]["premium"] or 0
    )
    status, built = Counter(), Counter()
    totals, power, price = {}, {}, {}
    for feature, p in context["features"].items():
        if feature != "vanilla" and feature not in context["stats"]:
            status["unsupported"] += p
            continue
        found = None if feature == "vanilla" else context["stats"][feature]
        if feature != "vanilla" and found is None:
            status["unpriced"] += p
            continue
        prices = found[0]["probabilities"] if found else {0: 1}
        kept, mean_power = {}, 0
        charged = {v: max(0, v) for v in prices}
        quoted_mean = sum(charged[v] * q for v, q in prices.items())
        for total, q in subtract(budget, feature, prices).items():
            options = _options(context, feature, total)
            if not options:
                status["cannot_pay"] += p * q
                continue
            kept[total] = q
            weight = sum(w for *_, w in options)
            mean_power += q * sum(b[0] * w for _, b, w in options) / weight
        share = sum(kept.values())
        built[feature] = p * share
        if share:
            totals[feature] = {k: q / share for k, q in kept.items()}
            power[feature] = mean_power / share
            paid = 0
            for v, q in prices.items():
                left = subtract(budget, feature, {v: 1})
                paid += charged[v] * q * sum(left[t] for t in left if t in kept)
            price[feature] = {"quoted": quoted_mean, "paid": paid / share}
    status["built"] = sum(built.values())
    mix = {f: v / status["built"] for f, v in built.items()} if status["built"] else {}
    return {
        "requested_mix": context["features"],
        "built_mix": mix,
        "status": {k: status[k] for k in STATUSES if status[k]},
        "totals": totals,
        "mean_power": power,
        "mean_price": price,
        "mean_total": sum(
            mix[f] * sum(k * q for k, q in t.items()) for f, t in totals.items()
        ),
    }
