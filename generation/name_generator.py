"""Deterministic, color- and type-aware MTG card name generator."""

from __future__ import annotations

import numpy as np

from models.color_model import parse_color_key
from utils.feature_extraction_utils import parse_list_field

ADJECTIVES_BY_COLOR: dict[str, list[str]] = {
    "W": [
        "Dawn", "Sunlit", "Radiant", "Valiant", "Aegis", "Blessed", "Gilded", "Ivory",
        "Sanctified", "Vigilant", "Seraphic", "Steadfast", "Luminant", "Solemn", "Hallowed", "Silver",
    ],
    "U": [
        "Aether", "Tideborn", "Azure", "Mist", "Arcane", "Temporal", "Astral", "Crystalline",
        "Zephyr", "Glimmering", "Sunken", "Rift", "Frost", "Mirage", "Celestial", "Luminous",
    ],
    "B": [
        "Dread", "Grim", "Blighted", "Night", "Obsidian", "Hollow", "Ashen", "Cursed",
        "Gloom", "Wretched", "Dusk", "Shadow", "Bitter", "Grave", "Sable", "Fell",
    ],
    "R": [
        "Ember", "Cinder", "Blazing", "Storm", "Furious", "Scorched", "Molten", "Reckless",
        "Spark", "Crimson", "Roaring", "Pyre", "Volcanic", "Wild", "Searing", "Ironclad",
    ],
    "G": [
        "Verdant", "Briar", "Wildwood", "Moss", "Primal", "Thorn", "Canopy", "Elder",
        "Timber", "Feral", "Grove", "Untamed", "Rootbound", "Bramble", "Emerald", "Stalwart",
    ],
    "C": [
        "Clockwork", "Runed", "Brass", "Aetherforged", "Obsidian", "Ancient", "Relic", "Wrought",
        "Steel", "Monolithic", "Etched", "Chromatic", "Forged", "Gilded", "Shattered", "Arcane",
    ],
}

CREATURE_ROLES_BY_COLOR: dict[str, list[str]] = {
    "W": ["Vanguard", "Sentinel", "Paladin", "Warden", "Archon", "Crusader", "Exemplar", "Protector", "Herald", "Marshal"],
    "U": ["Seer", "Invoker", "Archivist", "Voyager", "Savant", "Adept", "Oracle", "Weaver", "Scholar", "Corsair"],
    "B": ["Reaper", "Stalker", "Cutthroat", "Necromancer", "Harbinger", "Scourge", "Acolyte", "Lurker", "Fiend", "Dredger"],
    "R": ["Raider", "Pyromancer", "Berserker", "Vandal", "Outrider", "Striker", "Bruiser", "Igniter", "Marauder", "Brawler"],
    "G": ["Tracker", "Behemoth", "Stalker", "Wayfarer", "Forager", "Guardian", "Warden", "Colossus", "Pathfinder", "Prowler"],
    "C": ["Automaton", "Sentinel", "Colossus", "Juggernaut", "Caretaker", "Drone", "Golem", "Warden", "Surveyor", "Walker"],
}

LEGENDARY_PROPER_NAMES: dict[str, list[str]] = {
    "W": ["Aurelia", "Cassian", "Elowen", "Thalia", "Valen", "Sera", "Gideon", "Lyra", "Odrin", "Halia"],
    "U": ["Orvar", "Veyran", "Nadia", "Kiora", "Talrand", "Caelum", "Zephira", "Mirelle", "Darian", "Isolde"],
    "B": ["Malakir", "Vespera", "Kaelen", "Drana", "Soren", "Nyxia", "Morvath", "Lilith", "Teysa", "Corvus"],
    "R": ["Krenko", "Torbran", "Ignis", "Ral", "Valki", "Zada", "Kael", "Bryn", "Pyra", "Drakus"],
    "G": ["Yisan", "Freyalise", "Tovolar", "Sylva", "Bram", "Oakhart", "Nylea", "Kolvori", "Thrun", "Alder"],
    "C": ["Karn", "Traxos", "Ugin", "Hope", "Solon", "Vexis", "Orbis", "Kaldra"],
}

LEGENDARY_EPITHETS_BY_COLOR: dict[str, list[str]] = {
    "W": ["Shield of the Dawn", "Light's Arbiter", "the Unyielding", "Keeper of Oaths", "Voice of Valor"],
    "U": ["Master of Tides", "the Riftwalker", "Keeper of Secrets", "Mindsculptor", "Archmage of Mist"],
    "B": ["Lord of Ashes", "the Soulreaver", "Voice of Dread", "Duskbringer", "Covenant Breaker"],
    "R": ["Flame of the Crag", "the Stormcaller", "Warchief of Embers", "Fury Unbound", "Sparkforged"],
    "G": ["Heart of the Wilds", "the Rootwarden", "Packleader", "Voice of the Canopy", "Fang of the Glade"],
    "C": ["the Eternal Engine", "Architect of Relics", "the Unbound", "Scion of Iron"],
}

