"""
Feature extraction utilities for MTG card data.
Contains functions for processing card types, tags, and creating feature representations.
"""

import re
import pandas as pd
from typing import List, Dict, Set, Tuple


def ensure_list_tags(x) -> List[str]:
    """Convert various tag formats to a consistent list format."""
    if x is None:
        return []
    if isinstance(x, list):
        return x
    if isinstance(x, str):
        return x.split("|") if x else []
    return []


def make_combo_key(tags, tags_order: Dict[str, int]) -> str:
    """
    Create a standardized combo key from a list of tags.
    
    Args:
        tags: List of tag strings
        tags_order: Dictionary defining tag ordering
        
    Returns:
        Combo key string (e.g., "Artifact+Enchantment" or "none")
    """
    tags = ensure_list_tags(tags)
    # Keep only known TAGS and order them
    kept = [t for t in tags if t in tags_order]
    kept = sorted(set(kept), key=lambda t: tags_order[t])
    return "none" if not kept else "+".join(kept)


def combo_allowed(primary: str, combo: str, allowed_combos_by_primary: Dict[str, Set[str]]) -> bool:
    """Check if a primary/combo combination is allowed."""
    return combo in allowed_combos_by_primary.get(primary, {"none"})


def combo_respects_cap(rarity: str, combo: str, max_tags_by_rarity: Dict[str, int]) -> bool:
    """Check if combo respects the tag count limit for given rarity."""
    if combo == "none":
        return True
    tag_count = combo.count("+") + 1
    return tag_count <= max_tags_by_rarity.get(rarity, 2)

def normalize_tags(tags, type_priority: Dict[str, int]) -> List[str]:
    if tags is None:
        return []
    if isinstance(tags, str):
        tags = tags.split("|") if tags else []
    # keep only known tags + sort by priority
    tags = [t for t in tags if t in type_priority ]
    tags.sort(key=lambda t: type_priority[t])
    return tags

def make_type_key(primary, tags):
    from utils.constants import type_priority
    tags = normalize_tags(tags, type_priority)
    return primary if not tags else primary + "+" + "+".join(tags)

def parse_keywords(x):
    if x is None:
        return []
    if isinstance(x, list):
        return x
    if isinstance(x, str):
        x = x.strip()
        if x == "":
            return []
        return [k.strip() for k in x.split("|") if k.strip()]
    return []

def extract_ward_cost(text: str):
    if not isinstance(text, str):
        return 0, 0
    # Ward {2} / Ward {1}{U} etc. (we’ll approximate to total mana symbols count)
    m = re.search(r"Ward\s*\{([^}]+)\}", text)
    if m:
        cost = m.group(1)
        # crude numeric: if it's a pure digit, use it; otherwise count symbols as proxy
        if cost.isdigit():
            return int(cost), 0
        # "{1}{W}{U}" -> 3-ish proxy
        symbols = re.findall(r"\{[^}]+\}", "{" + cost.replace("}{", "}{") + "}")
        return len(symbols), 0
    # Ward—Pay 3 life / Ward—Discard a card etc.
    if "Ward" in text:
        return 0, 1
    return 0, 0

def extract_mill_cost(text: str) -> Tuple[int, int]:
    """
    Returns:
    - mill_n: total number of cards milled (int)
    - mill_conditional: 1 if the mill is conditional (ETB/triggered/activated), else 0
    """
    if not isinstance(text, str) or text.strip() == "":
        return 0, 0

    t = text.lower()

    # ---- 1. Extract numeric mill ----
    mill_n = 0

    # "mill 3", "mills 2 cards"
    for n in re.findall(r"\bmill(?:s)?\s+(\d+)", t):
        mill_n += int(n)

    # word numbers (rare but safe)
    word_map = {
        "one": 1, "two": 2, "three": 3,
        "four": 4, "five": 5
    }
    for word, n in word_map.items():
        mill_n += n * len(re.findall(rf"\bmill(?:s)?\s+{word}\b", t))

    # "mill X cards" → treat conservatively as 1
    mill_n += len(re.findall(r"\bmill(?:s)?\s+x\b", t))

    # ---- 2. Detect conditionality ----
    # ETB / triggered / activated → conditional
    mill_conditional = int(
        bool(re.search(
            r"\b(when|whenever|if|at the beginning of)\b", t
        ))
        or bool(re.search(r":\s*.*mill", t))  # activated ability
    )

    return mill_n, mill_conditional

def extract_cycling_cost(text: str):
    if not isinstance(text, str):
        return 0
    m = re.search(r"Cycling\s*\{([^}]+)\}", text)
    if not m:
        return 0
    cost = m.group(1)
    if cost.isdigit():
        return int(cost)
    symbols = re.findall(r"\{[^}]+\}", "{" + cost.replace("}{", "}{") + "}")
    return len(symbols)

def extract_protection_features(text: str):
    if not isinstance(text, str):
        return 0, 0, 0, 0
    prot_any = 1 if "protection from" in text.lower() else 0
    colors = ["white","blue","black","red","green"]
    from_color_count = sum(1 for c in colors if f"protection from {c}" in text.lower())
    prot_multicolor = 1 if "protection from multicolored" in text.lower() else 0
    prot_cardtype = 1 if re.search(r"protection from (creatures|instants|sorceries|artifacts|enchantments)", text.lower()) else 0
    return prot_any, from_color_count, prot_multicolor, prot_cardtype

def extract_numbered_mechanic(text: str, name: str) -> int:
    """
    Extracts the sum of all occurrences of e.g. 'Scry 2' or 'Surveil 1'
    Returns 0 if not present.
    """
    if not isinstance(text, str):
        return 0
    # matches: "Scry 2", "Surveil 1"
    pattern = rf"\b{name}\s+(\d+)\b"
    nums = [int(n) for n in re.findall(pattern, text, flags=re.IGNORECASE)]
    return sum(nums)

def extract_structure_features(text: str):
    if not isinstance(text, str) or text.strip() == "":
        return {
            "has_triggered": 0,
            "triggered_ct": 0,
            "has_etb": 0,
            "etb_ct": 0,
            "has_activated": 0,
            "activated_ct": 0,
        }

    t = text

    # Activated: count lines with a colon that look like "cost: effect"
    # (This is a heuristic; it will miss some odd cases and catch a few false positives.)
    activated_lines = re.findall(r"(^|[\n\r])[^:\n\r]{1,80}:\s", t)
    activated_ct = len(activated_lines)

    # Triggered: count phrases starting with When/Whenever/At
    etb_ct = len(re.findall(r"\benters the battlefield\b", t, flags=re.IGNORECASE))

    # ETB: count "enters the battlefield" occurrences
    total_trigger_starters = len(re.findall(
        r"\b(When|Whenever|At the beginning of|At)\b",
        t, flags=re.IGNORECASE
    ))

    triggered_ct = max(0, total_trigger_starters - etb_ct)

    return {
        "has_triggered": int(triggered_ct > 0),
        "triggered_ct": triggered_ct,
        "has_etb": int(etb_ct > 0),
        "etb_ct": etb_ct,
        "has_activated": int(activated_ct > 0),
        "activated_ct": activated_ct,
    }