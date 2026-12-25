"""Phase 3 rules text, type line, and Planeswalker loyalty synthesis."""

from __future__ import annotations

import numpy as np

from models.color_model import parse_color_key
from utils.feature_extraction_utils import parse_list_field

# Color-authentic creature subtypes
CREATURE_SUBTYPES_BY_COLOR: dict[str, list[str]] = {
    "W": ["Human Soldier", "Human Cleric", "Angel", "Human Knight", "Cat Warrior", "Bird Scout", "Spirit"],
    "U": ["Merfolk Wizard", "Human Wizard", "Bird", "Sphinx", "Faerie Rogue", "Drake", "Illusion"],
    "B": ["Zombie", "Vampire Warlock", "Human Assassin", "Skeleton Warrior", "Demon", "Bat", "Shade"],
    "R": ["Goblin Warrior", "Human Shaman", "Dragon", "Dwarf Berserker", "Elemental", "Lizard", "Phoenix"],
    "G": ["Elf Druid", "Beast", "Human Ranger", "Wolf", "Wurm", "Spider", "Treefolk"],
    "C": ["Construct", "Golem", "Thopter", "Myr", "Automaton", "Eldrazi Drone"],
}

PLANESWALKER_SUBTYPES_BY_COLOR: dict[str, list[str]] = {
    "W": ["Elspeth", "Ajani", "Gideon", "Basri"],
    "U": ["Jace", "Teferi", "Tamiyo", "Narset"],
    "B": ["Liliana", "Sorin", "Ashiok", "Vraska"],
    "R": ["Chandra", "Koth", "Sarkhan", "Rowan"],
    "G": ["Nissa", "Garruk", "Vivien", "Wrenn"],
    "C": ["Karn", "Ugin"],
}

COLOR_NAME_WORD: dict[str, str] = {
    "W": "white",
    "U": "blue",
    "B": "black",
    "R": "red",
    "G": "green",
    "C": "colorless",
}

TOKEN_BY_COLOR: dict[str, str] = {
    "W": "1/1 white Soldier creature token",
    "U": "1/1 blue Illusion creature token",
    "B": "2/2 black Zombie creature token",
    "R": "1/1 red Goblin creature token",
    "G": "1/1 green Saproling creature token",
    "C": "1/1 colorless Thopter artifact creature token with flying",
}

TRIGGER_ABILITIES = ("self_etb", "other_etb", "attack", "dies", "activated")
PAYLOAD_ABILITIES = (
    "creature_removal",
    "artifact_enchantment_removal",
    "graveyard_hate",
    "draw",
    "loot_rummage",
    "tokens",
    "counters",
    "ramp",
    "lifegain",
    "scry_surveil",
)


def _primary_color(colors: list[str] | str) -> str:
    c_list = parse_color_key(colors) if isinstance(colors, str) else list(colors)
    return c_list[0] if c_list else "C"


def _rarity_tier(rarity: str) -> int:
    return {"common": 0, "uncommon": 1, "rare": 2, "mythic": 3}.get(str(rarity).lower(), 0)


