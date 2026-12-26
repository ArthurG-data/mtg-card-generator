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
    life: int = 0
    discard: bool = False

    def render(self):
        parts = [self.mana] if self.mana else []
        if self.tap:
            parts.append("{T}")
        if self.life:
            parts.append(f"Pay {self.life} life")
        if self.discard:
            parts.append("Discard a card")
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
    life = 0
    if parts and (match := re.fullmatch(r"pay ([1-9]) life", parts[0])):
        life = int(match[1])
        parts.pop(0)
    discard = parts[:1] == ["discard a card"]
    if discard:
        parts.pop(0)
    sacrifice = None
    if len(parts) == 1 and parts[0].startswith("sacrifice "):
        sacrifice = parts.pop()[10:]
        if sacrifice not in SACRIFICES:
            return None
    if parts or not (mana or tap or sacrifice or life or discard):
        return None
    return Activation(mana, tap, sacrifice, life, discard)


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
V1_EVENTS = frozenset(TRIGGERS) | {"activated", "spell"}
TRIGGERS.update(
    {
        "artifact_dies": "When this artifact is put into a graveyard from the battlefield",
        "your_draw_step": "At the beginning of your draw step",
        "each_draw_step": "At the beginning of each player's draw step",
        "opponent_draw": "Whenever an opponent draws a card",
        "hit_opponent": "Whenever this creature deals damage to an opponent",
        "enchanted_hit": "Whenever enchanted creature deals damage to an opponent",
        "equipped_combat": "Whenever equipped creature deals combat damage to a player",
        "controlled_combat": "Whenever a creature you control deals combat damage to a player",
        "becomes_tapped": "Whenever this creature becomes tapped",
        "small_etb": "Whenever another creature you control with power 2 or less enters",
        "equipment_etb": "Whenever an Equipment you control enters",
        "death": "Whenever a creature dies",
        "enters_or_attacks": "Whenever this creature enters or attacks",
        "cast": "Whenever you cast a spell",
        **{
            "cast_"
            + kind: f"Whenever you cast a{'n' if kind[0] in 'ai' else ''} {kind} spell"
            for kind in ("creature", "noncreature", "instant", "artifact", "sorcery")
        },
    }
)
SINGLE = {
    "artifact_dies",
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
V1_CONDITIONS = frozenset(CONDITIONS)
CONDITIONS.update(
    {
        "untapped": "if this artifact is untapped",
        "gained_life": "if you gained life this turn",
    }
)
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
V1_EFFECTS = frozenset(PHRASES)
PHRASES.update(
    {
        (Effect("draw", 7),): "draw seven cards",
        (Effect("draw", 1, "each_player"),): "each player draws a card",
        (
            Effect("draw", 2),
            Effect("discard", 2),
        ): "draw two cards, then discard two cards",
        (Effect("scry", 4), Effect("draw", 2)): "scry 4, then draw two cards",
        (Effect("gain_life", 1), Effect("draw")): "you gain 1 life and draw a card",
        (Effect("gain_life", 2), Effect("draw")): "you gain 2 life and draw a card",
        (
            Effect("draw_next_upkeep"),
        ): "draw a card at the beginning of the next turn's upkeep",
    }
)
ALL_PHRASES = {
    **PHRASES,
    (Effect("draw_additional"),): "draw an additional card",
    (
        Effect("draw_additional", 1, "active_player"),
    ): "that player draws an additional card",
    (
        Effect("draw_additional", 2, "active_player"),
    ): "that player draws two additional cards",
}


@dataclass(frozen=True)
class Payment:
    kind: str
    amount: int = 1
    symbol: str | None = None


# Resolution payments happen only after the trigger fires. They are distinct
# from the price of activating an ability and from mandatory discard effects.
PAYMENTS = {
    Payment("discard"): "discard a card",
    **{
        Payment(
            "mana", int(symbol) if symbol.isdigit() else 1, symbol
        ): f"pay {{{symbol}}}"
        for symbol in "12345WUBRG"
    },
    **{Payment("life", n): f"pay {n} life" for n in range(1, 6)},
}
PAY_PREFIXES = {f"you may {v.lower()}. if you do, ": k for k, v in PAYMENTS.items()}
OPTIONAL_LOOT = "you may draw a card. If you do, discard a card"
TIMINGS = {
    (False, False): "",
    (False, True): ACTIVATION_LIMIT,
    (True, False): " Activate only as a sorcery.",
    (True, True): " Activate only as a sorcery and only once each turn.",
}


def normalize(line):
    return line.lower().replace("’", "'")


BY_PHRASE = {normalize(v): k for k, v in ALL_PHRASES.items()}
BY_TRIGGER = {normalize(v): k for k, v in TRIGGERS.items()}


@dataclass(frozen=True)
class Mechanic:
    event: str
    effects: tuple[Effect, ...]
    cost: Activation | None = None
    condition: str | None = None
    optional: bool = False
    once_per_turn: bool = False
    sorcery_only: bool = False
    payment: Payment | None = None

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
        if self.effects not in ALL_PHRASES:
            raise ValueError("Unsupported effect sequence")
        if self.sorcery_only and not self.cost:
            raise ValueError("Timing restriction requires activation")
        body = ALL_PHRASES[self.effects]
        if self.effects[0].kind == "draw_additional":
            event = (
                "each_draw_step"
                if self.effects[0].target == "active_player"
                else "your_draw_step"
            )
            if self.event != event or self.optional or self.payment:
                raise ValueError("Additional draw requires the matching draw step")
        if self.payment is not None:
            if (
                self.optional
                or self.event not in TRIGGERS
                or self.payment not in PAYMENTS
            ):
                raise ValueError("Unsupported resolution payment")
            body = "you may " + PAYMENTS[self.payment] + ". If you do, " + body
        if self.optional and self.effects == (Effect("draw"), Effect("discard")):
            body = OPTIONAL_LOOT
        elif self.optional:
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
                + TIMINGS[self.sorcery_only, self.once_per_turn]
            )
        if self.event != "spell" or self.once_per_turn:
            raise ValueError("Unsupported event or limit")
        return body

    def record(self):
        # Preserve the original trace shape for unchanged rules.
        data = {**asdict(self), "frequency": self.frequency}
        for key in ("payment", "sorcery_only"):
            if not data[key]:
                del data[key]
        if data["cost"]:
            for key in ("life", "discard"):
                if not data["cost"][key]:
                    del data["cost"][key]
        return data


