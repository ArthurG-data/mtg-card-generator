"""
Feature extraction utilities for MTG card data.
Contains functions for processing card types, tags, mana costs, and oracle text features.
"""

import ast
import json
import math
import re
from typing import Dict, List, Set, Tuple

_NUMBER_WORDS = {
    "a": 1,
    "an": 1,
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
}

_NUMBER_WORD_PATTERN = "|".join(_NUMBER_WORDS.keys())


def strip_reminder_text(text: str) -> str:
    """Remove parenthetical MTG reminder text such as '(Whenever this creature becomes the target...)'."""
    if not isinstance(text, str):
        return ""
    return re.sub(r"\([^)]*\)", "", text).strip()


def parse_mana_cost_cmc(mana_cost: str) -> int:
    """Parse an MTG mana cost string (e.g. '{1}{W}{U}', '{2/W}', '{X}{G}') into its mana value."""
    if not isinstance(mana_cost, str) or not mana_cost.strip():
        return 0
    total = 0
    for symbol in re.findall(r"\{([^}]+)\}", mana_cost):
        sym = symbol.strip().upper()
        if not sym or sym in {"X", "Y", "Z"}:
            continue
        if sym.isdigit():
            total += int(sym)
        elif "/" in sym:
            parts = sym.split("/")
            numeric_parts = [int(p) for p in parts if p.isdigit()]
            total += max(numeric_parts) if numeric_parts else 1
        else:
            total += 1
    return total


def parse_list_field(x) -> List[str]:
    """
    Parse list-like card fields (keywords, abilities, type_tags, colors) across
    in-memory Python lists, JSON strings, Python-repr strings (e.g. from CSV
    round-trips), and pipe-delimited strings.
    """
    if x is None:
        return []
    if isinstance(x, float) and math.isnan(x):
        return []
    if isinstance(x, (list, tuple)):
        return [str(t).strip() for t in x if t is not None and str(t).strip()]
    if isinstance(x, str):
        s = x.strip()
        if not s or s.lower() in {"nan", "none"}:
            return []
        if s.startswith("[") and s.endswith("]"):
            try:
                parsed = json.loads(s)
                if isinstance(parsed, list):
                    return [str(t).strip() for t in parsed if t is not None and str(t).strip()]
            except (json.JSONDecodeError, TypeError, ValueError):
                pass
            try:
                parsed = ast.literal_eval(s)
                if isinstance(parsed, (list, tuple)):
                    return [str(t).strip() for t in parsed if t is not None and str(t).strip()]
            except (ValueError, SyntaxError):
                pass
        if "|" in s:
            return [t.strip() for t in s.split("|") if t.strip()]
        return [s]
    return []


def serialize_list_field(x) -> str:
    """Serialize a list-like field as compact JSON for lossless CSV round-trips."""
    return json.dumps(parse_list_field(x))


def ensure_list_tags(x) -> List[str]:
    """Convert various tag formats to a consistent list of non-empty strings."""
    return parse_list_field(x)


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
    tags_list = ensure_list_tags(tags)
    tags_list = [t for t in tags_list if t in type_priority]
    tags_list.sort(key=lambda t: type_priority[t])
    return tags_list


def make_type_key(primary, tags):
    from utils.constants import type_priority

    tags = normalize_tags(tags, type_priority)
    return primary if not tags else primary + "+" + "+".join(tags)


def parse_keywords(x) -> List[str]:
    if x is None:
        return []
    if isinstance(x, list):
        return [str(k).strip() for k in x if str(k).strip()]
    if isinstance(x, str):
        x = x.strip()
        if x == "":
            return []
        return [k.strip() for k in x.split("|") if k.strip()]
    return []


def extract_ward_cost(text: str) -> Tuple[int, int]:
    """Return (ward_mana_value, ward_non_mana_flag)."""
    if not isinstance(text, str):
        return 0, 0
    clean = strip_reminder_text(text)
    m = re.search(r"\bWard\s+((?:\{[^}]+\})+)", clean, flags=re.IGNORECASE)
    if m:
        return parse_mana_cost_cmc(m.group(1)), 0
    if re.search(r"\bWard\b", clean, flags=re.IGNORECASE):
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

    t = strip_reminder_text(text).lower()
    mill_n = 0

    for n in re.findall(r"\bmill(?:s)?\s+(\d+)", t):
        mill_n += int(n)

    for word in re.findall(rf"\bmill(?:s)?\s+({_NUMBER_WORD_PATTERN})\b", t):
        mill_n += _NUMBER_WORDS[word]

    mill_n += len(re.findall(r"\bmill(?:s)?\s+x\b", t))

    if mill_n == 0:
        return 0, 0

    mill_conditional = int(
        bool(re.search(r"\b(?:when|whenever|if|at the beginning of)\b", t))
        or bool(re.search(r":[^\n]*\bmill(?:s)?\b", t))
    )
    return mill_n, mill_conditional


def extract_cycling_cost(text: str) -> int:
    """Return total mana value of Cycling cost (handles multi-symbol costs like '{1}{U}' or '{W}{W}')."""
    if not isinstance(text, str):
        return 0
    clean = strip_reminder_text(text)
    m = re.search(r"\b(?:[\w\s]*?)cycling\s+((?:\{[^}]+\})+)", clean, flags=re.IGNORECASE)
    if not m:
        return 0
    return parse_mana_cost_cmc(m.group(1))


