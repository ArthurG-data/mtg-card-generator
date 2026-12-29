"""One weight per effect, fitted so the draw writes it as often as print has it."""

from scripts.own_triggers import role
from scripts.trigger_mix import TIMINGS

# Limits of one round's update and of the product over all rounds.
STEP = (0.5, 2.0)
TOTAL = (0.25, 4.0)
# Printed and generated creatures an effect needs before its weight is fitted.
ENOUGH = 20
ROUNDS = 3
EFFECT = "effect: "


def clip(value, limits):
    low, high = limits
    return min(high, max(low, value))


def writable(kept):
    """Effects that a kept paragraph with a role can write."""
    return {effect for p in kept if role(p, TIMINGS) for _, effect in p.does}


def update(rates, effects):
    """One round: the printed rate over the generated rate, where both are well seen."""
    out = {}
    for effect in sorted(effects):
        found = rates.get(EFFECT + effect)
        if found and found.get("printed_hits", 0) >= ENOUGH and found["hits"] >= ENOUGH:
            out[effect] = clip(found["printed"] / found["generated"], STEP)
    return out


def combine(weights, step):
    """The weights after one more round, within the limits of the product."""
    out = dict(weights)
    for effect, factor in step.items():
        out[effect] = round(clip(out.get(effect, 1.0) * factor, TOTAL), 3)
    return out
