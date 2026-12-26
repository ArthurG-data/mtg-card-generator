"""Fixed two-colour compatibility fixtures shared by Arrakis card seeds."""

LANDS = dict(
    zip("WUBRG", ("Plains", "Island", "Swamp", "Mountain", "Forest"), strict=True)
)

# Each deck has a tapped dual, a signpost and five four-of support cards.
PAIRS = {
    "WU": (
        "Screened Observatory",
        "Veil Reader",
        "Ration Courier",
        "Watch at First Light",
        "Check the Bearings",
        "Cistern Lookout",
        "Carryall Surveyor",
    ),
    "UB": (
        "Sunken Archive",
        "Vault Listener",
        "Cistern Lookout",
        "Filter Salvager",
        "Smuggling Escort",
        "Carryall Surveyor",
        "Midnight Decree",
    ),
    "BR": (
        "Slag Canal",
        "Quota Overseer",
        "Filter Salvager",
        "Black Market Archivist",
        "Shift Breaker",
        "Sealed Field Kit",
        "Sever the Towline",
    ),
    "RG": (
        "Drumming Flats",
        "Drumline Pathfinder",
        "Dune Skirmisher",
        "Sever the Towline",
        "Root Surveyor",
        "Burrowing Colossus",
        "Shift Breaker",
    ),
    "GW": (
        "Sheltered Cistern",
        "Cistern Keeper",
        "Root Surveyor",
        "Burrowing Colossus",
        "Sorting Crawler",
        "Ration Courier",
        "Watch at First Light",
    ),
    "WB": (
        "Tribute Hall",
        "Tithe Assessor",
        "Ration Courier",
        "Watch at First Light",
        "Reclamation Detail",
        "Midnight Decree",
        "Filter Salvager",
    ),
    "UR": (
        "Sifting Station",
        "Separator Engineer",
        "Check the Bearings",
        "Cistern Lookout",
        "Dune Skirmisher",
        "Sever the Towline",
        "Sealed Field Kit",
    ),
    "BG": (
        "Reclaimed Hollow",
        "Basin Reclaimer",
        "Reclamation Detail",
        "Filter Salvager",
        "Midnight Decree",
        "Root Surveyor",
        "Burrowing Colossus",
    ),
    "RW": (
        "Hidden Approach",
        "Ridge Ambusher",
        "Dune Skirmisher",
        "Shift Breaker",
        "Sever the Towline",
        "Ration Courier",
        "Watch at First Light",
    ),
    "GU": (
        "Dew Catchment",
        "Dew Basin Planner",
        "Root Surveyor",
        "Burrowing Colossus",
        "Check the Bearings",
        "Carryall Surveyor",
        "Vanishing Route",
    ),
}
MATCHUPS = (("WU", "BR"), ("UB", "RG"), ("GW", "UR"), ("WB", "GU"), ("BG", "RW"))


def dual_land(a, b):
    return [
        "K:ETBReplacement:Other:Arrive",
        "SVar:Arrive:DB$ Tap | ETB$ True | Defined$ ReplacedCard | SpellDescription$ CARDNAME enters tapped.",
        f"A:AB$ Mana | Cost$ T | Produced$ Combo {a} {b} | Amount$ 1 | SpellDescription$ Add {{{a}}} or {{{b}}}.",
    ]


def decks():
    return {
        pair: {
            LANDS[pair[0]]: 7,
            LANDS[pair[1]]: 6,
            dual: 4,
            signpost: 3,
            **dict.fromkeys(support, 4),
        }
        for pair, (dual, signpost, *support) in PAIRS.items()
    }


