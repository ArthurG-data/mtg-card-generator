"""Study-only reading of a kicker creature as two cards: plain and kicked."""

import re
from typing import NamedTuple

import numpy as np

from models.mana_layers import COLOR_POWER, SUPPORT, forecast
from models.rules_core import NUMBERS, REMINDER, N, keyword_line
from scripts.set_mechanics import TIES

COST = re.compile(r"kicker ((?:\{[^{}x]+\})+)")
SYMBOL = re.compile(r"\{([^{}]+)\}")
GROW = re.compile(
    rf"if this creature was kicked, it enters with {N} \+1/\+1 counters? on it"
    r"(?: and with ([a-z ]+))?\."
)
ENTRY = "when this creature enters, if it was kicked, "
# The catalogue writes a card's own name as "~", which is not a word character.
SOURCE = re.compile(r"(?<!\w)(?:this spell|this creature|~|it) deals\b")
KINDS = ("body", "effect")
FITS = ("one", "effect", "line")
# Earlier scored designs needed before the effect price is rescaled.
MINIMUM = 5


class Versions(NamedTuple):
    """The kicker cost in mana and the two cards it separates."""

    cost: int
    kind: str
    plain: dict
    kicked: dict
    effect: str | None = None


def mana(cost):
    return sum(int(s) if s.isdigit() else 1 for s in SYMBOL.findall(cost))


def versions(card):
    """Both cards, or the reason this kicker is left out."""
    lines = [" ".join(x.split()) for x in card["text"].splitlines() if x.strip()]
    if any(x.startswith("multikicker") for x in lines):
        return "multikicker"
    [named] = [x for x in lines if x.startswith("kicker")]
    if " and/or " in named:
        return "two costs"
    if "{x}" in named:
        return "variable cost"
    cost = COST.fullmatch(named)
    if not cost:
        return "cost is not mana"
    if any("when you cast this spell" in x for x in lines):
        return "changes a cast trigger"
    plain, kicked, granted = [], [], []
    grow = 0
    entry = None
    for line in lines:
        if line == named:
            continue
        grown = GROW.fullmatch(line)
        if grown:
            if grown[2] and keyword_line(grown[2]) is None:
                return "kick not read"
            n = grown[1]
            grow += int(n) if n.isdigit() else NUMBERS[n]
            granted += [grown[2]] if grown[2] else []
        elif line.startswith(ENTRY):
            entry = line[len(ENTRY) :]
            kicked.append("when this creature enters, " + entry)
        elif "kicked" in line:
            return "kick not read"
        else:
            plain.append(line)
            kicked.append(line)
    if not grow and not entry:
        return "kick not read"
    if grow and entry:
        return "body and effect"
    names = [k for k in card["kw"] if k != "Kicker"]
    for name in granted:
        # Keep one keyword line, as the package reader expects.
        if kicked and keyword_line(kicked[0]) is not None:
            kicked[0] += ", " + name
        else:
            kicked.insert(0, name)
    return Versions(
        mana(cost[1]),
        "body" if grow else "effect",
        dict(card, text="\n".join(plain), kw=names),
        dict(
            card,
            text="\n".join(kicked),
            kw=names + [name.capitalize() for name in granted],
            power=str(int(card["power"]) + grow),
            toughness=str(int(card["toughness"]) + grow),
        ),
        entry,
    )


def spell_text(text):
    """Rules text as a spell would print it, so an effect can be matched to one."""
    plain = SOURCE.sub("source deals", REMINDER.sub("", text.lower()))
    return " ".join(plain.split())


def spell_price(effect, year, spells):
    """Median mana value of earlier instants and sorceries that do exactly this."""
    found = [r["mv"] for r in spells.get(spell_text(effect), ()) if r["year"] < year]
    return float(np.median(found)) if found else None


def plain_text(text):
    """A generated kicker creature without the kicker line and the paragraph it buys."""
    lines = text.splitlines()
    [i] = [i for i, x in enumerate(lines) if x.startswith("Kicker ")]
    if not lines[i + 1].startswith(TIES["kicker"]):
        raise ValueError(text)
    return "\n".join(lines[:i] + lines[i + 2 :])


def expected(train, rows):
    """Expected mana value of each row under the fixed staged forecast."""
    return forecast(COLOR_POWER, train, rows)[-1] @ SUPPORT


def line(earlier):
    """Least squares cost on effect price, from designs scored in earlier periods."""
    if len(earlier) < MINIMUM:
        return 0.0, 1.0
    x = np.array([r["effect_price"] for r in earlier])
    y = np.array([r["cost"] for r in earlier])
    slope, intercept = np.polyfit(x, y, 1)
    return float(intercept), float(slope)


def forecasts(row, known, earlier):
    """One cost for every kicker, the effect price, and the rescaled effect price."""
    intercept, slope = line(earlier)
    return (
        float(np.mean(known)),
        row["effect_price"],
        intercept + slope * row["effect_price"],
    )
