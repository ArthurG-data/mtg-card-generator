"""Bounded translation for generated cards outside the pinned design lists.

Only complete templates and known line combinations are accepted. Never
interpolate unvalidated input into the engine's script language.
"""

import re

from generation import forge_draft as d
from generation.text_synthesizer import CREATURE_SUBTYPES_BY_COLOR
from models.mechanics import Effect, Mechanic

GOBLIN = """Name:Goblin
ManaCost:no cost
Types:Creature Goblin
Colors:Red
PT:1/1
Oracle:
"""

SUBTYPES = {s for types in CREATURE_SUBTYPES_BY_COLOR.values() for s in types}
SUBTYPES.update(
    (
        "Human Rogue",
        "Human Noble",
        "Human Artificer",
        "Human Advisor",
        "Human Scout",
        "Human Rebel",
        "Human Warrior",
        "Human Pilot",
    )
)
OTHER = "ChangesZone | Origin$ Any | Destination$ Battlefield | ValidCard$ Creature.Other+YouCtrl | TriggerZones$ Battlefield"
UPKEEP = "Phase | Phase$ Upkeep | ValidPlayer$ You | TriggerZones$ Battlefield"
RESERVE = " | IsPresent$ Permanent.YouCtrl+namedSpice"
LOOT = "DB$ Draw | Defined$ You | NumCards$ 1 | SubAbility$ DiscardOne"
GOBLIN_EFFECT = "DB$ Token | TokenScript$ @GOBLIN@ | TokenAmount$ 1"

# Expand finite combinations only. A trigger always has its own action even
# when the same effect also occurs on another line.
EVENTS = {
    "When this creature enters": d.ENTER,
    "Whenever another creature enters under your control": OTHER,
    "Whenever this creature attacks": d.ATTACK,
    "When this creature dies": d.DIES,
}
EFFECTS = {
    "tap target creature an opponent controls.": "DB$ " + d.TAP,
    "create a 1/1 red Goblin creature token.": GOBLIN_EFFECT,
    "create a 1/1 white Soldier creature token.": d.SOLDIER_EFFECT,
    "surveil 1.": "DB$ Surveil | Amount$ 1",
    "target creature you control gets +1/+1 until end of turn.": "DB$ Pump | ValidTgts$ Creature.YouCtrl | NumAtt$ 1 | NumDef$ 1",
    "target creature an opponent controls gets -2/-2 until end of turn.": "DB$ Pump | ValidTgts$ Creature.OppCtrl | NumAtt$ -2 | NumDef$ -2",
    **{
        f"this creature deals {n} damage to each opponent.": f"DB$ DealDamage | Defined$ Opponent | NumDmg$ {n}"
        for n in (1, 2)
    },
}
# Only exact reviewed mechanics get engine bindings. A parsed modifier
# (such as an optional effect or a cap) cannot inherit the simpler script.
DRAW_EVENTS = {
    "self_etb": d.ENTER,
    "other_etb": OTHER,
    "attack": d.ATTACK,
    "dies": d.DIES,
}
LOOT_EFFECTS = (Effect("draw"), Effect("discard"))
UPKEEP_LOOT = Mechanic("your_upkeep", LOOT_EFFECTS).render()
TRIGGERS = {
    **d.TRIGGERS,
    **{
        Mechanic(event, (Effect("draw"),)).render(): (mode, "DB$ Draw | NumCards$ 1")
        for event, mode in DRAW_EVENTS.items()
    },
    **{
        f"{prefix}, {text}": (event, effect)
        for prefix, event in EVENTS.items()
        for text, effect in EFFECTS.items()
    },
    "Whenever you scry for the first time each turn, this creature gets +1/+0 until end of turn.": (
        "Scry | ValidPlayer$ You | TriggerZones$ Battlefield | CheckSVar$ TimesScried | SVarCompare$ EQ1",
        "DB$ Pump | Defined$ Self | NumAtt$ 1",
    ),
    "Whenever you attack with two or more creatures, target attacking creature gets +1/+0 until end of turn.": (
        "AttackersDeclared | AttackingPlayer$ You | ValidAttackers$ Creature | ValidAttackersAmount$ GE2 | TriggerZones$ Battlefield",
        "DB$ Pump | ValidTgts$ Creature.attacking | NumAtt$ 1",
    ),
    "Whenever another creature you control enters, create a Spice token. This ability triggers only once each turn.": (
        OTHER + " | ActivationLimit$ 1",
        d.SPICE,
    ),
    "Whenever another nontoken creature you control dies, create a Spice token. This ability triggers only once each turn.": (
        "ChangesZone | Origin$ Battlefield | Destination$ Graveyard | ValidCard$ Creature.Other+YouCtrl+!token | TriggerZones$ Battlefield | ActivationLimit$ 1",
        d.SPICE,
    ),
    "Whenever you draw your second card each turn, create a Spice token.": (
        "Drawn | ValidPlayer$ You | Number$ 2 | TriggerZones$ Battlefield",
        d.SPICE,
    ),
    "Whenever a land enters under your control, you gain 2 life.": (
        d.LANDFALL,
        "DB$ GainLife | Defined$ You | LifeAmount$ 2",
    ),
    UPKEEP_LOOT: (
        UPKEEP,
        LOOT,
    ),
    Mechanic("your_upkeep", LOOT_EFFECTS, condition="spice").render(): (
        UPKEEP + RESERVE,
        LOOT,
    ),
    "At the beginning of your end step, if you control a permanent named Spice, return up to one target creature card with mana value 2 or less from your graveyard to the battlefield.": (
        "Phase | Phase$ End of Turn | ValidPlayer$ You | TriggerZones$ Battlefield"
        + RESERVE,
        "DB$ ChangeZone | Origin$ Graveyard | Destination$ Battlefield | ValidTgts$ Creature.YouOwn+cmcLE2 | TgtZone$ Graveyard | TargetMin$ 0 | TargetMax$ 1",
    ),
}

