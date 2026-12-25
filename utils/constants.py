type_priority = {
    'Creature': 1,
    'Planeswalker': 2,
    'Instant': 3,
    'Sorcery': 4,
    'Enchantment': 5,
    'Artifact': 6,
    'Land': 7,
    'Battle': 8
}

TAGS_ORDER = {"Artifact": 0, "Enchantment": 1, "Land": 2}

SPELL_PRIMARIES = {"Instant", "Sorcery"}

# Allowed tag combos per primary. (Adjust to match your data.)
ALLOWED_COMBOS_BY_PRIMARY = {
    "Creature": {
        "none", "Artifact", "Enchantment", "Land", "Artifact+Enchantment", "Artifact+Land", "Enchantment+Land"
    },
    "Artifact": {
        "none", "Creature", "Enchantment", "Land", "Enchantment+Land"
    },
    "Enchantment": {
        "none", "Creature", "Artifact", "Land", "Artifact+Land"
    },
    "Land": {
        "none", "Artifact", "Creature"   # keep tight unless you really want weird land combos
    },
    "Instant": {"none"},
    "Sorcery": {"none"},
}

# Max number of tags allowed per rarity (tune)
MAX_TAGS_BY_RARITY = {
    "common": 1,
    "uncommon": 1,
    "rare": 2,
    "mythic": 2,
}

ALPHA_STRENGTH_BY_RARITY = {
    "common": 90,
    "uncommon": 70,
    "rare": 40,
    "mythic": 5,
}

# Legacy mythic ramp weights (deprecated: cmc_model is already rarity-conditioned)
MYTHIC_RAMP_WEIGHTS = {
    "0": 0.02,
    "1": 0.02,
    "2": 0.12,
    "3": 0.18,
    "4": 0.24,
    "5": 0.30,
    "6+": 0.35,
}

BASIC_LAND_NAMES = {
    "Plains",
    "Island",
    "Swamp",
    "Mountain",
    "Forest",
    "Wastes",
}

IRRELEVANT_KEYWORDS = {
    "Treasure",
    "Mill"
}

NUMERICAL_KEYWORDS = {
    'Cycling',
    'Ward',
    'Surveil',
    'Scry'
}

VALID_RARITIES = ("common", "uncommon", "rare", "mythic")
WUBRG_ORDER = ("W", "U", "B", "R", "G")

# Phase 2/2.5: Evergreen creature keyword universe and MTG color-pie rules
EVERGREEN_KEYWORDS = [
    "Flying",
    "Vigilance",
    "Trample",
    "Haste",
    "Reach",
    "Flash",
    "Menace",
    "Deathtouch",
    "Lifelink",
    "Ward",
    "First strike",
    "Double strike",
    "Defender",
    "Prowess",
]

COLOR_PIE_KEYWORDS = {
    "W": {"Flying", "Vigilance", "Lifelink", "Flash", "First strike", "Double strike", "Defender", "Ward"},
    "U": {"Flying", "Flash", "Vigilance", "Ward", "Prowess", "Defender"},
    "B": {"Flying", "Deathtouch", "Menace", "Lifelink", "Flash", "Ward", "Defender"},
    "R": {"Haste", "Flying", "Trample", "Reach", "Menace", "First strike", "Double strike", "Prowess", "Defender", "Ward"},
    "G": {"Trample", "Reach", "Vigilance", "Deathtouch", "Ward", "Flash", "Haste", "Defender"},
    "C": {"Flying", "Trample", "Reach", "Vigilance", "Defender", "Ward", "Haste", "First strike", "Lifelink", "Menace"},
}

INCOMPATIBLE_KEYWORD_PAIRS = {
    frozenset({"First strike", "Double strike"}),
    frozenset({"Flying", "Reach"}),
    frozenset({"Defender", "Haste"}),
    frozenset({"Defender", "Menace"}),
    frozenset({"Defender", "Trample"}),
    frozenset({"Defender", "Vigilance"}),
}

# Keyword-ability incompatibilities (e.g. a Defender cannot attack)
INCOMPATIBLE_KEYWORD_ABILITY_PAIRS = {
    ("Defender", "attack"),
}

# Combat keywords and triggers that require power >= 1 to be mechanically meaningful
COMBAT_KEYWORDS_REQUIRE_POWER = {
    "Trample",
    "Menace",
    "Lifelink",
    "Deathtouch",
    "First strike",
    "Double strike",
}
COMBAT_ABILITIES_REQUIRE_POWER = {"attack"}

ABILITY_FEATURES = [
    "self_etb",
    "other_etb",
    "dies",
    "attack",
    "activated",
    "draw",
    "loot_rummage",
    "tokens",
    "creature_removal",
    "artifact_enchantment_removal",
    "graveyard_hate",
    "ramp",
    "lifegain",
    "counters",
    "scry_surveil",
]

COLOR_PIE_ABILITIES = {
    "W": {
        "self_etb",
        "other_etb",
        "dies",
        "attack",
        "activated",
        "draw",
        "tokens",
        "creature_removal",
        "artifact_enchantment_removal",
        "graveyard_hate",
        "lifegain",
        "counters",
        "scry_surveil",
    },
    "U": {
        "self_etb",
        "other_etb",
        "dies",
        "attack",
        "activated",
        "draw",
        "loot_rummage",
        "tokens",
        "scry_surveil",
        "counters",
    },
    "B": {
        "self_etb",
        "other_etb",
        "dies",
        "attack",
        "activated",
        "draw",
        "tokens",
        "creature_removal",
        "graveyard_hate",
        "lifegain",
        "counters",
        "scry_surveil",
    },
    "R": {
        "self_etb",
        "other_etb",
        "dies",
        "attack",
        "activated",
        "loot_rummage",
        "tokens",
        "creature_removal",
        "artifact_enchantment_removal",
        "counters",
        "scry_surveil",
    },
    "G": {
        "self_etb",
        "other_etb",
        "dies",
        "attack",
        "activated",
        "draw",
        "tokens",
        "creature_removal",
        "artifact_enchantment_removal",
        "graveyard_hate",
        "ramp",
        "lifegain",
        "counters",
        "scry_surveil",
    },
    "C": {
        "self_etb",
        "other_etb",
        "dies",
        "attack",
        "activated",
        "draw",
        "tokens",
        "ramp",
        "counters",
        "scry_surveil",
    },
}