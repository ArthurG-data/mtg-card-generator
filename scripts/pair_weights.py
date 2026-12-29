"""A weight per timing and effect, aimed at what the draw itself may write."""

from scripts.effect_weights import ENOUGH, STEP, clip
from scripts.own_triggers import role
from scripts.trigger_mix import STATIC, TIMINGS

SEPARATOR = " / "


def label(unit):
    """A pair as the census writes it, or an effect."""
    if isinstance(unit, str):
        return unit
    when, effect = unit
    return ("static" if when == STATIC else when) + SEPARATOR + effect


def name(unit):
    """The census kind that counts a pair or an effect."""
    return ("effect: " if isinstance(unit, str) else "pair: ") + label(unit)


def units(kept):
    """Pairs and effects that a kept paragraph with a role can write."""
    pairs = {pair for p in kept if role(p, TIMINGS) for pair in p.does}
    return pairs | {effect for _, effect in pairs}


def update(rates, own, found):
    """One round. `own` holds the rates on the creatures the draw may write.

    The draw is aimed at the printed rate less what the other creatures carry.
    """
    out = {}
    for unit in sorted(found, key=name):
        whole, part = rates.get(name(unit)), own.get(name(unit))
        if (
            whole
            and part
            and whole.get("printed_hits", 0) >= ENOUGH
            and part["hits"] >= ENOUGH
        ):
            left = whole["printed"] - (whole["generated"] - part["generated"])
            out[unit] = clip(max(left, 0.0) / part["generated"], STEP)
    return out


def saved(weights):
    """The weights with names a results file can hold."""
    return {label(unit): weights[unit] for unit in sorted(weights, key=name)}


def loaded(found):
    """The weights of a results file, pairs as the draw looks them up."""
    out = {}
    for key, weight in found.items():
        when, separator, effect = key.partition(SEPARATOR)
        if separator:
            out[STATIC if when == "static" else when, effect] = weight
        else:
            out[key] = weight
    return out