def parse_draw(line, *, spell=False, legacy=False):
    """Parse a reversible line. Use legacy=True only to reproduce the v1 audit."""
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
    capped = sorcery = False
    if cost:
        for (timing, cap), suffix in TIMINGS.items():
            if suffix and text.endswith(normalize(suffix)):
                text = text.removesuffix(normalize(suffix))
                sorcery, capped = timing, cap
                break
    elif not spell and text.endswith(normalize(TRIGGER_LIMIT)):
        capped = True
        text = text.removesuffix(normalize(TRIGGER_LIMIT))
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
    payment = None
    if event in TRIGGERS:
        for prefix, key in PAY_PREFIXES.items():
            if text.startswith(prefix):
                payment = key
                text = text.removeprefix(prefix)
                break
    optional = text.startswith("you may ")
    loot = text == normalize(OPTIONAL_LOOT)
    effects = (
        (Effect("draw"), Effect("discard"))
        if loot
        else BY_PHRASE.get(text.removeprefix("you may "))
    )
    if not effects:
        return None
    if legacy and (
        event not in V1_EVENTS
        or effects not in V1_EFFECTS
        or (condition and condition not in V1_CONDITIONS)
        or (cost and (cost.discard or cost.life))
        or payment
        or loot
        or sorcery
    ):
        return None
    result = Mechanic(
        event,
        effects,
        cost=cost,
        condition=condition,
        optional=optional,
        once_per_turn=capped,
        sorcery_only=sorcery,
        payment=payment,
    )
    try:
        rendered = result.render()
    except ValueError:
        return None
    return result if normalize(rendered) == normalize(line) else None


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
