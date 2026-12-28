"""Study-only set designs: a hand-set mechanic share and a labelled vocabulary."""

import json
import re
from pathlib import Path
from random import Random
from typing import NamedTuple

from generation.text_synthesizer import PAYLOAD_ABILITIES
from models.mana_layers import ability_text
from models.rules_core import read
from models.starting_size import counters
from models.vanilla_budget import mana
from scripts.ability_domains import domain
from scripts.audit_ability_distribution import tags
from scripts.companion_mechanics import reading
from scripts.creature_ability_counts import describe
from scripts.linked_creature_effects import instructions

DATA = Path(__file__).resolve().parents[1] / "data"
# Earlier designs a mechanic needs before the fixed model's own price is used.
MINIMUM = 20
# How the companion reader names each relation.
READS = {"apart": "apart", "tied": "linked", "held": "carrier"}
TRIGGERS = {
    "entry": "When this creature enters, ",
    "attack": "Whenever this creature attacks, ",
}
ACTIVATED = re.compile(r"^((?:\{[^{}]+\})+), \{T\}: ")
# A paragraph with its own prerequisite or optional cost keeps it. No mechanic is tied to it.
GATED = ("if ", "you may ")
TIES = {
    "kicker": "When this creature enters, if it was kicked, ",
    "disguise": "When this creature is turned face up, ",
    "saddle": "Whenever this creature attacks while saddled, ",
}


class Entry(NamedTuple):
    """One mechanic in a set's list. Relations are tried in the order given."""

    name: str
    relations: tuple
    uses: str | None = None
    known: bool = False
    attacks: bool = False

    @property
    def domain(self):
        return domain(self.name)

    @property
    def delivery(self):
        return f"{self.uses} paragraph" if self.uses else "own line"


VOCABULARY = {
    e.name: e
    for e in (
        Entry("cycling", ("apart",), known=True),
        Entry("kicker", ("tied",), "entry", known=True),
        Entry("mobilize", ("apart",), attacks=True),
        Entry("offspring", ("apart",)),
        Entry("disguise", ("tied", "apart"), "entry"),
        Entry("plot", ("apart",)),
        Entry("saddle", ("tied",), "attack"),
        Entry("exhaust", ("held",), "activated"),
    )
}


class Design(NamedTuple):
    """A generated set's requested share of creatures with a mechanic, and its list."""

    name: str
    rate: float
    weights: dict


DESIGNS = (
    Design("none", 0.0, {}),
    Design("cycling", 0.05, {"cycling": 1}),
    Design("mobilize", 0.08, {"mobilize": 1}),
    Design("offspring", 0.13, {"offspring": 1}),
    Design("kicker", 0.20, {"kicker": 1}),
    Design("disguise", 0.30, {"disguise": 1}),
    Design("plot and saddle", 0.30, {"plot": 3, "saddle": 2}),
    Design(
        "exhaust, saddle and cycling", 0.50, {"exhaust": 2, "saddle": 1, "cycling": 2}
    ),
)


class Applied(NamedTuple):
    card: dict
    relation: str
    # The text the fixed model prices and the chance one mana went to the mechanic.
    priced: str
    surcharge: float


def surcharge():
    """Mana for a mechanic that stands apart, fitted before 2024 by the domain study."""
    saved = json.loads((DATA / "ability_domains_v1.json").read_text())
    return saved["before_2024"]["relation_only"]["apart"]


def design(seed):
    return DESIGNS[seed % len(DESIGNS)]


def assign(plan, key):
    """The set's share alone decides. The slot's own rules play no part."""
    if Random(f"{key}:mechanic").random() >= plan.rate:
        return None
    names = sorted(plan.weights)
    weights = [plan.weights[n] for n in names]
    return Random(f"{key}:mechanic:name").choices(names, weights=weights)[0]


def paid(n, card):
    """A cost of n mana, one of it colored when the card has a color."""
    colors = card["colors"]
    if not len(colors):
        return f"{{{n}}}"
    return (f"{{{n - 1}}}" if n > 1 else "") + f"{{{colors[0]}}}"