def scripts(pilot, entry):
    # Bind only trusted designs. Never interpolate rules from an input export.
    create = "DB$ Token | TokenScript$ @SPICE@ | TokenAmount$ 1"
    spice = [
        entry + " | TriggerDescription$ When CARDNAME enters, create a Spice token.",
        "SVar:Arrive:" + create,
    ]
    cant_block = "DB$ Pump | ValidTgts$ Creature | TargetMin$ 0 | TargetMax$ 1 | KW$ CARDNAME can't block."
    once = " | ActivationLimit$ 1"
    another = "ChangesZone | Origin$ Any | Destination$ Battlefield | ValidCard$ Creature.Other+YouCtrl"

    def trigger(event, description, effect):
        return [
            f"T:Mode$ {event} | TriggerZones$ Battlefield | Execute$ Reward | TriggerDescription$ {description}",
            "SVar:Reward:" + effect,
        ]

    bindings = {
        name: pilot[name]
        for name in (
            "Veil Reader",
            "Check the Bearings",
            "Cistern Lookout",
            "Root Surveyor",
            "Dew Basin Planner",
        )
    }
    for (a, b), (dual, *_) in PAIRS.items():
        bindings[dual] = dual_land(a, b)
    for name in (
        "Filter Salvager",
        "Shift Breaker",
        "Sorting Crawler",
        "Ration Courier",
        "Burrowing Colossus",
    ):
        bindings[name] = spice
    return {
        **bindings,
        "Carryall Surveyor": ["K:Flying", *spice],
        "Smuggling Escort": [
            "S:Mode$ Continuous | Affected$ Card.Self | IsPresent$ Artifact.YouCtrl | AddKeyword$ Menace | Description$ As long as you control an artifact, CARDNAME has menace."
        ],
        "Sealed Field Kit": [
            "A:AB$ Draw | Cost$ 2 T Sac<1/CARDNAME> | NumCards$ 1 | SpellDescription$ Draw a card."
        ],
        "Black Market Archivist": [
            "A:AB$ Draw | Cost$ 1 Sac<1/Artifact> | NumCards$ 1 | ActivationLimit$ 1 | SpellDescription$ Draw a card. Activate only once each turn."
        ],
        "Vanishing Route": [
            "A:SP$ ChangeZone | Origin$ Battlefield | Destination$ Hand | ValidTgts$ Permanent.nonLand | SpellDescription$ Return target nonland permanent to its owner's hand."
        ],
        "Sever the Towline": [
            "A:SP$ DealDamage | ValidTgts$ Creature | NumDmg$ 3 | SpellDescription$ CARDNAME deals 3 damage to target creature."
        ],
        "Midnight Decree": [
            "A:SP$ Destroy | ValidTgts$ Creature | SubAbility$ Gain | SpellDescription$ Destroy target creature. You gain 2 life.",
            "SVar:Gain:DB$ GainLife | Defined$ You | LifeAmount$ 2",
        ],
        "Watch at First Light": [
            "A:SP$ Pump | ValidTgts$ Creature | NumAtt$ 1 | NumDef$ 2 | SubAbility$ Look | SpellDescription$ Target creature gets +1/+2 until end of turn. Scry 1.",
            "SVar:Look:DB$ Scry | ScryNum$ 1",
        ],
        "Reclamation Detail": [
            entry
            + " | TriggerDescription$ When CARDNAME enters, mill two cards. You gain 1 life.",
            "SVar:Arrive:DB$ Mill | NumCards$ 2 | SubAbility$ Gain",
            "SVar:Gain:DB$ GainLife | Defined$ You | LifeAmount$ 1",
        ],
        "Dune Skirmisher": [
            entry
            + " | TriggerDescription$ When CARDNAME enters, up to one target creature can't block this turn.",
            "SVar:Arrive:" + cant_block,
        ],
        "Vault Listener": [
            *trigger(
                "Phase | Phase$ End of Turn | ValidPlayer$ You | IsPresent$ Permanent.YouCtrl+namedSpice",
                "At the beginning of your end step, if you control a permanent named Spice, draw a card, then discard a card.",
                "DB$ Draw | Defined$ You | NumCards$ 1 | SubAbility$ DiscardOne",
            ),
            "SVar:DiscardOne:DB$ Discard | Defined$ You | NumCards$ 1 | Mode$ TgtChoose",
        ],
        "Quota Overseer": trigger(
            "Sacrificed | ValidPlayer$ You | ValidCard$ Artifact" + once,
            "Whenever you sacrifice an artifact, target creature you control gets +1/+0 and gains menace until end of turn. This ability triggers only once each turn.",
            "DB$ Pump | ValidTgts$ Creature.YouCtrl | NumAtt$ 1 | KW$ Menace",
        ),
        "Drumline Pathfinder": trigger(
            "ChangesZone | Origin$ Any | Destination$ Battlefield | ValidCard$ Creature.YouCtrl+powerGE4",
            "Whenever a creature you control with power 4 or greater enters, up to one target creature can't block this turn.",
            cant_block,
        ),
        "Cistern Keeper": trigger(
            another + once,
            "Whenever another creature you control enters, up to one other target creature you control gets +0/+2 until end of turn. This ability triggers only once each turn.",
            "DB$ Pump | ValidTgts$ Creature.Other+YouCtrl | TargetMin$ 0 | TargetMax$ 1 | NumDef$ 2",
        ),
        "Tithe Assessor": [
            *trigger(
                "ChangesZone | Origin$ Battlefield | Destination$ Graveyard | ValidCard$ Creature.Other+YouCtrl"
                + once,
                "Whenever another creature you control dies, each opponent loses 1 life and you gain 1 life. This ability triggers only once each turn.",
                "DB$ LoseLife | Defined$ Opponent | LifeAmount$ 1 | SubAbility$ Gain",
            ),
            "SVar:Gain:DB$ GainLife | Defined$ You | LifeAmount$ 1",
        ],
        "Separator Engineer": trigger(
            "SpellCast | ValidActivatingPlayer$ You | ActivatorThisTurnCast$ EQ2",
            "Whenever you cast your second spell each turn, create a Spice token.",
            create,
        ),
        "Basin Reclaimer": [
            entry
            + " | TriggerDescription$ When CARDNAME enters, mill two cards. Then you may return a permanent card with mana value 2 or less from your graveyard to your hand.",
            "SVar:Arrive:DB$ Mill | NumCards$ 2 | SubAbility$ Recover",
            "SVar:Recover:DB$ ChangeZone | Origin$ Graveyard | Destination$ Hand | Hidden$ True | ChangeType$ Permanent.cmcLE2 | ChangeNum$ 1 | Optional$ True",
        ],
        "Ridge Ambusher": trigger(
            "AttackersDeclared | AttackingPlayer$ You | ValidAttackers$ Creature | ValidAttackersAmount$ GE2",
            "Whenever you attack with two or more creatures, up to one target creature with power 2 or less can't block this turn.",
            cant_block.replace("ValidTgts$ Creature", "ValidTgts$ Creature.powerLE2"),
        ),
    }
