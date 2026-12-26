"""Phase 3 rules text, type line, and Planeswalker loyalty synthesis."""

from __future__ import annotations

import numpy as np

from models.color_model import parse_color_key
from models.mana_cost_model import (
    CANONICAL_THREE_COLOR_ORDER,
    CANONICAL_TWO_COLOR_ORDER,
)
from models.mechanics import Activation, Effect, Mechanic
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

TOKEN_SINGULAR_BY_COLOR: dict[str, str] = {
    "W": "1/1 white Soldier creature token",
    "U": "1/1 blue Illusion creature token",
    "B": "2/2 black Zombie creature token",
    "R": "1/1 red Goblin creature token",
    "G": "1/1 green Saproling creature token",
    "C": "1/1 colorless Thopter artifact creature token with flying",
}

TOKEN_PLURAL_BY_COLOR: dict[str, str] = {
    "W": "1/1 white Soldier creature tokens",
    "U": "1/1 blue Illusion creature tokens",
    "B": "2/2 black Zombie creature tokens",
    "R": "1/1 red Goblin creature tokens",
    "G": "1/1 green Saproling creature tokens",
    "C": "1/1 colorless Thopter artifact creature tokens with flying",
}

_TWO_COLOR_PAIRS: list[tuple[str, str]] = list(CANONICAL_TWO_COLOR_ORDER.values())
_THREE_COLOR_TRIPLES: list[tuple[str, str, str]] = list(CANONICAL_THREE_COLOR_ORDER.values())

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

_NUMBER_WORDS: dict[int, str] = {
    1: "a",
    2: "two",
    3: "three",
    4: "four",
    5: "five",
    6: "six",
}


def _number_word(n: int) -> str:
    return _NUMBER_WORDS.get(int(n), str(int(n)))


def _create_token_phrase(color: str, count: int) -> str:
    if count <= 1:
        tok = TOKEN_SINGULAR_BY_COLOR.get(color, TOKEN_SINGULAR_BY_COLOR["C"])
        return f"create a {tok}"
    tok = TOKEN_PLURAL_BY_COLOR.get(color, TOKEN_PLURAL_BY_COLOR["C"])
    return f"create {_number_word(count)} {tok}"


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

    Preserves all structural card-type tags (including Artifact, Enchantment,
    Land, and Creature) in official MTG type order:
        ("Creature — Human Soldier", "Human Soldier")
        ("Legendary Artifact Creature — Construct", "Construct")
        ("Artifact Land", "")
        ("Enchantment Land", "")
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

    # Preserve canonical MTG type order: Artifact / Enchantment / Land before Creature
    needs_artifact = primary_type == "Artifact" or "Artifact" in tags or "Equipment" in tags or "Vehicle" in tags
    needs_enchantment = primary_type == "Enchantment" or "Enchantment" in tags or "Aura" in tags or "Saga" in tags
    needs_land = primary_type == "Land" or "Land" in tags
    if needs_artifact:
        card_types.append("Artifact")
    if needs_enchantment:
        card_types.append("Enchantment")
    if needs_land:
        card_types.append("Land")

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
    trigger: str | None = None,
) -> str:
    """Render an ability payload as a trigger-aware imperative verb phrase (no trailing period)."""
    lead = colors[0] if colors else "C"
    tier = _rarity_tier(rarity)
    c_set = set(colors)
    is_repeatable = trigger in ("other_etb", "attack", "activated")

    if ability == "loot_rummage":
        if "R" in c_set and "U" not in c_set:
            if rng.random() < 0.5:
                return "you may discard a card. If you do, draw a card"
            return "exile the top card of your library. Until the end of your next turn, you may play that card"
        return "draw a card, then discard a card"

    if ability == "tokens":
        count = 2 if (cmc >= 5 and tier >= 2 and not is_repeatable) else 1
        return _create_token_phrase(lead, count)

    if ability == "counters":
        n = 2 if (cmc >= 5 and tier >= 2 and not is_repeatable) else 1
        # Dead creatures cannot receive +1/+1 counters on themselves (H1)
        target = "target creature you control" if trigger == "dies" else "this creature"
        if n == 1:
            return f"put a +1/+1 counter on {target}"
        return f"put two +1/+1 counters on {target}"

    if ability == "lifegain":
        amt = 1 if is_repeatable and cmc <= 3 else (2 if cmc <= 3 else (3 if cmc <= 5 else 4))
        return f"you gain {amt} life"

    if ability == "scry_surveil":
        n = 2 if ((cmc >= 4 or tier >= 2) and not is_repeatable) else 1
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
            # A dying creature cannot fight; use Green's anti-air removal on death triggers (H1)
            if trigger == "dies":
                return "destroy target creature with flying"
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


