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

THOPTER = """Name:Thopter
ManaCost:no cost
Types:Artifact Creature Thopter
PT:1/1
K:Flying
Oracle:Flying
"""

ATTACK = "Attacks | ValidCard$ Card.Self | TriggerZones$ Battlefield"
LANDFALL = "ChangesZone | Origin$ Any | Destination$ Battlefield | ValidCard$ Land.YouCtrl | TriggerZones$ Battlefield"
SACRIFICE = "Sacrificed | ValidPlayer$ You | ValidCard$ Artifact | TriggerZones$ Battlefield | ActivationLimit$ 1"
SOLDIER_EFFECT = "DB$ Token | TokenScript$ @SOLDIER@ | TokenAmount$ 1"
COUNTER = "DB$ PutCounter | Defined$ Self | CounterType$ P1P1 | CounterNum$ 1"
DAMAGE = "DealDamage | Defined$ Opponent | NumDmg$ 1"
PUMP = "DB$ Pump | Defined$ Self"
EXILE = "ChangeZone | Origin$ Battlefield | Destination$ Exile"
UNTIL_LEAVES = (
    "DB$ "
    + EXILE
    + " | ValidTgts$ Permanent.nonLand+OppCtrl | Duration$ UntilHostLeavesPlay"
)

# The keys match whole lines of the pinned designs. Separate triggers stay
# separate even when they respond to the same event.
TRIGGERS = {
    "When this creature dies, create a Spice token.": (DIES, SPICE),
    "When this creature dies, destroy target creature an opponent controls.": (
        DIES,
        "DB$ Destroy | ValidTgts$ Creature.OppCtrl",
    ),
    "When this creature dies, target creature you control gets +2/+2 until end of turn.": (
        DIES,
        "DB$ Pump | ValidTgts$ Creature.YouCtrl | NumAtt$ 2 | NumDef$ 2",
    ),
    "When this creature enters, you gain 2 life.": (
        ENTER,
        "DB$ GainLife | Defined$ You | LifeAmount$ 2",
    ),
    "When this creature enters, this creature deals 1 damage to each opponent.": (
        ENTER,
        "DB$ " + DAMAGE,
    ),
    "When this creature enters, create two 1/1 white Soldier creature tokens.": (
        ENTER,
        "DB$ Token | TokenScript$ @SOLDIER@ | TokenAmount$ 2",
    ),
    "When this creature enters, untap another target artifact you control.": (
        ENTER,
        "DB$ Untap | ValidTgts$ Artifact.Other+YouCtrl",
    ),
    "When this creature enters, exile target tapped creature an opponent controls.": (
        ENTER,
        "DB$ " + EXILE + " | ValidTgts$ Creature.OppCtrl+tapped",
    ),
    "When this enchantment enters, exile target nonland permanent an opponent controls until this enchantment leaves the battlefield.": (
        ENTER,
        UNTIL_LEAVES,
    ),
    "When this creature enters, mill three cards. You may return a land card from your graveyard to your hand. Create a Spice token.": (
        ENTER,
        "DB$ Mill | NumCards$ 3 | SubAbility$ RecoverLand",
    ),
    "When this creature enters, look at the top four cards of your library. You may put a land card from among them onto the battlefield tapped. Put the rest on the bottom of your library in a random order.": (
        ENTER,
        "DB$ Dig | DigNum$ 4 | ChangeNum$ 1 | ChangeValid$ Land | Optional$ True | DestinationZone$ Battlefield | Tapped$ True | RestRandomOrder$ True",
    ),
    "Whenever this creature attacks, tap target creature an opponent controls and put a stun counter on it.": (
        ATTACK,
        "DB$ " + TAP_STUN,
    ),
    "Whenever this creature attacks, put a +1/+1 counter on this creature.": (
        ATTACK,
        COUNTER,
    ),
    "Whenever this creature attacks, scry 1.": (ATTACK, "DB$ Scry | ScryNum$ 1"),
    "Whenever this creature attacks, you may sacrifice an artifact. When you do, target creature can't block this turn.": (
        ATTACK,
        "DB$ ImmediateTrigger | UnlessCost$ Sac<1/Artifact> | UnlessPayer$ You | UnlessSwitched$ True | Execute$ PreventBlock | TriggerDescription$ When you do, target creature can't block this turn.",
    ),
    "Whenever a creature with power 4 or greater enters under your control, draw a card.": (
        "ChangesZone | Origin$ Any | Destination$ Battlefield | ValidCard$ Creature.YouCtrl+powerGE4 | TriggerZones$ Battlefield",
        "DB$ Draw | NumCards$ 1",
    ),
    "Whenever another creature you control dies, you gain 1 life. This ability triggers only once each turn.": (
        "ChangesZone | Origin$ Battlefield | Destination$ Graveyard | ValidCard$ Creature.Other+YouCtrl | TriggerZones$ Battlefield | ActivationLimit$ 1",
        "DB$ GainLife | Defined$ You | LifeAmount$ 1",
    ),
    "Whenever another creature you control enters, this creature gets +0/+2 until end of turn. This ability triggers only once each turn.": (
        "ChangesZone | Origin$ Any | Destination$ Battlefield | ValidCard$ Creature.Other+YouCtrl | TriggerZones$ Battlefield | ActivationLimit$ 1",
        PUMP + " | NumDef$ 2",
    ),
    "Whenever you attack with two or more creatures, create a Spice token. This ability triggers only once each turn.": (
        "AttackersDeclared | AttackingPlayer$ You | ValidAttackers$ Creature | ValidAttackersAmount$ GE2 | TriggerZones$ Battlefield | ActivationLimit$ 1",
        SPICE,
    ),
    "Whenever you sacrifice an artifact, this creature deals 1 damage to each opponent. This ability triggers only once each turn.": (
        SACRIFICE,
        "DB$ " + DAMAGE,
    ),
    "Whenever you sacrifice an artifact, this creature gets +2/+0 until end of turn. This ability triggers only once each turn.": (
        SACRIFICE,
        PUMP + " | NumAtt$ 2",
    ),
    "Whenever you cast your second spell each turn, this creature gets +1/+0 until end of turn.": (
        "SpellCast | ValidActivatingPlayer$ You | ActivatorThisTurnCast$ EQ2 | TriggerZones$ Battlefield",
        PUMP + " | NumAtt$ 1",
    ),
    "Whenever a land you control enters, create a Spice token.": (LANDFALL, SPICE),
    "Whenever a land you control enters, if it’s the second land you’ve had enter this turn, create a Spice token.": (
        LANDFALL + " | CheckSVar$ LandsEntered | SVarCompare$ EQ2",
        SPICE,
    ),
    "At the beginning of combat on your turn, target creature you control gains vigilance until end of turn.": (
        "Phase | Phase$ BeginCombat | ValidPlayer$ You | TriggerZones$ Battlefield",
        "DB$ Pump | ValidTgts$ Creature.YouCtrl | KW$ Vigilance",
    ),
    "At the beginning of your end step, if you control a permanent named Spice, create a 1/1 white Soldier creature token.": (
        "Phase | Phase$ End of Turn | ValidPlayer$ You | IsPresent$ Permanent.YouCtrl+namedSpice | TriggerZones$ Battlefield",
        SOLDIER_EFFECT,
    ),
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
    "{3}{U}, {T}: "
    + STUN_TEXT: f"A:AB$ {TAP_STUN} | Cost$ 3 U T | SpellDescription$ {STUN_TEXT}",
    "{2}{W}, {T}: "
    + TAP_TEXT: f"A:AB$ {TAP} | Cost$ 2 W T | SpellDescription$ {TAP_TEXT}",
    "{1}{G}, {T}: Draw a card.": "A:AB$ Draw | Cost$ 1 G T | NumCards$ 1 | SpellDescription$ Draw a card.",
    "{1}{G}, {T}: Put a +1/+1 counter on this creature.": "A:AB$ PutCounter | Cost$ 1 G T | Defined$ Self | CounterType$ P1P1 | CounterNum$ 1 | SpellDescription$ Put a +1/+1 counter on CARDNAME.",
    "{1}{R}, {T}: This creature deals 1 damage to each opponent.": f"A:AB$ {DAMAGE} | Cost$ 1 R T | SpellDescription$ CARDNAME deals 1 damage to each opponent.",
    "{1}{R}, {T}: You may discard a card. If you do, draw a card.": "A:AB$ Draw | Cost$ 1 R T | NumCards$ 1 | UnlessCost$ Discard<1/Card> | UnlessPayer$ You | UnlessSwitched$ True | SpellDescription$ You may discard a card. If you do, draw a card.",
    "{2}, {T}: Tap target creature with power 2 or less.": "A:AB$ Tap | Cost$ 2 T | ValidTgts$ Creature.powerLE2 | SpellDescription$ Tap target creature with power 2 or less.",
    "{3}, {T}: Create a 1/1 colorless Thopter artifact creature token with flying.": "A:AB$ Token | Cost$ 3 T | TokenScript$ @THOPTER@ | TokenAmount$ 1 | SpellDescription$ Create a 1/1 colorless Thopter artifact creature token with flying.",
    "{T}: Add {G}.": "A:AB$ Mana | Cost$ T | Produced$ G | Amount$ 1 | SpellDescription$ Add {G}.",
    "{T}: Add {G} or {W}.": "A:AB$ Mana | Cost$ T | Produced$ Combo G W | Amount$ 1 | SpellDescription$ Add {G} or {W}.",
    "This land enters tapped unless you control two or fewer other lands.": "K:ETBReplacement:Other:CheckLands",
    "As long as you control a creature with power 4 or greater, this creature has menace.": "S:Mode$ Continuous | Affected$ Card.Self | IsPresent$ Creature.YouCtrl+powerGE4 | AddKeyword$ Menace | Description$ As long as you control a creature with power 4 or greater, CARDNAME has menace.",
    "Create two 1/1 white Soldier creature tokens.": "A:SP$ Token | TokenScript$ @SOLDIER@ | TokenAmount$ 2 | SpellDescription$ Create two 1/1 white Soldier creature tokens.",
    "This spell deals 3 damage to target creature or planeswalker.": "A:SP$ DealDamage | ValidTgts$ Creature,Planeswalker | NumDmg$ 3 | SpellDescription$ CARDNAME deals 3 damage to target creature or planeswalker.",
    "This spell deals 4 damage to any target. Scry 1.": "A:SP$ DealDamage | ValidTgts$ Any | NumDmg$ 4 | SubAbility$ Look | SpellDescription$ CARDNAME deals 4 damage to any target. Scry 1.",
    "Target creature you control gets +4/+4 and gains trample until end of turn.": "A:SP$ Pump | ValidTgts$ Creature.YouCtrl | NumAtt$ 4 | NumDef$ 4 | KW$ Trample | SpellDescription$ Target creature you control gets +4/+4 and gains trample until end of turn.",
    "Search your library for a basic land card, put it onto the battlefield tapped, then shuffle.": "A:SP$ ChangeZone | Origin$ Library | Destination$ Battlefield | ChangeType$ Land.Basic | ChangeNum$ 1 | Tapped$ True | SpellDescription$ Search your library for a basic land card, put it onto the battlefield tapped, then shuffle.",
    "Mill three cards. Return up to one target creature card from your graveyard to your hand. Create a Spice token.": "A:SP$ Mill | NumCards$ 3 | SubAbility$ RecoverCreature | SpellDescription$ Mill three cards. Return up to one target creature card from your graveyard to your hand. Create a Spice token.",
    **{
        f"Exile target creature with mana value {limit} or less.": f"A:SP$ {EXILE} | ValidTgts$ Creature.cmcLE{limit} | SpellDescription$ Exile target creature with mana value {limit} or less."
        for limit in (2, 4, 6)
    },
    "{1}{W}, {T}: "
    + TAP_TEXT: f"A:AB$ {TAP} | Cost$ 1 W T | SpellDescription$ {TAP_TEXT}",
    "{2}{U}, {T}: "
    + STUN_TEXT: f"A:AB$ {TAP_STUN} | Cost$ 2 U T | SpellDescription$ {STUN_TEXT}",
    "{1}{B}, {T}: Each opponent loses 2 life.": "A:AB$ LoseLife | Defined$ Opponent | Cost$ 1 B T | LifeAmount$ 2 | SpellDescription$ Each opponent loses 2 life.",
    "Return target nonland permanent to its owner's hand. Scry 1.": "A:SP$ ChangeZone | Origin$ Battlefield | Destination$ Hand | ValidTgts$ Permanent.nonLand | SubAbility$ Look | SpellDescription$ Return target nonland permanent to its owner's hand. Scry 1.",
    "Tap up to two target creatures. Put a stun counter on each of them.": "A:SP$ Tap | ValidTgts$ Creature | TargetMin$ 0 | TargetMax$ 2 | SubAbility$ Stun | SpellDescription$ Tap up to two target creatures. Put a stun counter on each of them.",
}