ACTIVATED = {
    "{1}{W}, {T}: Create a 1/1 white Soldier creature token.": "Token | Cost$ 1 W T | TokenScript$ @SOLDIER@ | TokenAmount$ 1",
    "{1}{R}, {T}: This creature deals 2 damage to each opponent.": "DealDamage | Cost$ 1 R T | Defined$ Opponent | NumDmg$ 2",
    "{1}{U}, {T}: " + d.STUN_TEXT: d.TAP_STUN + " | Cost$ 1 U T",
    "{1}, Sacrifice an artifact: Target creature gets +2/+0 and gains trample until end of turn. Activate only once each turn.": "Pump | Cost$ 1 Sac<1/Artifact> | ValidTgts$ Creature | NumAtt$ 2 | KW$ Trample | ActivationLimit$ 1",
    "{2}{R}, {T}: Exile the top card of your library. Until the end of your next turn, you may play that card.": "Dig | Cost$ 2 R T | DigNum$ 1 | ChangeNum$ All | DestinationZone$ Exile | RememberChanged$ True | SubAbility$ Permission",
}
SPELLS = {
    "Counter target spell unless its controller pays {2}.": "Counter | TargetType$ Spell | ValidTgts$ Card | UnlessCost$ 2 | UnlessPayer$ TargetedController",
    "Target creature you control fights target creature you don't control.": "Pump | ValidTgts$ Creature.YouCtrl | NumAtt$ 0 | NumDef$ 0 | SubAbility$ FightOther",
    "Creatures you control get +1/+0 and gain haste until end of turn.": "PumpAll | ValidCards$ Creature.YouCtrl | NumAtt$ 1 | KW$ Haste",
    "Draw two cards, then discard a card. Create a Spice token.": "Draw | NumCards$ 2 | SubAbility$ LootSpice",
    "Search your library for a basic land card, put it onto the battlefield tapped, then shuffle. Create a Spice token.": "ChangeZone | Origin$ Library | Destination$ Battlefield | ChangeType$ Land.Basic | ChangeNum$ 1 | Tapped$ True | SubAbility$ MakeSpice",
    **{
        f"Target creature gets -{n}/-{n} until end of turn.": f"Pump | ValidTgts$ Creature | NumAtt$ -{n} | NumDef$ -{n}"
        for n in range(1, 6)
    },
    **{
        f"Target creature you control gets +{n}/+{n} and gains trample until end of turn.": f"Pump | ValidTgts$ Creature.YouCtrl | NumAtt$ {n} | NumDef$ {n} | KW$ Trample"
        for n in range(1, 6)
    },
    **{
        f"This spell deals {n} damage to any target. Scry 1.": f"DealDamage | ValidTgts$ Any | NumDmg$ {n} | SubAbility$ Look"
        for n in range(1, 6)
    },
    **{
        f"Return target nonland permanent to its owner's hand. Scry {n}.": f"ChangeZone | Origin$ Battlefield | Destination$ Hand | ValidTgts$ Permanent.nonLand | SubAbility$ Scry{n}"
        for n in (1, 2)
    },
}
ABILITIES = {
    **d.ABILITIES,
    **{
        text: f"A:SP$ {effect} | SpellDescription$ {text}"
        for text, effect in SPELLS.items()
    },
    **{
        text: f"A:AB$ {effect} | SpellDescription$ {text.split(': ', 1)[1]}"
        for text, effect in ACTIVATED.items()
    },
    **{
        f"As long as you control a permanent named Spice, this creature has {word}.": f"S:Mode$ Continuous | Affected$ Card.Self{RESERVE} | AddKeyword$ {kw} | Description$ As long as you control a permanent named Spice, CARDNAME has {word}."
        for word, kw in (("ward {2}", "Ward:2"), ("vigilance", "Vigilance"))
    },
}
EXTRAS = {
    "SubAbility$ FightOther": [
        "SVar:FightOther:DB$ Fight | Defined$ ParentTarget | ValidTgts$ Creature.YouDontCtrl"
    ],
    "SubAbility$ Scry1": ["SVar:Scry1:DB$ Scry | ScryNum$ 1"],
    "SubAbility$ Scry2": ["SVar:Scry2:DB$ Scry | ScryNum$ 2"],
    "SubAbility$ DiscardOne": [
        "SVar:DiscardOne:DB$ Discard | Defined$ You | Mode$ TgtChoose | NumCards$ 1"
    ],
    "SubAbility$ LootSpice": [
        "SVar:LootSpice:DB$ Discard | Defined$ You | Mode$ TgtChoose | NumCards$ 1 | SubAbility$ MakeSpice"
    ],
    "SubAbility$ MakeSpice": ["SVar:MakeSpice:" + d.SPICE],
    "SubAbility$ Permission": [
        "SVar:Permission:DB$ Effect | Duration$ UntilTheEndOfYourNextTurn | RememberObjects$ Remembered | StaticAbilities$ PlayExiled | ExileOnMoved$ Exile | SubAbility$ Forget",
        "SVar:PlayExiled:Mode$ Continuous | Affected$ Card.IsRemembered | AffectedZone$ Exile | MayPlay$ True | Description$ You may play the exiled card.",
        "SVar:Forget:DB$ Cleanup | ClearRemembered$ True",
    ],
}