def _activation_mana(colors: list[str], cmc: int) -> str:
    lead = colors[0] if colors else "C"
    generic = max(1, min(3, cmc // 2))
    return f"{{{generic}}}{{{lead}}}" if lead != "C" else f"{{{generic + 1}}}"


def creature_draw(trigger: str, colors: list[str], cmc: int, rarity: str) -> Mechanic:
    """Generate structure before text, preserving the existing design choices."""
    if trigger not in TRIGGER_ABILITIES:
        raise ValueError("Unsupported creature draw trigger")
    single = trigger in ("self_etb", "dies")
    count = 2 if single and cmc >= 5 and _rarity_tier(rarity) >= 2 else 1
    effects = (Effect("draw", count),)
    if "B" in colors and "U" not in colors:
        effects += (Effect("lose_life", count),)
    cap = trigger in ("attack", "other_etb") and (set(colors) == {"W"} or cmc <= 2)
    cost = Activation(_activation_mana(colors, cmc), tap=True) if trigger == "activated" else None
    return Mechanic(trigger, effects, cost=cost, once_per_turn=cap)


def _wrap_trigger(
    trigger: str,
    effect: str,
    colors: list[str],
    cmc: int,
    payload: str | None = None,
) -> str:
    if trigger == "self_etb":
        return f"When this creature enters, {effect}."
    if trigger == "other_etb":
        # Prevent mandatory infinite token loops (C1)
        if payload == "tokens" or "token" in effect.lower():
            return f"Whenever another nontoken creature enters under your control, {effect}."
        return f"Whenever another creature enters under your control, {effect}."
    if trigger == "attack":
        return f"Whenever this creature attacks, {effect}."
    if trigger == "dies":
        return f"When this creature dies, {effect}."
    if trigger == "activated":
        if effect.startswith("add "):
            return f"{{T}}: {_capitalize_clause(effect)}."
        return f"{_activation_mana(colors, cmc)}, {{T}}: {_capitalize_clause(effect)}."
    return f"{_capitalize_clause(effect)}."


def _synthesize_creature_text(
    colors: list[str],
    cmc: int,
    rarity: str,
    keywords: list[str],
    abilities: list[str],
    type_tags: list[str],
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
            pay = payloads[paired_idx]
            paired_idx += 1
            if pay == "draw":
                lines.append(creature_draw(trig, colors, cmc, rarity).render())
                continue
            eff = _payload_clause(pay, colors, cmc, rarity, rng, trigger=trig)
        else:
            pay = None
            eff = _default_trigger_effect(colors, cmc, rarity)
        lines.append(_wrap_trigger(trig, eff, colors, cmc, payload=pay))

    # Render remaining unpaired payloads as bounded one-shot ETB abilities (never unbudgeted free upkeep draw, H4)
    for pay in payloads[paired_idx:]:
        if pay == "draw":
            lines.append(creature_draw("self_etb", colors, cmc, rarity).render())
            continue
        eff = _payload_clause(pay, colors, cmc, rarity, rng, trigger="self_etb")
        if pay == "ramp" and eff.startswith("add "):
            lines.append(f"{{T}}: {_capitalize_clause(eff)}.")
        else:
            lines.append(f"When this creature enters, {eff}.")

    # Equipment creatures cannot attach via plain Equip (MTG CR 301.5c); emit Reconfigure instead (M5)
    if "Equipment" in type_tags:
        eq_cost = max(1, min(4, cmc))
        lines.append(f"Equipped creature gets +2/+1.\nReconfigure {{{eq_cost}}}")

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
        tok_n = max(1, min(3, cmc // 2 + 1))
        opts = [
            f"Exile target creature with mana value {max(2, cmc + 1)} or less.",
            f"Target creature gets +{max(2, cmc)}/+{max(2, cmc)} and gains lifelink until end of turn.",
            f"{_capitalize_clause(_create_token_phrase('W', tok_n))}.",
            "Destroy target artifact or enchantment. You gain 2 life.",
        ]
    elif lead == "U":
        draw_n = max(2, min(3, (cmc + 1) // 2))
        opts = [
            "Counter target spell unless its controller pays {2}." if is_instant and cmc <= 3 else "Draw two cards, then discard a card.",
            f"Return target nonland permanent to its owner's hand. Scry {1 + (1 if tier >= 1 else 0)}.",
            Mechanic("spell", (Effect("draw", draw_n),) if cmc >= 3 else (Effect("draw"), Effect("scry", 2))).render(),
            "Tap up to two target creatures. Put a stun counter on each of them.",
        ]
    elif lead == "B":
        disc_phrase = "two cards" if cmc >= 3 else "a card"
        opts = [
            "Destroy target creature." if cmc >= 3 else "Target creature gets -3/-3 until end of turn.",
            f"Target opponent discards {disc_phrase} and loses 2 life.",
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
        # Colorless spells: gate exile removal behind high CMC (>= 5) to respect color pie & balance (H4)
        if cmc >= 5:
            opts = [
                "Exile target nonland permanent.",
                "Scry 2, then draw two cards.",
                "Each opponent sacrifices a nonland permanent. Scry 2.",
            ]
        elif cmc >= 3:
            opts = [
                "Scry 2, then draw a card.",
                "This spell deals 2 damage to target creature. Exile that creature if it would die this turn.",
                "Target creature gets +3/+3 and gains trample until end of turn.",
            ]
        else:
            opts = [
                "Tap target artifact or creature. Scry 1.",
                "Target creature gets +2/+1 until end of turn. Scry 1.",
                "Exile up to two target cards from a graveyard. Draw a card.",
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

    if "Saga" in type_tags:
        saga_by_color = {
            "W": "I — Create a 1/1 white Soldier creature token.\nII — Put a +1/+1 counter on target creature you control.\nIII — Creatures you control get +1/+1 and gain vigilance until end of turn.",
            "U": "I — Scry 2.\nII — Tap target creature an opponent controls and put a stun counter on it.\nIII — Draw two cards.",
            "B": "I — Target opponent discards a card.\nII — Target creature an opponent controls gets -2/-2 until end of turn.\nIII — Return target creature card from your graveyard to your hand.",
            "R": "I — This Saga deals 2 damage to target creature.\nII — Exile the top card of your library. Until the end of your next turn, you may play it.\nIII — Creatures you control get +2/+0 and gain haste until end of turn.",
            "G": "I — Search your library for a basic land card, put it onto the battlefield tapped, then shuffle.\nII — Put a +1/+1 counter on target creature you control.\nIII — Create a 3/3 green Beast creature token.",
            "C": "I — Scry 2.\nII — Create a 1/1 colorless Thopter artifact creature token with flying.\nIII — Draw a card.",
        }
        return saga_by_color.get(lead, saga_by_color["C"])

    opts_by_color = {
        "W": [
            "Creatures you control get +1/+1."
            if cmc >= 3
            else "When this enchantment enters, scry 2 and you gain 2 life.",
            "When this enchantment enters, exile target nonland permanent an opponent controls until this enchantment leaves the battlefield."
            if cmc >= 3
            else "When this enchantment enters, tap target creature an opponent controls and put a stun counter on it.",
            "Whenever a creature enters under your control, you gain 1 life.",
            "At the beginning of combat on your turn, target creature you control gains vigilance until end of turn.",
            "Whenever one or more creatures attack you, create a 1/1 white Soldier creature token.",
        ],
        "U": [
            "Whenever you cast a noncreature spell, scry 1.",
            "At the beginning of your upkeep, draw a card, then discard a card.",
            "Whenever a creature you control deals combat damage to a player, scry 1.",
            "When this enchantment enters, tap target creature an opponent controls and put two stun counters on it.",
            "Noncreature spells you cast cost {1} less to cast.",
        ],
        "B": [
            "Whenever a creature you control dies, each opponent loses 1 life and you gain 1 life.",
            f"At the beginning of your upkeep, you draw a card and you lose {1 if tier >= 2 else 2} life.",
            "When this enchantment enters, each opponent discards a card.",
            "Whenever a creature an opponent controls dies, surveil 1.",
            "{2}{B}, Sacrifice a creature: Draw a card and you lose 1 life.",
        ],
        "R": [
            "Whenever a creature you control attacks, it gets +1/+0 until end of turn.",
            "Whenever you cast an instant or sorcery spell, this enchantment deals 1 damage to each opponent.",
            "Creatures you control have haste.",
            "At the beginning of your upkeep, exile the top card of your library. You may play it this turn.",
            "When this enchantment enters, create two 1/1 red Goblin creature tokens.",
        ],
        "G": [
            "Whenever a creature with power 4 or greater enters under your control, draw a card.",
            "At the beginning of combat on your turn, put a +1/+1 counter on target creature you control.",
            "Whenever a land enters under your control, you gain 2 life.",
            "Creatures you control with +1/+1 counters on them have trample.",
            "When this enchantment enters, search your library for a basic land card, put it onto the battlefield tapped, then shuffle.",
        ],
        "C": [
            f"At the beginning of your upkeep, scry {1 + (1 if cmc >= 4 else 0)}.",
            "Colorless spells you cast cost {1} less to cast.",
            "When this enchantment enters, create a 1/1 colorless Thopter artifact creature token with flying.",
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

    # Strict balance tiers by CMC: never print a 0-mana unrestricted Mox (H4)
    if cmc == 0:
        opts = [
            "{T}, Sacrifice this artifact: Add one mana of any color.",
            "{1}, {T}, Sacrifice this artifact: Scry 1, then draw a card.",
            "{2}, {T}: Add one mana of any color.",
            "{1}, {T}: Target creature gets +1/+0 until end of turn.",
        ]
    elif cmc == 1:
        opts = [
            "{1}, {T}: Add one mana of any color.",
            "{2}, {T}, Sacrifice this artifact: Draw a card.",
            "{T}, Sacrifice this artifact: Exile up to two target cards from a graveyard. Draw a card.",
            "{1}, {T}: Scry 1.",
            "{2}, {T}: Tap target creature with power 2 or less.",
        ]
    elif cmc == 2:
        mana_line = f"{{T}}: Add {{{lead}}}." if colors else "{T}: Add {C}."
        opts = [
            mana_line,
            "{1}, {T}: Add one mana of any color.\n{2}, {T}, Sacrifice this artifact: Draw a card.",
            "When this artifact enters, scry 2.\n{2}, {T}, Sacrifice this artifact: You gain 3 life.",
            "{2}, {T}: Put a +1/+1 counter on target creature. Activate only as a sorcery.",
            "{3}, {T}: Scry 1, then draw a card.",
        ]
    else:
        mana_line = f"{{T}}: Add {{{lead}}}." if colors else "{T}: Add one mana of any color."
        opts = [
            f"{mana_line}\n{{3}}, {{T}}, Sacrifice this artifact: Draw a card.",
            f"{{{max(2, min(3, cmc - 1))}}}, {{T}}: Scry 1, then draw a card.",
            "When this artifact enters, draw a card.\n{2}, {T}, Sacrifice this artifact: You gain 3 life.",
            "{3}, {T}: Create a 1/1 colorless Thopter artifact creature token with flying.",
            "{2}, {T}: Target creature you control gets +2/+2 and gains trample until end of turn.",
            "When this artifact enters, create a Treasure token.\n{2}, {T}: Surveil 2.",
        ]
    return str(opts[int(rng.integers(0, len(opts)))])


def _synthesize_land_text(colors: list[str], rarity: str, rng: np.random.Generator) -> str:
    """
    Synthesize varied, Limited-playable land mana-production and utility rules text.
    Because lands are colorless permanents in MTG rules, mana-production colors are
    sampled empirically when `colors` is empty (M6).
    """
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

    # Sample an authentic land archetype: dual fixing, mono utility, tri-land (rare/mythic), or colorless utility
    roll = float(rng.random())
    if tier >= 2:
        # Rare / Mythic: dual fast/pain/check lands, tri-lands, or strong utility lands
        if roll < 0.60:
            c1, c2 = _TWO_COLOR_PAIRS[int(rng.integers(0, len(_TWO_COLOR_PAIRS)))]
            variant = int(rng.integers(0, 3))
            if variant == 0:
                return f"This land enters tapped unless you control two or fewer other lands.\n{{T}}: Add {{{c1}}} or {{{c2}}}."
            if variant == 1:
                return f"{{T}}: Add {{C}}.\n{{T}}: Add {{{c1}}} or {{{c2}}}. This land deals 1 damage to you."
            return f"This land enters tapped unless you pay 2 life.\n{{T}}: Add {{{c1}}} or {{{c2}}}."
        if roll < 0.80:
            c1, c2, c3 = _THREE_COLOR_TRIPLES[int(rng.integers(0, len(_THREE_COLOR_TRIPLES)))]
            return f"This land enters tapped.\n{{T}}: Add {{{c1}}}, {{{c2}}}, or {{{c3}}}."
        c = ("W", "U", "B", "R", "G")[int(rng.integers(0, 5))]
        utility_by_color = {
            "W": f"{{T}}: Add {{{c}}}.\n{{3}}{{{c}}}, {{T}}: Create a 1/1 white Soldier creature token.",
            "U": f"{{T}}: Add {{{c}}}.\n{{3}}{{{c}}}, {{T}}: Scry 2.",
            "B": f"{{T}}: Add {{{c}}}.\n{{3}}{{{c}}}, {{T}}: Target opponent loses 2 life and you gain 2 life.",
            "R": f"{{T}}: Add {{{c}}}.\n{{3}}{{{c}}}, {{T}}: Creatures you control get +1/+0 until end of turn.",
            "G": f"{{T}}: Add {{{c}}}.\n{{3}}{{{c}}}, {{T}}: Put a +1/+1 counter on target creature you control. Activate only as a sorcery.",
        }
        return utility_by_color[c]

    # Common / Uncommon: ~55% dual taplands, ~25% mono utility lands, ~20% colorless fixing/utility lands
    if roll < 0.55:
        c1, c2 = _TWO_COLOR_PAIRS[int(rng.integers(0, len(_TWO_COLOR_PAIRS)))]
        variant = int(rng.integers(0, 3))
        if variant == 0:
            return f"This land enters tapped.\nWhen this land enters, you gain 1 life.\n{{T}}: Add {{{c1}}} or {{{c2}}}."
        if variant == 1:
            return f"This land enters tapped.\nWhen this land enters, scry 1.\n{{T}}: Add {{{c1}}} or {{{c2}}}."
        return f"This land enters tapped.\n{{T}}: Add {{{c1}}} or {{{c2}}}.\n{{4}}, {{T}}, Sacrifice this land: Draw a card."

    if roll < 0.80:
        c = ("W", "U", "B", "R", "G")[int(rng.integers(0, 5))]
        variant = int(rng.integers(0, 2))
        if variant == 0:
            return f"This land enters tapped.\n{{T}}: Add {{{c}}}.\n{{3}}{{{c}}}, {{T}}, Sacrifice this land: Draw a card."
        return f"{{T}}: Add {{{c}}}.\n{{4}}{{{c}}}, {{T}}: Scry 1."

    colorless_opts = [
        "{T}: Add {C}.\n{1}, {T}: Add one mana of any color.",
        "{T}: Add {C}.\n{2}, {T}, Sacrifice this land: Draw a card.",
        "{T}, Sacrifice this land: Search your library for a basic land card, put it onto the battlefield tapped, then shuffle.",
        "{T}: Add {C}.\n{3}, {T}: Scry 1.",
    ]
    return str(colorless_opts[int(rng.integers(0, len(colorless_opts)))])


def _synthesize_planeswalker_text_and_loyalty(
    colors: list[str],
    cmc: int,
    rarity: str,
    rng: np.random.Generator,
) -> tuple[str, int]:
    lead = colors[0] if colors else "C"
    # Cap starting loyalty to 3..5 and scale ultimate cost strictly above loyalty (L1)
    loyalty = max(3, min(5, cmc))
    ult_cost = max(6, loyalty + 2)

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
        "W": f"−{ult_cost}: Creatures you control get +2/+2 and gain flying until end of turn.",
        "U": f"−{ult_cost}: Draw three cards. You have no maximum hand size for the rest of the game.",
        "B": f"−{ult_cost}: Return up to two target creature cards from your graveyard to the battlefield.",
        "R": f"−{ult_cost}: This planeswalker deals 5 damage to each opponent and each creature they control.",
        "G": f"−{ult_cost}: Search your library for a creature card, put it onto the battlefield, then shuffle.",
        "C": f"−{ult_cost}: Exile up to two target nonland permanents.",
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
            type_tags=tags,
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