SPELL_VERBS_BY_COLOR: dict[str, list[str]] = {
    "W": ["Sanctify", "Banish", "Bolster", "Rally", "Shield", "Purify", "Smite", "Defend", "Bless", "Rebuke"],
    "U": ["Unwind", "Disperse", "Glimpse", "Chart", "Shatter", "Negate", "Fathom", "Delve", "Stall", "Warp"],
    "B": ["Sever", "Wither", "Claim", "Drain", "Siphon", "Blight", "Unmake", "Rend", "Consume", "Doom"],
    "R": ["Ignite", "Scorch", "Shatter", "Unleash", "Kindle", "Cleave", "Erupt", "Blast", "Raze", "Surge"],
    "G": ["Awaken", "Nourish", "Overrun", "Reclaim", "Hunt", "Flourish", "Trample", "Cultivate", "Rouse", "Tangle"],
    "C": ["Unravel", "Scour", "Channel", "Sever", "Reforge", "Disrupt"],
}

SPELL_NOUNS_BY_COLOR: dict[str, list[str]] = {
    "W": ["Resolve", "Judgment", "Vigil", "Dawn", "Vanguard", "Grace", "Oath", "Sanctuary", "Banner", "Triumph"],
    "U": ["Current", "Tide", "Insight", "Aether", "Rift", "Vortex", "Tempest", "Memory", "Cipher", "Horizon"],
    "B": ["Pact", "Shadow", "Toll", "Whisper", "Grasp", "Agony", "Ruin", "Curse", "Edict", "Blight"],
    "R": ["Bolt", "Fury", "Flame", "Tempest", "Spark", "Inferno", "Barrage", "Cinder", "Wrath", "Surge"],
    "G": ["Growth", "Might", "Wilds", "Canopy", "Hunt", "Bounty", "Roots", "Instinct", "Stampede", "Vigor"],
    "C": ["Void", "Echo", "Relic", "Pulse", "Rift", "Matrix"],
}

ENCHANTMENT_NOUNS_BY_COLOR: dict[str, list[str]] = {
    "W": ["Vigil", "Oath", "Sanctuary", "Blessing", "Decree", "Ward", "Litany", "Ascension"],
    "U": ["Study", "Tide", "Reflection", "Leyline", "Current", "Veil", "Confluence", "Vigil"],
    "B": ["Pact", "Curse", "Tribute", "Shroud", "Blight", "Covenant", "Dread", "Dominion"],
    "R": ["Fervor", "Crucible", "Fury", "Vortex", "Uprising", "Ignition", "Warpath", "Tempest"],
    "G": ["Season", "Bounty", "Awakening", "Canopy", "Vigor", "Rite", "Harmony", "Overgrowth"],
    "C": ["Monolith", "Conduit", "Matrix", "Nexus"],
}

ARTIFACT_NOUNS: list[str] = [
    "Signet", "Amulet", "Chalice", "Locket", "Talisman", "Compass", "Lantern", "Codex",
    "Chronometer", "Astrolabe", "Obelisk", "Blade", "Gauntlet", "Scepter", "Engine", "Idol",
]

LAND_NOUNS_BY_COLOR: dict[str, list[str]] = {
    "W": ["Citadel", "Sanctum", "Meadow", "Spire", "Bastion", "Terrace"],
    "U": ["Atoll", "Cove", "Bay", "Shoal", "Isle", "Lagoon"],
    "B": ["Mire", "Fen", "Crypt", "Marsh", "Hollow", "Catacomb"],
    "R": ["Crag", "Caldera", "Ridge", "Peak", "Gorge", "Foundry"],
    "G": ["Glade", "Grove", "Thicket", "Hollow", "Canopy", "Clearing"],
    "C": ["Nexus", "Wastes", "Crossroads", "Sanctum", "Spire", "Ruins"],
}

DOMAINS_BY_COLOR: dict[str, list[str]] = {
    "W": ["the Sunspire", "Dawnbreak", "the High Watch", "Aurelia's Gate", "the White Keep"],
    "U": ["the Mistveil", "Tidehold", "the Glass Spire", "the Deep", "Aetherfall"],
    "B": ["the Bleak Fen", "Duskhollow", "the Ash Crypt", "Shadowfen", "Nightfall"],
    "R": ["Cinderpeak", "the Forge", "Stormcrag", "Emberfall", "the Red Wastes"],
    "G": ["Wildwood", "Mossglade", "the Elder Bough", "Briarhold", "Timberdeep"],
    "C": ["the First Age", "the Sunken Vault", "the Astral Forge", "Eternity"],
}


def _pick(pool: list[str], rng: np.random.Generator) -> str:
    return str(pool[int(rng.integers(0, len(pool)))])