# Multi-line spells must match as a unit. Targets and costs belong to the
# casting process and must not be modelled as extra effects at resolution.
SPECIAL = {
    (
        "Instant",
        "As an additional cost to cast this spell, you may sacrifice an artifact.\nTarget creature gets -2/-2 until end of turn. If the additional cost was paid, it gets -4/-4 until end of turn instead.",
    ): [
        "S:Mode$ OptionalCost | ValidCard$ Card.Self | EffectZone$ Hand,Stack,Graveyard,Exile,Library | Cost$ Sac<1/Artifact> | Description$ As an additional cost to cast this spell, you may sacrifice an artifact.",
        "A:SP$ Pump | ValidTgts$ Creature | NumAtt$ -X | NumDef$ -X | SpellDescription$ Target creature gets -2/-2 until end of turn, or -4/-4 instead if the additional cost was paid.",
        "SVar:X:Count$OptionalGenericCostPaid.4.2",
    ],
    (
        "Enchantment — Aura",
        "Enchant creature\nEnchanted creature loses all abilities and can't attack or block.",
    ): [
        "K:Enchant:Creature",
        "A:SP$ Attach | ValidTgts$ Creature | SpellDescription$ Enchant creature",
        "S:Mode$ Continuous | Affected$ Creature.EnchantedBy | RemoveAllAbilities$ True | Description$ Enchanted creature loses all abilities and can't attack or block.",
        "S:Mode$ CantAttack | ValidCard$ Creature.EnchantedBy",
        "S:Mode$ CantBlock | ValidCard$ Creature.EnchantedBy",
    ],
}
LAND_MANA = {
    f"{{T}}: Add {{{a}}} or {{{b}}}.": f"A:AB$ Mana | Cost$ T | Produced$ Combo {a} {b} | Amount$ 1 | SpellDescription$ Add {{{a}}} or {{{b}}}."
    for a in "WUBRG"
    for b in "WUBRG"
    if a != b
}
LAND_ENTRY = {
    "This land enters tapped.": [
        "K:ETBReplacement:Other:TapLand",
        "SVar:TapLand:DB$ Tap | ETB$ True | Defined$ ReplacedCard | SpellDescription$ CARDNAME enters tapped.",
    ],
    "This land enters tapped unless you pay 2 life.": [
        "K:ETBReplacement:Other:TapLand",
        "SVar:TapLand:DB$ Tap | ETB$ True | Defined$ ReplacedCard | UnlessCost$ PayLife<2> | UnlessPayer$ You | SpellDescription$ CARDNAME enters tapped unless you pay 2 life.",
    ],
}


def land(lines):
    if (
        len(lines) not in (2, 3)
        or lines[0] not in LAND_ENTRY
        or lines[1] not in LAND_MANA
    ):
        raise ValueError("Unsupported land")
    result = [*LAND_ENTRY[lines[0]], LAND_MANA[lines[1]]]
    if len(lines) == 3:
        if lines[2] != "{4}, {T}, Sacrifice this land: Draw a card.":
            raise ValueError("Unsupported land ability")
        result.append(
            "A:AB$ Draw | Cost$ 4 T Sac<1/CARDNAME> | NumCards$ 1 | SpellDescription$ Draw a card."
        )
    return result