def translate(card, *, triggers=TRIGGERS, abilities=ABILITIES):
    """Compile complete, recognized lines from a reviewed or validated frame."""
    lines = []
    for index, text in enumerate(card["oracle_text"].splitlines()):
        keywords = [kw.capitalize() for kw in text.split(", ")]
        if set(keywords) <= {
            "Flying",
            "Lifelink",
            "Deathtouch",
            "Defender",
            "Menace",
            "Flash",
            "Reach",
            "Vigilance",
            "Haste",
            "Trample",
            "Double strike",
        }:
            lines.extend("K:" + kw for kw in keywords)
        elif text == "Ward {1}":
            lines.append("K:Ward:1")
        elif text in abilities:
            lines.append(abilities[text])
        elif text in triggers:
            event, effect = triggers[text]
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
    if "K:ETBReplacement:Other:CheckLands" in lines:
        lines.append(
            "SVar:CheckLands:DB$ Tap | ETB$ True | Defined$ ReplacedCard | ConditionPresent$ Land.Other+YouCtrl | ConditionCompare$ GE3 | SpellDescription$ CARDNAME enters tapped unless you control two or fewer other lands."
        )
    if any("CheckSVar$ LandsEntered" in line for line in lines):
        lines.append("SVar:LandsEntered:Count$ThisTurnEntered_Battlefield_Land.YouCtrl")
    if any("Execute$ PreventBlock" in line for line in lines):
        lines.append(
            "SVar:PreventBlock:DB$ Pump | ValidTgts$ Creature | KW$ CARDNAME can't block."
        )
    if any("SubAbility$ RecoverLand" in line for line in lines):
        lines.extend(
            [
                "SVar:RecoverLand:DB$ ChangeZone | Origin$ Graveyard | Destination$ Hand | Hidden$ True | ChangeType$ Land | ChangeNum$ 1 | Optional$ True | SubAbility$ CreateSpice",
                "SVar:CreateSpice:" + SPICE,
            ]
        )
    if any("SubAbility$ RecoverCreature" in line for line in lines):
        lines.extend(
            [
                "SVar:RecoverCreature:DB$ ChangeZone | Origin$ Graveyard | Destination$ Hand | ValidTgts$ Creature.YouOwn | TgtZone$ Graveyard | TargetMin$ 0 | TargetMax$ 1 | SubAbility$ CreateSpice",
                "SVar:CreateSpice:" + SPICE,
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
        or len(seats) not in (2, 8)
        or len(set(seats)) != len(seats)
        or not set(seats) <= set(range(1, 9))
    ):
        raise ValueError(
            "Choose a nonnegative draft seed and two distinct seats from 1 to 8 or the full pod"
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