def synthesize_card_name(
    primary_type: str,
    colors: list[str] | str,
    type_tags: list[str] | None = None,
    subtype: str = "",
    rarity: str = "common",
    used_names: set[str] | None = None,
    rng: np.random.Generator | None = None,
) -> str:
    """
    Generate an authentic, color- and type-aligned MTG card name.
    Guarantees uniqueness against `used_names` (and updates it in place if provided).
    """
    rng = rng if rng is not None else np.random.default_rng()
    tags = parse_list_field(type_tags)
    c_list = parse_color_key(colors) if isinstance(colors, str) else list(colors)
    lead = c_list[0] if c_list else "C"
    sec = c_list[1] if len(c_list) > 1 else lead
    is_legendary = "Legendary" in tags or primary_type == "Planeswalker"

    def _candidate(attempt: int) -> str:
        adj = _pick(ADJECTIVES_BY_COLOR.get(lead, ADJECTIVES_BY_COLOR["C"]), rng)
        adj2 = _pick(ADJECTIVES_BY_COLOR.get(sec, ADJECTIVES_BY_COLOR["C"]), rng)

        if primary_type == "Planeswalker":
            pw = subtype or _pick(LEGENDARY_PROPER_NAMES.get(lead, LEGENDARY_PROPER_NAMES["C"]), rng)
            ep = _pick(LEGENDARY_EPITHETS_BY_COLOR.get(lead, LEGENDARY_EPITHETS_BY_COLOR["C"]), rng)
            return f"{pw}, {ep}"

        if primary_type == "Land" or "Land" in tags:
            land_n = _pick(LAND_NOUNS_BY_COLOR.get(sec, LAND_NOUNS_BY_COLOR["C"]), rng)
            if attempt % 2 == 0:
                return f"{adj} {land_n}"
            return f"{land_n} of {_pick(DOMAINS_BY_COLOR.get(lead, DOMAINS_BY_COLOR['C']), rng)}"

        if primary_type == "Creature" or "Creature" in tags:
            if is_legendary:
                proper = _pick(LEGENDARY_PROPER_NAMES.get(lead, LEGENDARY_PROPER_NAMES["C"]), rng)
                ep = _pick(LEGENDARY_EPITHETS_BY_COLOR.get(sec, LEGENDARY_EPITHETS_BY_COLOR["C"]), rng)
                return f"{proper}, {ep}"
            role = _pick(CREATURE_ROLES_BY_COLOR.get(sec, CREATURE_ROLES_BY_COLOR["C"]), rng)
            sub_word = subtype.split()[-1] if subtype else role
            pattern = attempt % 3
            if pattern == 0:
                return f"{adj} {role}"
            if pattern == 1:
                return f"{adj} {sub_word}"
            return f"{role} of {_pick(DOMAINS_BY_COLOR.get(lead, DOMAINS_BY_COLOR['C']), rng)}"

        if primary_type in ("Instant", "Sorcery"):
            verb = _pick(SPELL_VERBS_BY_COLOR.get(lead, SPELL_VERBS_BY_COLOR["C"]), rng)
            noun = _pick(SPELL_NOUNS_BY_COLOR.get(sec, SPELL_NOUNS_BY_COLOR["C"]), rng)
            pattern = attempt % 3
            if pattern == 0:
                return f"{adj} {noun}"
            if pattern == 1:
                return f"{verb} the {noun}"
            return f"{noun} of {_pick(DOMAINS_BY_COLOR.get(lead, DOMAINS_BY_COLOR['C']), rng)}"

        if primary_type == "Enchantment":
            noun = _pick(ENCHANTMENT_NOUNS_BY_COLOR.get(sec, ENCHANTMENT_NOUNS_BY_COLOR["C"]), rng)
            if attempt % 2 == 0:
                return f"{adj} {noun}"
            return f"{noun} of {_pick(DOMAINS_BY_COLOR.get(lead, DOMAINS_BY_COLOR['C']), rng)}"

        # Artifact
        art_n = _pick(ARTIFACT_NOUNS, rng)
        if is_legendary:
            proper = _pick(LEGENDARY_PROPER_NAMES.get(lead, LEGENDARY_PROPER_NAMES["C"]), rng)
            return f"{proper}'s {art_n}"
        if attempt % 2 == 0:
            return f"{adj2} {art_n}"
        return f"{art_n} of {_pick(DOMAINS_BY_COLOR.get(lead, DOMAINS_BY_COLOR['C']), rng)}"

    name = _candidate(0)
    if used_names is not None:
        for attempt in range(1, 30):
            if name not in used_names:
                break
            name = _candidate(attempt)
        if name in used_names:
            # Deterministic Roman-numeral suffix guarantees uniqueness even in 10k-card batches
            def _to_roman(n: int) -> str:
                vals = [
                    (1000, "M"), (900, "CM"), (500, "D"), (400, "CD"),
                    (100, "C"), (90, "XC"), (50, "L"), (40, "XL"),
                    (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I"),
                ]
                out = []
                rem = n
                for v, sym in vals:
                    while rem >= v:
                        out.append(sym)
                        rem -= v
                return "".join(out)

            idx = 2
            while f"{name} {_to_roman(idx)}" in used_names:
                idx += 1
            name = f"{name} {_to_roman(idx)}"
        used_names.add(name)
    return name