def extract_protection_features(text: str) -> Tuple[int, int, int, int]:
    if not isinstance(text, str):
        return 0, 0, 0, 0
    t = strip_reminder_text(text).lower()
    prot_any = 1 if "protection from" in t else 0
    colors = ["white", "blue", "black", "red", "green"]
    from_color_count = sum(1 for c in colors if f"protection from {c}" in t)
    prot_multicolor = 1 if "protection from multicolored" in t else 0
    prot_cardtype = 1 if re.search(r"protection from (creatures|instants|sorceries|artifacts|enchantments)", t) else 0
    return prot_any, from_color_count, prot_multicolor, prot_cardtype


def extract_numbered_mechanic(text: str, name: str) -> int:
    """
    Extracts the sum of all occurrences of e.g. 'Scry 2' or 'Surveil 1'.
    Returns 0 if not present.
    """
    if not isinstance(text, str):
        return 0
    clean = strip_reminder_text(text)
    pattern = rf"\b{re.escape(name)}\s+(\d+)\b"
    nums = [int(n) for n in re.findall(pattern, clean, flags=re.IGNORECASE)]
    return sum(nums)


def extract_named_mechanic_any(text: str, name: str) -> int:
    """Binary flag: mechanic name appears anywhere (useful when no number exists)."""
    if not isinstance(text, str):
        return 0
    clean = strip_reminder_text(text)
    return int(re.search(rf"\b{re.escape(name)}\b", clean, flags=re.IGNORECASE) is not None)


def count_occurrences(text: str, phrase: str) -> int:
    if not isinstance(text, str):
        return 0
    clean = strip_reminder_text(text)
    return len(re.findall(rf"\b{re.escape(phrase)}\b", clean, flags=re.IGNORECASE))


def extract_draw_count(text: str) -> int:
    """Extract total cards drawn from oracle text, supporting digits, number words ('a', 'two'), and X."""
    if not isinstance(text, str) or not text.strip():
        return 0
    t = strip_reminder_text(text).lower()
    total = 0
    for n in re.findall(r"\bdraws?\s+(\d+)\s+cards?\b", t):
        total += int(n)
    for word in re.findall(rf"\bdraws?\s+({_NUMBER_WORD_PATTERN})\s+cards?\b", t):
        total += _NUMBER_WORDS[word]
    total += len(re.findall(r"\bdraws?\s+x\s+cards?\b", t))
    return total


def extract_token_count(text: str) -> int:
    """Extract total tokens created from oracle text, supporting digits, number words ('a', 'two'), and X."""
    if not isinstance(text, str) or not text.strip():
        return 0
    t = strip_reminder_text(text).lower()
    total = 0
    for n in re.findall(r"\bcreates?\s+(\d+)\b[^.\n]*?\btokens?\b", t):
        total += int(n)
    for word in re.findall(rf"\bcreates?\s+({_NUMBER_WORD_PATTERN})\b[^.\n]*?\btokens?\b", t):
        total += _NUMBER_WORDS[word]
    total += len(re.findall(r"\bcreates?\s+x\b[^.\n]*?\btokens?\b", t))
    return total


def extract_structure_features(text: str) -> Dict[str, int]:
    """
    Extract triggered, ETB, and activated ability counts from oracle text.
    Strips reminder text first and supports both modern ('enters') and legacy
    ('enters the battlefield') MTG wording.
    """
    if not isinstance(text, str) or text.strip() == "":
        return {
            "has_triggered": 0,
            "triggered_ct": 0,
            "has_etb": 0,
            "etb_ct": 0,
            "has_activated": 0,
            "activated_ct": 0,
        }

    t = strip_reminder_text(text)

    # Activated abilities: lines of the form "<cost>: <effect>"
    activated_lines = re.findall(r"(?:^|[\n\r])[^:\n\r]{1,80}:\s", t)
    activated_ct = len(activated_lines)

    # ETB triggers: support both post-Bloomburrow ("When ... enters") and legacy ("enters the battlefield")
    etb_matches = re.findall(
        r"(?:^|[\n\r]|(?<=[.!?]\s)|(?<=—\s)|(?<=,\s))(?:When|Whenever)\b[^.\n]*?\benters(?:\s+the\s+battlefield)?\b",
        t,
        flags=re.IGNORECASE,
    )
    etb_ct = len(etb_matches)

    # Triggered ability starters: clause-initial When / Whenever / At the beginning of (never bare "at")
    total_trigger_starters = len(
        re.findall(
            r"(?:^|[\n\r]|(?<=[.!?]\s)|(?<=—\s)|(?<=,\s)|(?<=:\s))(?:When|Whenever|At the beginning of)\b",
            t,
            flags=re.IGNORECASE,
        )
    )

    triggered_ct = max(0, total_trigger_starters - etb_ct)

    return {
        "has_triggered": int(triggered_ct > 0),
        "triggered_ct": triggered_ct,
        "has_etb": int(etb_ct > 0),
        "etb_ct": etb_ct,
        "has_activated": int(activated_ct > 0),
        "activated_ct": activated_ct,
    }