def synthesize_type_line(
    primary_type: str,
    type_tags: list[str] | None,
    colors: list[str] | str,
    rarity: str = "common",
    rng: np.random.Generator | None = None,
) -> tuple[str, str]:
    """
    Build a canonical MTG type line and return (type_line, subtype).

    Examples:
        ("Creature — Human Soldier", "Human Soldier")
        ("Legendary Artifact Creature — Construct", "Construct")
        ("Legendary Planeswalker — Jace", "Jace")
        ("Instant", "")
    """
    rng = rng if rng is not None else np.random.default_rng()
    tags = parse_list_field(type_tags)
    c_list = parse_color_key(colors) if isinstance(colors, str) else list(colors)
    lead_color = c_list[int(rng.integers(0, len(c_list)))] if c_list else "C"

    supertypes: list[str] = []
    card_types: list[str] = []
    subtypes: list[str] = []

    if "Legendary" in tags or primary_type == "Planeswalker":
        supertypes.append("Legendary")
    if "Snow" in tags:
        supertypes.append("Snow")

    # Preserve canonical MTG type order: Artifact / Enchantment before Creature
    for t in ("Artifact", "Enchantment"):
        if t == primary_type or t in tags:
            card_types.append(t)

    if primary_type not in card_types:
        card_types.append(primary_type)
    if "Creature" in tags and "Creature" not in card_types:
        card_types.append("Creature")

    # Add tag-driven subtypes (Aura, Equipment, Vehicle, Saga)
    for st in ("Aura", "Equipment", "Vehicle", "Saga"):
        if st in tags:
            subtypes.append(st)

    main_subtype = ""
    if "Creature" in card_types:
        if "Artifact" in card_types and not c_list:
            pool = CREATURE_SUBTYPES_BY_COLOR["C"]
        else:
            pool = CREATURE_SUBTYPES_BY_COLOR.get(lead_color, CREATURE_SUBTYPES_BY_COLOR["C"])
        main_subtype = str(pool[int(rng.integers(0, len(pool)))])
        subtypes.append(main_subtype)
    elif primary_type == "Planeswalker":
        pool = PLANESWALKER_SUBTYPES_BY_COLOR.get(lead_color, PLANESWALKER_SUBTYPES_BY_COLOR["C"])
        main_subtype = str(pool[int(rng.integers(0, len(pool)))])
        subtypes.append(main_subtype)

    lhs = " ".join(supertypes + card_types)
    if subtypes:
        return f"{lhs} — {' '.join(subtypes)}", main_subtype or subtypes[0]
    return lhs, ""


def _format_keyword_line(keywords: list[str], cmc: int, rarity: str) -> str:
    """Format evergreen keywords on line 1 in standard MTG capitalization."""
    if not keywords:
        return ""
    tier = _rarity_tier(rarity)
    ward_cost = max(1, min(3, 1 + (1 if cmc >= 5 else 0) + (1 if tier >= 2 and cmc >= 4 else 0)))
    formatted = []
    for idx, kw in enumerate(keywords):
        text = f"Ward {{{ward_cost}}}" if kw == "Ward" else kw
        formatted.append(text if idx == 0 else text.lower())
    return ", ".join(formatted)


def _payload_clause(
    ability: str,
    colors: list[str],
    cmc: int,
    rarity: str,
    rng: np.random.Generator,
) -> str:
    """Render an ability payload as an imperative verb phrase (no trailing period)."""
    lead = colors[0] if colors else "C"
    tier = _rarity_tier(rarity)
    c_set = set(colors)

    if ability == "draw":
        n_cards = 2 if (cmc >= 5 and tier >= 2) else 1
        return "draw a card" if n_cards == 1 else "draw two cards"

    if ability == "loot_rummage":
        if "R" in c_set and "U" not in c_set:
            if rng.random() < 0.5:
                return "you may discard a card. If you do, draw a card"
            return "exile the top card of your library. Until the end of your next turn, you may play that card"
        return "draw a card, then discard a card"

    if ability == "tokens":
        tok = TOKEN_BY_COLOR.get(lead, TOKEN_BY_COLOR["C"])
        if cmc >= 5 and tier >= 2:
            return f"create two {tok}s"
        return f"create a {tok}"

    if ability == "counters":
        n = 2 if (cmc >= 5 and tier >= 2) else 1
        if n == 1:
            return "put a +1/+1 counter on this creature"
        return "put two +1/+1 counters on this creature"

    if ability == "lifegain":
        amt = 2 if cmc <= 3 else (3 if cmc <= 5 else 4)
        return f"you gain {amt} life"

    if ability == "scry_surveil":
        n = 2 if (cmc >= 4 or tier >= 2) else 1
        verb = "surveil" if ("B" in c_set or ("U" in c_set and rng.random() < 0.45)) else "scry"
        return f"{verb} {n}"

    if ability == "ramp":
        if cmc >= 3 and "G" in c_set and rng.random() < 0.55:
            return "search your library for a basic land card, put it onto the battlefield tapped, then shuffle"
        if len(colors) == 1:
            return f"add {{{lead}}}"
        return "add one mana of any color"

    if ability == "creature_removal":
        dmg = max(2, min(5, cmc - 1 if cmc >= 3 else 2))
        if "R" in c_set:
            return f"this creature deals {dmg} damage to target creature an opponent controls"
        if "G" in c_set:
            return "this creature fights up to one target creature you don't control"
        if "B" in c_set:
            if cmc <= 3 and tier == 0:
                return "target creature an opponent controls gets -2/-2 until end of turn"
            return "destroy target creature an opponent controls"
        if "W" in c_set:
            return "exile target tapped creature an opponent controls"
        return "destroy target creature an opponent controls"

    if ability == "artifact_enchantment_removal":
        if "R" in c_set and "W" not in c_set and "G" not in c_set:
            return "destroy target artifact"
        return "destroy target artifact or enchantment"

    if ability == "graveyard_hate":
        return "exile up to two target cards from a graveyard"

    return "scry 1"