def validate_frame(card):
    """Only these checked strings are copied to name, mana, types and PT fields."""
    if not all(
        isinstance(card.get(key), str)
        for key in ("name", "type_line", "mana_cost", "rarity", "oracle_text")
    ):
        raise ValueError("Missing or invalid card fields")
    name = card["name"]
    if (
        not re.fullmatch(r"[A-Za-z]+(?:[ '-][A-Za-z]+){0,7}", name)
        or len(name) > 80
        or name.lower()
        in {
            "cardname",
            "spice",
            "goblin",
            "soldier",
            "thopter",
            "plains",
            "island",
            "swamp",
            "mountain",
            "forest",
        }
    ):
        raise ValueError("Unsupported card name")
    if (
        card.get("rarity") not in {"common", "uncommon", "rare", "mythic"}
        or card.get("loyalty") is not None
    ):
        raise ValueError("Unsupported card frame")
    kind, _, subtype = card["type_line"].partition(" — ")
    creature = kind in ("Creature", "Artifact Creature", "Enchantment Creature")
    vehicle = card["type_line"] == "Artifact — Vehicle"
    if creature:
        if subtype not in SUBTYPES:
            raise ValueError("Unsupported subtype")
    elif card["type_line"] not in (
        "Instant",
        "Sorcery",
        "Land",
        "Enchantment",
        "Enchantment — Aura",
        "Artifact — Vehicle",
        "Artifact",
    ):
        raise ValueError("Unsupported card type")
    mana = card["mana_cost"]
    if kind == "Land":
        if mana != "":
            raise ValueError("Land with mana cost")
    elif (
        not re.fullmatch(r"(?:\{(?:[0-9]|1[0-9])\})?(?:\{[WUBRG]\}){0,8}", mana)
        or not mana
    ):
        raise ValueError("Unsupported mana cost")
    for field in ("power", "toughness"):
        if creature or vehicle:
            if not isinstance(card.get(field), str) or not re.fullmatch(
                "[0-9]|1[0-9]", card[field]
            ):
                raise ValueError("Unsupported stats")
        elif field in card:
            raise ValueError("Unexpected stats")
    return kind


def translate(card):
    kind = validate_frame(card)
    text = card["oracle_text"]
    if len(text) > 1200 or text != "\n".join(text.splitlines()) or "\n\n" in text:
        raise ValueError("Unsupported rules text")
    lines = text.splitlines()
    identity = (card["type_line"], text)
    if identity in SPECIAL:
        return SPECIAL[identity]
    if kind == "Land":
        return land(lines)
    if kind in ("Instant", "Sorcery"):
        if len(lines) != 1 or not ABILITIES.get(text, "").startswith("A:SP$"):
            raise ValueError("Unsupported spell")
    elif card["type_line"] == "Artifact — Vehicle":
        if not lines or not re.fullmatch("Crew [1-6]", lines[-1]) or len(lines) > 2:
            raise ValueError("Unsupported vehicle")
        if len(lines) == 2 and lines[0] not in (
            "Trample",
            "Flying",
            "Vigilance",
            "Haste",
        ):
            raise ValueError("Unsupported vehicle ability")
        return (["K:" + lines[0]] if len(lines) == 2 else []) + [
            "K:Crew:" + lines[-1][-1]
        ]
    elif card["type_line"] == "Enchantment — Aura":
        raise ValueError("Unsupported aura")
    else:
        if len(lines) > 5 or len(set(lines)) != len(lines):
            raise ValueError("Unsupported ability combination")
        for line in lines:
            if line in ABILITIES and not ABILITIES[line].startswith(
                ("A:AB$", "S:Mode$")
            ):
                raise ValueError("Expected a permanent ability")
            if "Creature" not in kind and (
                line not in TRIGGERS
                and line not in ABILITIES
                or "this creature" in line.lower()
            ):
                raise ValueError("Expected a noncreature ability")
            if (
                "this enchantment" in line or line == UPKEEP_LOOT
            ) and "Enchantment" not in kind:
                raise ValueError("Expected an enchantment")
    script = d.translate(card, triggers=TRIGGERS, abilities=ABILITIES)
    for marker, extras in EXTRAS.items():
        if any(marker in line for line in script):
            script.extend(extras)
    if any("CheckSVar$ TimesScried" in line for line in script) and not any(
        line.startswith("SVar:TimesScried:") for line in script
    ):
        script.append("SVar:TimesScried:Count$YouScryThisTurn")
    refs = [line.split(":")[1] for line in script if line.startswith("SVar:")]
    if len(refs) != len(set(refs)):
        raise ValueError("Conflicting helper effects")
    return script
