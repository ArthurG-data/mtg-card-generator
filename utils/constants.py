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