def _default_trigger_effect(colors: list[str], cmc: int, rarity: str) -> str:
    """Fallback effect when a trigger ability is sampled without a paired payload tag."""
    lead = colors[0] if colors else "C"
    tier = _rarity_tier(rarity)
    if lead == "W":
        return "tap target creature an opponent controls"
    if lead == "U":
        return "tap target creature an opponent controls and put a stun counter on it"
    if lead == "B":
        loss = 2 if (cmc >= 4 or tier >= 2) else 1
        return f"each opponent loses {loss} life"
    if lead == "R":
        dmg = 2 if (cmc >= 4 or tier >= 2) else 1
        return f"this creature deals {dmg} damage to each opponent"
    if lead == "G":
        pump = 2 if cmc >= 4 else 1
        return f"target creature you control gets +{pump}/+{pump} until end of turn"
    return "untap another target artifact you control"


def _capitalize_clause(clause: str) -> str:
    if not clause:
        return ""
    return clause[0].upper() + clause[1:]


def _wrap_trigger(trigger: str, effect: str, colors: list[str], cmc: int) -> str:
    lead = colors[0] if colors else "C"
    if trigger == "self_etb":
        return f"When this creature enters, {effect}."
    if trigger == "other_etb":
        return f"Whenever another creature enters under your control, {effect}."
    if trigger == "attack":
        return f"Whenever this creature attacks, {effect}."
    if trigger == "dies":
        return f"When this creature dies, {effect}."
    if trigger == "activated":
        # Choose a clean mana+tap or tap activation cost
        if effect.startswith("add "):
            return f"{{T}}: {_capitalize_clause(effect)}."
        act_generic = max(1, min(3, cmc // 2))
        cost = f"{{{act_generic}}}{{{lead}}}, {{T}}" if lead != "C" else f"{{{act_generic + 1}}}, {{T}}"
        return f"{cost}: {_capitalize_clause(effect)}."
    return f"{_capitalize_clause(effect)}."


def _synthesize_creature_text(
    colors: list[str],
    cmc: int,
    rarity: str,
    keywords: list[str],
    abilities: list[str],
    rng: np.random.Generator,
) -> str:
    lines: list[str] = []
    kw_line = _format_keyword_line(keywords, cmc=cmc, rarity=rarity)
    if kw_line:
        lines.append(kw_line)

    triggers = [a for a in TRIGGER_ABILITIES if a in abilities]
    payloads = [a for a in PAYLOAD_ABILITIES if a in abilities]

    # Pair each sampled trigger with a sampled payload when available
    paired_idx = 0
    for trig in triggers:
        if paired_idx < len(payloads):
            eff = _payload_clause(payloads[paired_idx], colors, cmc, rarity, rng)
            paired_idx += 1
        else:
            eff = _default_trigger_effect(colors, cmc, rarity)
        lines.append(_wrap_trigger(trig, eff, colors, cmc))

    # Render any remaining unpaired payloads cleanly as standalone abilities
    for pay in payloads[paired_idx:]:
        eff = _payload_clause(pay, colors, cmc, rarity, rng)
        if pay == "ramp" and eff.startswith("add "):
            lines.append(f"{{T}}: {_capitalize_clause(eff)}.")
        elif pay in ("creature_removal", "artifact_enchantment_removal", "graveyard_hate", "tokens", "ramp"):
            lines.append(f"When this creature enters, {eff}.")
        else:
            lines.append(f"At the beginning of your upkeep, {eff}.")

    return "\n".join(lines)


def _synthesize_spell_text(
    primary_type: str,
    colors: list[str],
    cmc: int,
    rarity: str,
    rng: np.random.Generator,
) -> str:
    lead = colors[0] if colors else "C"
    tier = _rarity_tier(rarity)
    is_instant = primary_type == "Instant"

    if lead == "W":
        opts = [
            f"Exile target creature with mana value {max(2, cmc + 1)} or less.",
            f"Target creature gets +{max(2, cmc)}/+{max(2, cmc)} and gains lifelink until end of turn.",
            f"Create {max(1, min(3, cmc // 2 + 1))} 1/1 white Soldier creature token"
            + ("s." if max(1, min(3, cmc // 2 + 1)) > 1 else "."),
            "Destroy target artifact or enchantment. You gain 2 life.",
        ]
    elif lead == "U":
        opts = [
            "Counter target spell unless its controller pays {2}." if is_instant and cmc <= 3 else "Draw two cards, then discard a card.",
            f"Return target nonland permanent to its owner's hand. Scry {1 + (1 if tier >= 1 else 0)}.",
            f"Draw {max(1, min(3, (cmc + 1) // 2))} cards." if cmc >= 3 else "Draw a card. Scry 2.",
            "Tap up to two target creatures. Put a stun counter on each of them.",
        ]
    elif lead == "B":
        opts = [
            "Destroy target creature." if cmc >= 3 else "Target creature gets -3/-3 until end of turn.",
            f"Target opponent discards {2 if cmc >= 3 else 1} card{'s' if cmc >= 3 else ''} and loses 2 life.",
            "Return target creature card from your graveyard to your hand. You lose 1 life.",
            f"Each opponent sacrifices a creature. You gain {max(2, cmc)} life.",
        ]
    elif lead == "R":
        dmg = max(2, min(6, cmc + 1))
        opts = [
            f"This spell deals {dmg} damage to target creature or planeswalker.",
            f"This spell deals {max(2, dmg - 1)} damage to any target. Scry 1.",
            "Exile the top two cards of your library. Until the end of your next turn, you may play those cards.",
            f"Creatures you control get +{1 + (1 if cmc >= 4 else 0)}/+0 and gain haste until end of turn.",
        ]
    elif lead == "G":
        opts = [
            f"Target creature you control gets +{max(2, cmc + 1)}/+{max(2, cmc + 1)} and gains trample until end of turn.",
            "Target creature you control fights target creature you don't control.",
            "Search your library for up to two basic land cards, put one onto the battlefield tapped and the other into your hand, then shuffle."
            if cmc >= 3
            else "Search your library for a basic land card, put it onto the battlefield tapped, then shuffle.",
            "Destroy target artifact, enchantment, or creature with flying.",
        ]
    else:
        opts = [
            f"Exile target nonland permanent with mana value {max(2, cmc)} or less.",
            "Scry 2, then draw a card.",
        ]

    return str(opts[int(rng.integers(0, len(opts)))])


def _synthesize_enchantment_text(
    colors: list[str],
    type_tags: list[str],
    cmc: int,
    rarity: str,
    rng: np.random.Generator,
) -> str:
    lead = colors[0] if colors else "C"
    tier = _rarity_tier(rarity)

    if "Aura" in type_tags:
        aura_by_color = {
            "W": "Enchant creature\nEnchanted creature gets +1/+2 and has vigilance.",
            "U": "Enchant creature\nEnchanted creature loses all abilities and can't attack or block.",
            "B": "Enchant creature\nEnchanted creature gets -2/-2.",
            "R": "Enchant creature\nEnchanted creature gets +2/+0 and has first strike.",
            "G": "Enchant creature\nEnchanted creature gets +2/+2 and has trample.",
            "C": "Enchant creature\nEnchanted creature gets +1/+1.",
        }
        return aura_by_color.get(lead, aura_by_color["C"])

    opts_by_color = {
        "W": [
            "Creatures you control get +1/+1.",
            "When this enchantment enters, exile target nonland permanent an opponent controls until this enchantment leaves the battlefield.",
        ],
        "U": [
            "Whenever you cast a noncreature spell, scry 1.",
            "At the beginning of your upkeep, draw a card, then discard a card.",
        ],
        "B": [
            "Whenever a creature you control dies, each opponent loses 1 life and you gain 1 life.",
            f"At the beginning of your upkeep, you draw a card and you lose {1 if tier >= 2 else 2} life.",
        ],
        "R": [
            "Whenever a creature you control attacks, it gets +1/+0 until end of turn.",
            "Whenever you cast an instant or sorcery spell, this enchantment deals 1 damage to each opponent.",
        ],
        "G": [
            "Whenever a creature with power 4 or greater enters under your control, draw a card.",
            "At the beginning of combat on your turn, put a +1/+1 counter on target creature you control.",
        ],
        "C": [
            f"At the beginning of your upkeep, scry {1 + (1 if cmc >= 4 else 0)}.",
        ],
    }
    pool = opts_by_color.get(lead, opts_by_color["C"])
    return str(pool[int(rng.integers(0, len(pool)))])


def _synthesize_artifact_text(
    colors: list[str],
    type_tags: list[str],
    cmc: int,
    rarity: str,
    rng: np.random.Generator,
) -> str:
    lead = colors[0] if colors else "C"
    if "Equipment" in type_tags:
        eq_cost = max(1, min(3, cmc))
        return f"Equipped creature gets +2/+1.\nEquip {{{eq_cost}}}"
    if "Vehicle" in type_tags:
        crew = max(1, min(4, cmc - 1 if cmc >= 2 else 1))
        return f"Trample\nCrew {crew}"

    opts = [
        "{T}: Add one mana of any color." if not colors else f"{{T}}: Add {{{lead}}}.",
        f"{{{max(1, min(3, cmc))}}}, {{T}}: Scry 1, then draw a card.",
        "When this artifact enters, draw a card.\n{2}, {T}, Sacrifice this artifact: You gain 3 life.",
    ]
    return str(opts[int(rng.integers(0, len(opts)))])


def _synthesize_land_text(colors: list[str], rarity: str, rng: np.random.Generator) -> str:
    tier = _rarity_tier(rarity)
    c_list = list(colors)
    if len(c_list) >= 2:
        mana_opts = " or ".join(f"{{{c}}}" for c in c_list[:2])
        if tier >= 2:
            return f"This land enters tapped unless you control two or fewer other lands.\n{{T}}: Add {mana_opts}."
        return f"This land enters tapped.\n{{T}}: Add {mana_opts}."
    if len(c_list) == 1:
        c = c_list[0]
        return f"{{T}}: Add {{{c}}}.\n{{3}}{{{c}}}, {{T}}: Scry 1."
    opts = [
        "{T}: Add {C}.\n{1}, {T}: Add one mana of any color.",
        "{T}: Add {C}.\n{2}, {T}, Sacrifice this land: Draw a card.",
    ]
    return str(opts[int(rng.integers(0, len(opts)))])


def _synthesize_planeswalker_text_and_loyalty(
    colors: list[str],
    cmc: int,
    rarity: str,
    rng: np.random.Generator,
) -> tuple[str, int]:
    lead = colors[0] if colors else "C"
    loyalty = max(3, min(6, cmc))

    plus_by_color = {
        "W": "+1: Create a 1/1 white Soldier creature token.",
        "U": "+1: Draw a card, then discard a card.",
        "B": "+1: Each opponent loses 1 life and you gain 1 life.",
        "R": "+1: Exile the top card of your library. You may play it this turn.",
        "G": "+1: Put a +1/+1 counter on up to one target creature.",
        "C": "+1: Scry 2.",
    }
    minus_by_color = {
        "W": "−2: Exile target tapped creature.",
        "U": "−2: Return target creature to its owner's hand.",
        "B": "−2: Target creature gets -3/-3 until end of turn.",
        "R": "−2: This planeswalker deals 3 damage to any target.",
        "G": "−2: Search your library for a basic land card, put it onto the battlefield tapped, then shuffle.",
        "C": "−2: Destroy target artifact or enchantment.",
    }
    ult_by_color = {
        "W": "−6: Creatures you control get +2/+2 and gain flying until end of turn.",
        "U": "−6: Draw three cards. You have no maximum hand size for the rest of the game.",
        "B": "−6: Return up to two target creature cards from your graveyard to the battlefield.",
        "R": "−6: This planeswalker deals 5 damage to each opponent and each creature they control.",
        "G": "−6: Search your library for a creature card, put it onto the battlefield, then shuffle.",
        "C": "−6: Exile up to two target nonland permanents.",
    }
    lines = [
        plus_by_color.get(lead, plus_by_color["C"]),
        minus_by_color.get(lead, minus_by_color["C"]),
    ]
    if _rarity_tier(rarity) >= 2:
        lines.append(ult_by_color.get(lead, ult_by_color["C"]))
    return "\n".join(lines), loyalty


def synthesize_card_rules(
    primary_type: str,
    type_tags: list[str] | None,
    colors: list[str] | str,
    cmc: int,
    rarity: str,
    keywords: list[str] | None = None,
    abilities: list[str] | None = None,
    rng: np.random.Generator | None = None,
) -> dict:
    """
    Synthesize complete Phase 3 card text fields:
        {type_line, subtype, oracle_text, loyalty}
    """
    rng = rng if rng is not None else np.random.default_rng()
    tags = parse_list_field(type_tags)
    c_list = parse_color_key(colors) if isinstance(colors, str) else list(colors)
    kw_list = parse_list_field(keywords)
    ab_list = parse_list_field(abilities)

    type_line, subtype = synthesize_type_line(
        primary_type=primary_type,
        type_tags=tags,
        colors=c_list,
        rarity=rarity,
        rng=rng,
    )

    is_creature = primary_type == "Creature" or "Creature" in tags
    loyalty: int | None = None

    if primary_type == "Land" or "Land" in tags:
        oracle_text = _synthesize_land_text(c_list, rarity=rarity, rng=rng)
    elif is_creature:
        oracle_text = _synthesize_creature_text(
            colors=c_list,
            cmc=cmc,
            rarity=rarity,
            keywords=kw_list,
            abilities=ab_list,
            rng=rng,
        )
    elif primary_type in ("Instant", "Sorcery"):
        oracle_text = _synthesize_spell_text(primary_type, c_list, cmc=cmc, rarity=rarity, rng=rng)
    elif primary_type == "Enchantment":
        oracle_text = _synthesize_enchantment_text(c_list, tags, cmc=cmc, rarity=rarity, rng=rng)
    elif primary_type == "Artifact":
        oracle_text = _synthesize_artifact_text(c_list, tags, cmc=cmc, rarity=rarity, rng=rng)
    elif primary_type == "Planeswalker":
        oracle_text, loyalty = _synthesize_planeswalker_text_and_loyalty(c_list, cmc=cmc, rarity=rarity, rng=rng)
    else:
        oracle_text = ""

    return {
        "type_line": type_line,
        "subtype": subtype,
        "oracle_text": oracle_text,
        "loyalty": loyalty,
    }