def keyword(name, card):
    mv = mana(card["mana_cost"])[0]
    if name == "cycling":
        return "Cycling {2}"
    if name == "kicker":
        return "Kicker " + paid(2 if mv <= 3 else 3, card)
    if name == "mobilize":
        return f"Mobilize {1 if mv <= 3 else 2}"
    if name == "offspring":
        return f"Offspring {{{1 if mv <= 2 else 2}}}"
    if name == "disguise":
        return "Disguise " + paid(min(7, mv + 1), card)
    if name == "plot":
        return "Plot " + card["mana_cost"]
    if name == "saddle":
        return f"Saddle {min(4, max(1, mv - 1))}"
    raise ValueError(name)


def host(lines, offset, uses):
    """The first paragraph with the right trigger and no prerequisite of its own."""
    for i in range(offset, len(lines)):
        line = lines[i]
        if uses == "activated":
            # The companion reader sees a held effect only if it is one of the ten known ones.
            known = set(tags(line)).intersection(PAYLOAD_ABILITIES)
            if ACTIVATED.match(line) and "Activate only" not in line and known:
                return i
        elif line.startswith(TRIGGERS[uses]) and not line[
            len(TRIGGERS[uses]) :
        ].startswith(GATED):
            return i
    return None


def apply(card, entry, extra):
    """The changed card, or the reason no relation of this mechanic fits the slot."""
    old = card["oracle_text"]
    lines = old.splitlines()
    offset = int(bool(len(card["keywords"])))
    for relation in entry.relations:
        new = list(lines)
        if relation == "apart":
            if entry.attacks and "Defender" in card["keywords"]:
                continue
            new.append(keyword(entry.name, card))
        else:
            i = host(lines, offset, entry.uses)
            if i is None:
                continue
            if relation == "held":
                cost = ACTIVATED.match(lines[i])
                new[i] = f"Exhaust — {cost[1]}: {lines[i][cost.end() :]}"
            else:
                body = lines[i][len(TRIGGERS[entry.uses]) :]
                new[i : i + 1] = [keyword(entry.name, card), TIES[entry.name] + body]
        text = "\n".join(new)
        found = set(tags(text))
        abilities = [
            a
            for a in card["abilities"]
            if a in found or (a == "draw" and "loot_rummage" in card["abilities"])
        ]
        made = dict(card, oracle_text=text, abilities=abilities)
        check(card, made, entry, relation)
        if entry.known:
            return Applied(made, relation, text, 0.0)
        return Applied(made, relation, old, extra if relation == "apart" else 0.0)
    if entry.uses and "apart" not in entry.relations:
        return f"no {entry.uses} paragraph"
    return "cannot attack"


def cores(text):
    found = read(ability_text(text))["effects"]
    return sorted((c.when, c.often, c.effect, c.amount, c.pays) for c in found)


def quantities(text):
    return sorted((effect, rule.amount) for effect, rule in instructions(text))


def paragraphs(text):
    return sum(k != "mechanic" for k in describe(text).kinds)


def check(old, made, entry, relation):
    """Raise unless the new text reads back as the intended rule and nothing else moved."""
    before, after = old["oracle_text"], made["oracle_text"]
    problems = []
    seen = reading(after)
    if [(m.name, m.relation) for m in seen.mechanics] != [
        (entry.name, READS[relation])
    ]:
        problems.append("mechanic")
    if seen.effects != reading(before).effects:
        problems.append("effects")
    if set(made["abilities"]).intersection(PAYLOAD_ABILITIES) != set(
        old["abilities"]
    ).intersection(PAYLOAD_ABILITIES):
        problems.append("effect tags")
    if describe(after).evergreen != describe(before).evergreen:
        problems.append("classic keywords")
    if counters(after).at_entry != counters(before).at_entry:
        problems.append("entry counters")
    # A held effect moves into the mechanic's line. The readers stop counting it there.
    held = relation == "held"
    if paragraphs(after) != paragraphs(before) - held:
        problems.append("paragraphs")
    if not held and cores(after) != cores(before):
        problems.append("timing")
    if not held and quantities(after) != quantities(before):
        problems.append("quantity")
    if held and not set(map(tuple, cores(after))) <= set(map(tuple, cores(before))):
        problems.append("held timing")
    if problems:
        raise ValueError((problems, before, after))
