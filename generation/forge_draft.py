"""Translate reviewed rules lines and preserve the simulated draft's actual decks."""

from collections import Counter

from generation.forge_pairs import LANDS

SOLDIER = """Name:Soldier
ManaCost:no cost
Types:Creature Soldier
Colors:White
PT:1/1
Oracle:
"""

ENTER = "ChangesZone | Origin$ Any | Destination$ Battlefield | ValidCard$ Card.Self"
DIES = (
    "ChangesZone | Origin$ Battlefield | Destination$ Graveyard | ValidCard$ Card.Self"
)
SPICE = "DB$ Token | TokenScript$ @SPICE@ | TokenAmount$ 1"
STUN = (
    "SVar:Stun:DB$ PutCounter | Defined$ Targeted | CounterType$ STUN | CounterNum$ 1"
)
TAP = "Tap | ValidTgts$ Creature.OppCtrl"
TAP_STUN = TAP + " | SubAbility$ Stun"
TAP_TEXT = "Tap target creature an opponent controls."
STUN_TEXT = "Tap target creature an opponent controls and put a stun counter on it."

# The keys match whole lines of the pinned designs. Separate triggers stay
# separate even when they respond to the same event.
TRIGGERS = {
    "When this creature enters, create a Spice token.": (ENTER, SPICE),
    "When this creature enters, draw a card.": (ENTER, "DB$ Draw | NumCards$ 1"),
    "When this creature enters, scry 2.": (ENTER, "DB$ Scry | ScryNum$ 2"),
    "When this creature enters, put a +1/+1 counter on this creature.": (
        ENTER,
        "DB$ PutCounter | Defined$ Self | CounterType$ P1P1 | CounterNum$ 1",
    ),
    "When this creature enters, create a 1/1 white Soldier creature token.": (
        ENTER,
        "DB$ Token | TokenScript$ @SOLDIER@ | TokenAmount$ 1",
    ),
    "When this creature enters, tap target creature an opponent controls.": (
        ENTER,
        "DB$ " + TAP,
    ),
    "When this creature dies, tap target creature an opponent controls.": (
        DIES,
        "DB$ " + TAP,
    ),
    "When this creature enters, tap target creature an opponent controls and put a stun counter on it.": (
        ENTER,
        "DB$ " + TAP_STUN,
    ),
    "Whenever another creature enters under your control, tap target creature an opponent controls and put a stun counter on it.": (
        "ChangesZone | Origin$ Any | Destination$ Battlefield | ValidCard$ Creature.Other+YouCtrl | TriggerZones$ Battlefield",
        "DB$ " + TAP_STUN,
    ),
    "Whenever another creature you control dies, create a Spice token. This ability triggers only once each turn.": (
        "ChangesZone | Origin$ Battlefield | Destination$ Graveyard | ValidCard$ Creature.Other+YouCtrl | TriggerZones$ Battlefield | ActivationLimit$ 1",
        SPICE,
    ),
    "Whenever you cast your second spell each turn, create a Spice token. Scry 1.": (
        "SpellCast | ValidActivatingPlayer$ You | ActivatorThisTurnCast$ EQ2 | TriggerZones$ Battlefield",
        SPICE + " | SubAbility$ Look",
    ),
    "Whenever you scry for the first time each turn, this creature gets +1/+0 and can’t be blocked this turn.": (
        "Scry | ValidPlayer$ You | CheckSVar$ TimesScried | SVarCompare$ EQ1 | TriggerZones$ Battlefield",
        "DB$ Pump | Defined$ Self | NumAtt$ 1 | SubAbility$ Evade",
    ),
}
ABILITIES = {
    "{1}{W}, {T}: "
    + TAP_TEXT: f"A:AB$ {TAP} | Cost$ 1 W T | SpellDescription$ {TAP_TEXT}",
    "{2}{U}, {T}: "
    + STUN_TEXT: f"A:AB$ {TAP_STUN} | Cost$ 2 U T | SpellDescription$ {STUN_TEXT}",
    "{1}{B}, {T}: Each opponent loses 2 life.": "A:AB$ LoseLife | Defined$ Opponent | Cost$ 1 B T | LifeAmount$ 2 | SpellDescription$ Each opponent loses 2 life.",
    "Return target nonland permanent to its owner's hand. Scry 1.": "A:SP$ ChangeZone | Origin$ Battlefield | Destination$ Hand | ValidTgts$ Permanent.nonLand | SubAbility$ Look | SpellDescription$ Return target nonland permanent to its owner's hand. Scry 1.",
    "Tap up to two target creatures. Put a stun counter on each of them.": "A:SP$ Tap | ValidTgts$ Creature | TargetMin$ 0 | TargetMax$ 2 | SubAbility$ Stun | SpellDescription$ Tap up to two target creatures. Put a stun counter on each of them.",
}


def translate(card):
    """Only called on trusted design records after their fingerprint is checked."""
    lines = []
    for index, text in enumerate(card["oracle_text"].split("\n")):
        if text in ("Flying", "Lifelink", "Deathtouch", "Defender", "Menace"):
            lines.append("K:" + text)
        elif text == "Ward {1}":
            lines.append("K:Ward:1")
        elif text in ABILITIES:
            lines.append(ABILITIES[text])
        elif text in TRIGGERS:
            event, effect = TRIGGERS[text]
            action = f"Trigger{index}"
            lines.extend(
                [
                    f"T:Mode$ {event} | Execute$ {action} | TriggerDescription$ {text}",
                    f"SVar:{action}:{effect}",
                ]
            )
        else:
            raise ValueError(f"Unsupported Forge ability on {card['name']}: {text}")
    # Both the entry trigger and the activated ability can use the same effect.
    if any("SubAbility$ Stun" in line for line in lines):
        lines.append(STUN)
    if any("SubAbility$ Look" in line for line in lines):
        lines.append("SVar:Look:DB$ Scry | ScryNum$ 1")
    if any("SubAbility$ Evade" in line for line in lines):
        lines.extend(
            [
                "SVar:TimesScried:Count$YouScryThisTurn",
                "SVar:Evade:DB$ Effect | StaticAbilities$ CantBlock | RememberObjects$ Self | ExileOnMoved$ Battlefield | Duration$ EndOfTurn",
                "SVar:CantBlock:Mode$ CantBlockBy | ValidAttacker$ Creature.IsRemembered | Description$ This creature can't be blocked.",
            ]
        )
    return lines


def pod(cards, seed):
    from generation.draft_simulation import Pool, run

    return run(Pool(cards), pods=1, seed=seed, trace=True)["first_pod"]


def select(cards, seed, seats):
    if (
        seed is None
        or seed < 0
        or not seats
        or len(seats) != 2
        or len(set(seats)) != 2
        or not set(seats) <= set(range(1, 9))
    ):
        raise ValueError(
            "Choose a nonnegative draft seed and two distinct seats from 1 to 8"
        )
    by_seat = {s["seat"]: s for s in pod(cards, seed)}
    decks, trace = {}, {}
    for number in seats:
        seat = by_seat[number]
        counts = Counter(p["name"] for p in seat["picks"] if p["main"])
        if counts.keys() & set(LANDS.values()):
            raise ValueError("Drafted design conflicts with a basic land")
        counts.update({LANDS[c]: n for c, n in seat["basics"].items()})
        if counts.total() != 40:
            raise ValueError("Incomplete draft deck")
        label = f"Seat{number}"
        decks[label] = dict(counts)
        trace[label] = seat
    return decks, {"seed": seed, "seats": trace}
