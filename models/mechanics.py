"""Shared, bounded representation of a rules line. The first vocabulary covers draw."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class Effect:
    kind: str
    amount: int = 1
    target: str = "you"


@dataclass(frozen=True)
class Activation:
    mana: str = ""
    tap: bool = False
    sacrifice: str | None = None

    def render(self):
        parts = [self.mana] if self.mana else []
        if self.tap:
            parts.append("{T}")
        if self.sacrifice:
            parts.append("Sacrifice " + self.sacrifice)
        text = ", ".join(parts)
        if not text or parse_cost(text.lower()) != self:
            raise ValueError("Unsupported activation cost")
        return text


MANA = re.compile(r"(?:\{(?:[0-9]|1[0-9]|[wubrgc])\}){1,8}")
SACRIFICES = {
    "this artifact",
    "this land",
    "this creature",
    "this enchantment",
    "an artifact",
    "a creature",
    "a land",
    "~",
}


def parse_cost(text):
    parts = text.split(", ")
    mana = parts.pop(0).upper() if MANA.fullmatch(parts[0]) else ""
    tap = parts[:1] == ["{t}"]
    if tap:
        parts.pop(0)
    sacrifice = None
    if len(parts) == 1 and parts[0].startswith("sacrifice "):
        sacrifice = parts.pop()[10:]
        if sacrifice not in SACRIFICES:
            return None
    if parts or not (mana or tap or sacrifice):
        return None
    return Activation(mana, tap, sacrifice)


TRIGGERS = {
    "self_etb": "When this creature enters",
    "dies": "When this creature dies",
    "other_etb": "Whenever another creature enters under your control",
    "large_etb": "Whenever a creature with power 4 or greater enters under your control",
    "attack": "Whenever this creature attacks",
    "combat_hit": "Whenever this creature deals combat damage to a player",
    "your_upkeep": "At the beginning of your upkeep",
    "your_end": "At the beginning of your end step",
    "second_spell": "Whenever you cast your second spell each turn",
    "cast_enchantment": "Whenever you cast an enchantment spell",
    **{
        kind + "_etb": f"When this {kind} enters"
        for kind in ("aura", "artifact", "enchantment", "land", "permanent")
    },
    "named_etb": "When ~ enters",
    "named_dies": "When ~ dies",
}
SINGLE = {
    "spell",
    "dies",
    "named_dies",
    "self_etb",
    "named_etb",
    "aura_etb",
    "artifact_etb",
    "enchantment_etb",
    "land_etb",
    "permanent_etb",
}
CONDITIONS = {
    "artifact": "if you control an artifact",
    "enchantment": "if you control an enchantment",
    "another_creature": "if you control another creature",
    "spice": "if you control a permanent named Spice",
}
TRIGGER_LIMIT = " This ability triggers only once each turn."
ACTIVATION_LIMIT = " Activate only once each turn."


def _phrases():
    """One canonical spelling per ordered effect tuple. No free text in the codec."""
    for n, cards in enumerate(
        ("a card", "two cards", "three cards", "four cards", "five cards"), 1
    ):
        draw = Effect("draw", n)
        yield (draw,), "draw " + cards
        yield (Effect("draw", n, "target_player"),), "target player draws " + cards
        yield (draw, Effect("discard")), f"draw {cards}, then discard a card"
        for m in (1, 2, 3):
            yield (
                (draw, Effect("lose_life", m)),
                f"you draw {cards} and you lose {m} life",
            )
            yield (
                (
                    Effect("draw", n, "target_player"),
                    Effect("lose_life", m, "target_player"),
                ),
                f"target player draws {cards} and loses {m} life",
            )
            yield (Effect("scry", m), draw), f"scry {m}, then draw {cards}"
            yield (draw, Effect("scry", m)), f"draw {cards}. Scry {m}"
    yield (
        (Effect("draw", 2), Effect("discard"), Effect("create_spice")),
        "draw two cards, then discard a card. Create a Spice token",
    )
    yield (
        (Effect("create_spice"), Effect("draw")),
        "create a Spice token and draw a card",
    )
    yield (
        (Effect("return_hand", 1, "your_creature"), Effect("draw")),
        "return target creature you control to its owner’s hand. Draw a card",
    )


PHRASES = dict(_phrases())


def normalize(line):
    return line.lower().replace("’", "'")


BY_PHRASE = {normalize(v): k for k, v in PHRASES.items()}
BY_TRIGGER = {normalize(v): k for k, v in TRIGGERS.items()}


@dataclass(frozen=True)
class Mechanic:
    event: str
    effects: tuple[Effect, ...]
    cost: Activation | None = None
    condition: str | None = None
    optional: bool = False
    once_per_turn: bool = False

    @property
    def frequency(self):
        """Opportunity per resolution or source instance, never a game-wide cap."""
        if self.event in SINGLE or (
            self.cost
            and self.cost.sacrifice
            and (self.cost.sacrifice.startswith("this ") or self.cost.sacrifice == "~")
        ):
            return "single"
        return "repeatable"

    def render(self):
        if (self.event == "activated") != (self.cost is not None):
            raise ValueError("Activation and cost must occur together")
        if self.effects not in PHRASES:
            raise ValueError("Unsupported effect sequence")
        body = PHRASES[self.effects]
        if self.optional:
            if len(self.effects) != 1 or self.effects[0].target != "you":
                raise ValueError("Unsupported optional scope")
            body = "you may " + body
        if self.condition is not None:
            if self.condition not in CONDITIONS or self.event not in TRIGGERS:
                raise ValueError("Unsupported condition")
            body = CONDITIONS[self.condition] + ", " + body
        if self.event in TRIGGERS:
            return (
                TRIGGERS[self.event]
                + ", "
                + body
                + "."
                + (TRIGGER_LIMIT if self.once_per_turn else "")
            )
        body = body[0].upper() + body[1:] + "."
        if self.cost:
            return (
                self.cost.render()
                + ": "
                + body
                + (ACTIVATION_LIMIT if self.once_per_turn else "")
            )
        if self.event != "spell" or self.once_per_turn:
            raise ValueError("Unsupported event or limit")
        return body

    def record(self):
        return {**asdict(self), "frequency": self.frequency}


def parse_draw(line, *, spell=False):
    """Accept a complete, canonically reversible line in the given card context."""
    if len(line) > 600 or "\n" in line or "\r" in line:
        return None
    text = normalize(line)
    head, sep, rest = text.partition(", ")
    event, cost = "spell", None
    if not spell:
        if sep and head in BY_TRIGGER:
            event, text = BY_TRIGGER[head], rest
        else:
            prefix, sep, text = text.partition(": ")
            if not sep or not (cost := parse_cost(prefix)):
                return None
            event = "activated"
    limit = normalize(ACTIVATION_LIMIT if cost else TRIGGER_LIMIT)
    capped = text.endswith(limit)
    if capped:
        if spell:
            return None
        text = text.removesuffix(limit)
    if not text.endswith("."):
        return None
    text = text[:-1]
    condition = None
    if event in TRIGGERS:
        for key, value in CONDITIONS.items():
            prefix = normalize(value) + ", "
            if text.startswith(prefix):
                condition = key
                text = text.removeprefix(prefix)
                break
    optional = text.startswith("you may ")
    effects = BY_PHRASE.get(text.removeprefix("you may "))
    if not effects or (optional and (len(effects) != 1 or effects[0].target != "you")):
        return None
    result = Mechanic(event, effects, cost, condition, optional, capped)
    return result if normalize(result.render()) == normalize(line) else None


CANDIDATE = re.compile(r"\bdraws?\b", re.IGNORECASE)
WATCH = re.compile(
    r"whenever you draw your second card each turn, [^.\n]+\.", re.IGNORECASE
)


def draw_lines(text, *, spell=False):
    """Keep every mention, including unresolved clauses and events watching a draw."""
    for number, line in enumerate(text.splitlines(), 1):
        if not CANDIDATE.search(line):
            continue
        entry = {"line": number, "text": line, "status": "unresolved", "mechanic": None}
        if WATCH.fullmatch(line) and len(CANDIDATE.findall(line)) == 1:
            entry["status"] = "draw_trigger"
        elif mechanic := parse_draw(line, spell=spell):
            entry.update(status="matched", mechanic=mechanic.record())
        yield entry
