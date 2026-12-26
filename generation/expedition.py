"""A simultaneous expedition race for testing drafted decks, with abstract effects."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from functools import lru_cache
from itertools import zip_longest

from generation.draft_simulation import COLORS

GOAL = 18
LIMIT = 16
KEYWORDS = {
    "flying",
    "reach",
    "deathtouch",
    "lifelink",
    "trample",
    "defender",
    "double strike",
}
# Match only immediate or entry effects. Never turn a cost, delayed trigger or
# conditional clause into a free effect by searching the whole rules paragraph.
RULES = {
    "fight": r"target creature you control fights target creature you don.t control",
    "rally": r"creatures you control get \+[0-9]+/\+[0-9]+ and gain haste until end of turn",
    "disrupt": r"target opponent discards (?:a card|two cards) and loses [0-9]+ life",
    "tribute": r"each opponent sacrifices a creature",
    "supply": r"create a spice token",
    "token": r"create (?:a|two|three) 1/1 .*creature tokens?",
    "draw": r"draw (?:a card|two cards|three cards)",
    "discard": r"discard a card",
    "scout": r"(?:scry|surveil) [12]",
    "mill": r"mill (?:two|three) cards",
    "recover": r"(?:you may )?return (?:up to one target|a) (?:permanent|creature|land) card(?: with mana value 2 or less)? from your graveyard to your hand",
    "ramp": r"search your library for a basic land card, put it onto the battlefield tapped, then shuffle",
    "survey": r"look at the top four cards of your library\. you may put a land card from among them onto the battlefield tapped\. put the rest on the bottom of your library in a random order",
    "extra": r"you may put a land card from your (?:hand|graveyard) onto the battlefield(?: tapped)?",
    "remove": r"(?:exile|destroy) target creature(?: with mana value [0-9]+ or less)?",
    "blast": r".+ deals [0-9]+ damage to (?:any target|target creature(?: or planeswalker)?)",
    "weaken": r"target creature gets -[0-9]+/-[0-9]+ until end of turn",
    "delay": r"(?:tap (?:up to two )?target creatures?(?: an opponent controls)?(?: and put a stun counter on it)?|(?:up to one )?target creature can.t block this turn|return target (?:nonland permanent|creature) to its owner.s hand)",
    "grow": r"put a \+1/\+1 counter on this creature",
    "boost": r"target creature(?: you control)? gets \+[0-9]+/\+[0-9]+ until end of turn",
    "gain": r"you gain [0-9]+ life",
    "drain": r"each opponent loses [0-9]+ life",
}
CAMPS = {
    "whenever a land enters under your control, you gain 2 life.": "land_gain",
    "whenever a land you control enters, you gain 2 life.": "land_gain",
    "whenever a creature with power 4 or greater enters under your control, draw a card.": "big_draw",
    "at the beginning of your upkeep, draw a card, then discard a card.": "filter",
    "whenever you cast a noncreature spell, scry 1.": "spell_scout",
    "whenever a creature you control attacks, it gets +1/+0 until end of turn.": "banner",
    "whenever a creature you control dies, each opponent loses 1 life and you gain 1 life.": "mourning",
}
PATTERNS = [(key, re.compile(pattern)) for key, pattern in RULES.items()]
TRIGGERS = {
    "death_spice": "when this creature dies, create a spice token.",
    "death_drain": "when this creature dies, each opponent loses 2 life.",
    "death_hit": "when this creature dies, this creature deals 2 damage to each opponent.",
    "advance": "whenever this creature attacks, put a +1/+1 counter on this creature.",
    "land": "whenever a land you control enters, this creature gets +1/+0 until end of turn.",
    "second_land": "whenever a land you control enters, if it’s the second land you’ve had enter this turn, put a +1/+1 counter on target creature you control.",
    "reserve": "as long as you control a permanent named spice, this creature gets +1/+0.",
    "reserve_air": "as long as you control a permanent named spice, this creature gets +1/+0 and has flying.",
    "second": "whenever you cast your second spell each turn, create a spice token.",
    "double": "whenever you cast your second spell each turn, this creature gets +1/+0 until end of turn.",
    "scry": "whenever you scry for the first time each turn, this creature gets +1/+0 until end of turn.",
    "scry_air": "whenever you scry for the first time each turn, up to one target creature you control gains flying until end of turn.",
    "swarm": "whenever you attack with two or more creatures, up to one target creature with power 2 or less can’t block this turn.",
    "large": "whenever a creature you control with power 4 or greater enters, up to one target creature can’t block this turn.",
    "death": "whenever another creature you control dies, each opponent loses 1 life and you gain 1 life. this ability triggers only once each turn.",
    "reinforce": "whenever another creature you control enters, up to one other target creature you control gets +0/+2 until end of turn. this ability triggers only once each turn.",
    "loot": "at the beginning of your end step, if you control a permanent named spice, draw a card, then discard a card.",
    "spend": "whenever you sacrifice an artifact, target creature you control gets +1/+0 and gains menace until end of turn. this ability triggers only once each turn.",
    "sacrifice": "whenever you sacrifice an artifact, this creature gets +2/+0 until end of turn. this ability triggers only once each turn.",
}
BY_TEXT = {text: key for key, text in TRIGGERS.items()}
BY_TEXT[
    "whenever another creature you control enters, this creature gets +0/+2 until end of turn. this ability triggers only once each turn."
] = "reinforce"


@dataclass(frozen=True, slots=True)
class Card:
    name: str
    cost: int = 0
    pips: tuple = ()
    source: int = 0
    power: int = 0
    health: int = 0
    keywords: frozenset = frozenset()
    triggers: frozenset = frozenset()
    effects: tuple = ()
    skipped: tuple = ()
    tapped: bool = False

    @property
    def inert(self):
        return not (self.health or self.effects or self.source)


TOKEN = Card("Scout", power=1, health=1)
BASICS = [Card(color, source=1 << i) for i, color in enumerate(COLORS)]


def compile_card(row, source=0):
    text = row["oracle_text"].lower()
    if source:
        skipped = tuple(
            line
            for line in text.splitlines()
            if line != "this land enters tapped." and not line.startswith("{t}: add ")
        )
        return Card(
            row["name"], source=source, tapped="enters tapped" in text, skipped=skipped
        )
    body = "Creature" in row["type_line"].split(" — ")[0].split()
    keywords = {k.lower() for k in row.get("keywords", [])}
    triggers, effects, skipped = set(), [], []
    if (
        not body
        and text.replace("’", "'")
        == "enchant creature\nenchanted creature loses all abilities and can't attack or block."
    ):
        text = "exile target creature."
    for line in text.splitlines():
        if not body and line in CAMPS:
            effects.append((CAMPS[line], 1, 0))
            continue
        if not line:
            continue
        if line in BY_TEXT and body:
            triggers.add(BY_TEXT[line])
            continue
        if set(line.split(", ")) <= KEYWORDS and body:
            keywords.update(line.split(", "))
            continue
        entry = line.startswith("when this creature enters, ")
        if (
            (body and not entry)
            or ":" in line
            or (line.startswith(("when", "at ", "as ", "if ")) and not entry)
        ):
            skipped.append(line)
            continue
        line = line.removeprefix("when this creature enters, ").rstrip(".")
        for part in (
            [line]
            if line.startswith("look at the top four")
            else re.split(r"\. (?:then )?|, then (?!shuffle)", line)
        ):
            kind = next((k for k, pattern in PATTERNS if pattern.fullmatch(part)), None)
            if kind is None:
                skipped.append(part)
                continue
            nums = tuple(map(int, re.findall(r"\d+", part)))
            amount = (
                2
                if "two " in part
                else 3
                if "three " in part
                else nums[0]
                if nums
                else 1
            )
            if kind in ("recover", "remove") and not nums:
                amount = 100

            if kind == "recover" and "land card" in part:
                kind = "recover_land"
            if kind == "disrupt":
                amount = 2 if "two cards" in part else 1
            if kind == "extra" and "graveyard" in part:
                kind = "replant"
            effects.append((kind, amount, nums[-1] if nums else 0))
    pips = tuple(
        1 << i
        for i, c in enumerate(COLORS)
        for _ in range(row["mana_cost"].count("{" + c + "}"))
    )
    return Card(
        row["name"],
        int(row["cmc"]),
        pips,
        0,
        int(row["power"]) if body else 0,
        int(row["toughness"]) if body else 0,
        frozenset(keywords & KEYWORDS),
        frozenset(triggers),
        tuple(effects),
        tuple(skipped),
    )


@lru_cache(maxsize=32768)
def pay(sources, pips, cost):
    """Consume distinct sources, saving flexible lands for the next deployment."""
    if len(sources) < cost:
        return None
    if not pips:
        return sources[cost:]
    for i, mask in enumerate(sources):
        if mask & pips[0]:
            left = pay(sources[:i] + sources[i + 1 :], pips[1:], cost - 1)
            if left is not None:
                return left
    return None


@dataclass(slots=True, eq=False)
class Unit:
    card: Card
    growth: int = 0
    wound: int = 0
    attack: int = 0
    guard: int = 0
    grounded: bool = False
    airborne: bool = False
    reinforced: bool = False
    paid_death: bool = False

    @property
    def force(self):
        return self.card.power + self.growth + self.attack

    @property
    def hp(self):
        return self.card.health + self.growth + self.guard - self.wound


def strongest(units):
    return max(units, key=lambda u: (u.force, u.hp), default=None)


@dataclass
class Side:
    library: list
    hand: list = field(default_factory=list)
    lands: list = field(default_factory=list)
    board: list = field(default_factory=list)
    discard: list = field(default_factory=list)
    progress: int = 0
    spice: int = 0
    scouted: bool = False
    land_count: int = 0
    camps: Counter = field(default_factory=Counter)

    def draw(self, n=1):
        for _ in range(min(n, len(self.library))):
            self.hand.append(self.library.pop())

    def drop(self):
        if self.hand:
            worst = min(
                self.hand,
                key=lambda c: (
                    (0 if len(self.lands) >= 5 else 6) if c.source else c.cost
                ),
            )
            self.hand.remove(worst)
            self.discard.append(worst)

    def scout(self):
        if self.library:
            need = len(self.lands) < 4 and not any(c.source for c in self.hand)
            if bool(self.library[-1].source) != need:
                self.library.insert(0, self.library.pop())
        if not self.scouted:
            for unit in self.board:
                if "scry" in unit.card.triggers:
                    unit.attack += 1
                if "scry_air" in unit.card.triggers:
                    strongest(self.board).airborne = True
            self.scouted = True

    def land(self, card):
        self.lands.append(card.source)
        self.land_count += 1
        self.progress += 2 * self.camps["land_gain"]
        for unit in self.board:
            if "land" in unit.card.triggers:
                unit.attack += 1
            if self.land_count == 2 and "second_land" in unit.card.triggers:
                strongest(self.board).growth += 1

    def recruit(self, card, enemy):
        for ally in self.board:
            if "large" in ally.card.triggers and card.power >= 4 and enemy.board:
                strongest(enemy.board).grounded = True
            if "reinforce" in ally.card.triggers and not ally.reinforced:
                ally.guard += 2
                ally.reinforced = True
        if card.power >= 4:
            self.draw(self.camps["big_draw"])
        unit = Unit(card)
        self.board.append(unit)
        return unit

    def clear(self):
        dead = [u for u in self.board if u.hp <= 0]
        if dead:
            self.progress += 2 * len(dead) * self.camps["mourning"]
            self.board = [u for u in self.board if u.hp > 0]
            self.discard.extend(u.card for u in dead if u.card is not TOKEN)
            for u in dead:
                self.spice += int("death_spice" in u.card.triggers)
                if u.card.triggers & {"death_drain", "death_hit"}:
                    self.progress += 2
            for u in self.board:
                if "death" in u.card.triggers and not u.paid_death:
                    self.progress += 2
                    u.paid_death = True

    def resolve(self, card, enemy):
        unit = self.recruit(card, enemy) if card.health else None
        for kind, n, m in card.effects:
            if kind in CAMPS.values():
                self.camps[kind] += 1
            elif kind == "fight" and self.board and enemy.board:
                ally = strongest(self.board)
                lethal = "deathtouch" in ally.card.keywords and ally.force > 0
                target = strongest(
                    [u for u in enemy.board if lethal or u.hp <= ally.force]
                ) or strongest(enemy.board)
                ally.wound += (
                    ally.hp
                    if target.force and "deathtouch" in target.card.keywords
                    else target.force
                )
                target.wound += target.hp if lethal else ally.force
                self.clear()
                enemy.clear()
            elif kind == "disrupt":
                for _ in range(n):
                    enemy.drop()
                self.progress += m
            elif kind == "tribute" and enemy.board:
                victim = min(enemy.board, key=lambda u: u.force)
                victim.wound += victim.hp
                enemy.clear()
            elif kind == "rally":
                for ally in self.board:
                    ally.attack += n
                    ally.guard += m
            elif kind == "supply":
                self.spice += 1
            elif kind == "token":
                for _ in range(n):
                    self.recruit(TOKEN, enemy)
            elif kind == "scout":
                self.scout()
            elif kind == "draw":
                self.draw(n)
            elif kind == "discard":
                self.drop()
            elif kind == "mill":
                self.discard.extend(self.library[-n:])
                del self.library[-n:]
            elif kind in ("recover", "recover_land"):
                found = next(
                    (
                        c
                        for c in reversed(self.discard)
                        if (
                            bool(c.source)
                            if kind == "recover_land"
                            else (c.health or c.source) and c.cost <= n
                        )
                    ),
                    None,
                )
                if found:
                    self.discard.remove(found)
                    self.hand.append(found)
            elif kind in ("survey", "extra", "ramp", "replant"):
                pile = (
                    self.hand
                    if kind == "extra"
                    else self.discard
                    if kind == "replant"
                    else self.library
                )
                if kind == "survey":
                    subset = pile[-4:]
                    del pile[-4:]
                else:
                    subset = pile
                found = next(
                    (
                        c
                        for c in reversed(subset)
                        if c.source and (kind != "ramp" or c in BASICS)
                    ),
                    None,
                )
                if found:
                    # Remove the located copy, even when an identical basic is deeper.
                    subset.pop(len(subset) - 1 - subset[::-1].index(found))
                    self.land(found)
                if kind == "survey":
                    pile[:0] = subset
            elif kind in ("remove", "blast", "weaken", "delay"):
                targets = [
                    u for u in enemy.board if kind != "remove" or u.card.cost <= n
                ]
                if kind == "delay":
                    for victim in sorted(targets, key=lambda u: -u.force)[:n]:
                        victim.grounded = True
                elif targets:
                    victim = strongest([u for u in targets if u.hp <= n]) or strongest(
                        targets
                    )
                    victim.wound += victim.hp if kind == "remove" else n
                    enemy.clear()
            elif kind == "grow" and unit:
                unit.growth += 1
            elif kind == "boost" and self.board:
                ally = strongest(self.board)
                ally.attack += n
                ally.guard += m
            elif kind in ("gain", "drain"):
                self.progress += n

    def deploy(self, enemy, log=None):
        self.draw()
        for _ in range(self.camps["filter"]):
            self.draw()
            self.drop()
        self.land_count = 0
        self.scouted = False
        sources = self.lands.copy()
        land = max(
            (c for c in self.hand if c.source),
            key=lambda c: (c.source.bit_count(), -self.lands.count(c.source)),
            default=None,
        )
        if land:
            self.hand.remove(land)
            self.land(land)
            if not land.tapped:
                sources.append(land.source)
        mana = tuple(sorted(sources, key=int.bit_count))
        count = 0
        while True:
            choices = []
            for i, c in enumerate(self.hand):
                if c.source or c.cost > len(mana) or not (c.health or c.effects):
                    continue
                if not c.health and any(
                    (
                        kind in ("blast", "weaken", "delay", "tribute", "fight")
                        and not enemy.board
                    )
                    or (
                        kind == "remove"
                        and not any(u.card.cost <= n for u in enemy.board)
                    )
                    for kind, n, _ in c.effects
                ):
                    continue
                if (
                    not c.health
                    and not self.board
                    and any(
                        kind in {"boost", "rally", "fight"} for kind, _, _ in c.effects
                    )
                ):
                    continue
                left = pay(mana, c.pips, c.cost)
                if left is not None:
                    choices.append((c.cost, c.power + c.health, -i, left))
            if not choices:
                break
            _, _, idx, mana = max(choices)
            card = self.hand.pop(-idx)
            if log is not None:
                log.append(card.name)
            if not card.health and self.camps["spell_scout"]:
                self.scout()
            count += 1
            if count == 2:
                for u in self.board:
                    self.spice += int("second" in u.card.triggers)
                    u.attack += int("double" in u.card.triggers)
            self.resolve(card, enemy)
        spend = any(u.card.triggers & {"sacrifice", "spend"} for u in self.board)
        reserve = any(
            u.card.triggers & {"reserve", "reserve_air", "loot"} for u in self.board
        )
        if mana and self.spice and (spend or not reserve or self.spice > 1):
            self.spice -= 1
            self.scout()
            for u in self.board:
                if "sacrifice" in u.card.triggers:
                    u.attack += 2
                if "spend" in u.card.triggers:
                    strongest(self.board).attack += 1
        for u in self.board:
            if self.spice and u.card.triggers & {"reserve", "reserve_air"}:
                u.attack += 1
                u.airborne |= "reserve_air" in u.card.triggers
            if self.spice and "loot" in u.card.triggers:
                self.draw()
                self.drop()


def _hit(unit, victim, team):
    if "defender" in unit.card.keywords and victim is None:
        return
    amount = unit.force * (2 if "double strike" in unit.card.keywords else 1)
    if victim is None:
        team.progress += amount
    elif amount:
        if "trample" in unit.card.keywords:
            team.progress += max(0, amount - victim.hp)
        victim.wound += (
            max(amount, victim.hp) if "deathtouch" in unit.card.keywords else amount
        )
    if "lifelink" in unit.card.keywords:
        team.progress += amount // 2


def clash(a, b):
    """Pair the air formations first, then the two ground formations."""
    for side, enemy in ((a, b), (b, a)):
        if len(side.board) >= 2 and any("swarm" in u.card.triggers for u in side.board):
            weak = strongest([u for u in enemy.board if u.force <= 2])
            if weak:
                weak.grounded = True
    formations = []
    for side in (a, b):
        for unit in side.board:
            unit.attack += side.camps["banner"]
            if not unit.grounded and "advance" in unit.card.triggers:
                unit.growth += 1
        ready = sorted(
            (u for u in side.board if not u.grounded), key=lambda u: -u.force
        )
        air = [u for u in ready if u.airborne or "flying" in u.card.keywords]
        ground = [u for u in ready if u not in air]
        formations.append((air, ground))
    (air_a, ground_a), (air_b, ground_b) = formations
    for air, other, guards in ((air_a, air_b, ground_b), (air_b, air_a, ground_a)):
        for unit in guards.copy():
            if len(air) > len(other) and "reach" in unit.card.keywords:
                other.append(unit)
                guards.remove(unit)

    for left, right in ((air_a, air_b), (ground_a, ground_b)):
        for x, y in zip_longest(left, right):
            if x:
                _hit(x, y, a)
            if y:
                _hit(y, x, b)
    for side in (a, b):
        for u in side.board:
            u.wound = max(0, u.wound - u.guard)
            u.attack = u.guard = 0
            u.grounded = u.airborne = u.reinforced = u.paid_death = False
        side.clear()


def play(left, right, first=0, trace=None):
    """Both sides finish the round. Resolve ties and the time cap as draws."""
    sides = [Side(list(deck)) for deck in (left, right)]
    for side in sides:
        side.draw(6)
    for turn in range(LIMIT):
        log = [[], []] if trace is not None else None
        start = (first + turn) % 2
        for i in (start, 1 - start):
            sides[i].deploy(sides[1 - i], log[i] if log is not None else None)
        clash(*sides)
        x, y = (s.progress for s in sides)
        if trace is not None:
            trace.append(
                {
                    "round": turn + 1,
                    "initiative": start,
                    "played": log,
                    "progress": [x, y],
                    "survivors": [[u.card.name for u in s.board] for s in sides],
                }
            )
        if max(x, y) >= GOAL:
            return (x > y) - (y > x), turn + 1
    return 0, LIMIT
