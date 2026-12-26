"""Conservative, line-level inventory for a future pricing model. No fitting."""

import re
from collections import Counter, defaultdict

from utils.constants import type_priority

KEYWORDS = {
    "flying",
    "trample",
    "first strike",
    "double strike",
    "reach",
    "lifelink",
    "vigilance",
    "defender",
    "haste",
    "menace",
    "deathtouch",
    "hexproof",
    "shroud",
    "indestructible",
    "flash",
    "prowess",
    "fear",
    "intimidate",
    "convoke",
    "delve",
    "devoid",
    "changeling",
    "exalted",
    "infect",
    "persist",
    "undying",
    "shadow",
    "horsemanship",
    "soulbond",
}
MANA = r"(?:\{(?:\d+|[wubrgcxt])\})+"
N = r"a|one|two|three|four|five|\d+"
NUMBERS = {"a": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5}
EFFECTS = {
    "draw": rf"draw (?P<amount>{N}) cards?\.",
    "gain_life": r"you gain (?P<amount>\d+) life\.",
    "scry": r"scry (?P<amount>\d+)\.",
    "mill": r"mill (?P<amount>\d+) cards?\.",
    "damage": r"(?:~|this (?:creature|spell|artifact)) deals (?P<amount>\d+) damage to (?P<target>any target|target (?:player|creature|opponent))\.",
    "pump": r"(?P<target>target creature(?: you control)?) gets (?P<power>[+-]\d+)/(?P<toughness>[+-]\d+) (?P<duration>until end of turn)\.",
    "remove": r"(?P<action>destroy|exile|counter) (?P<target>target (?:nonblack |nonartifact |nonland )?(?:creature|artifact|enchantment|permanent|spell))\.",
    "mana": r"add (?P<produces>\{[wubrgc]\}(?: or \{[wubrgc]\})?|one mana of any color)\.",
    "enchant": r"enchant (?P<target>creature|artifact|land|permanent|player)",
    "tapped": r"(?:this land|~) enters tapped\.",
    "restriction": r"(?:this creature|~) can't (?P<drawback>block|attack|attack or block)\.",
}
PATTERNS = {k: re.compile(v) for k, v in EFFECTS.items()}
TRIGGER = re.compile(
    r"(?P<trigger>when(?:ever)? (?:this (?:creature|artifact|enchantment|land|permanent)|~) (?:enters|dies|attacks)|at the beginning of your (?:upkeep|end step)), "
)
COST = re.compile(
    rf"(?P<cost>{MANA}(?:, \{{t\}})?(?:, sacrifice (?:this (?:artifact|creature|land)|~))?): "
)
CONDITION = re.compile(
    r"(?P<condition>if you control (?:an artifact|another creature|an enchantment)), "
)
SIGNALS = {
    "trigger": r"\b(?:when|whenever|at the beginning)\b",
    "condition": r"\b(?:if|unless|as long as|only if)\b",
    "cost": r": |additional cost|pay \{|sacrifice ",
    "target": r"\btarget\b",
    "duration": r"until (?:end of turn|your next turn)|this turn",
    "magnitude": r"\b\d+\b",
    "effect": r"\b(?:draw|destroy|exile|discard|deals|create|gain|return|scry|mill|counter|add)\b",
    "drawback": r"\b(?:can't|lose life|enters tapped)\b",
}
SIGNALS = {k: re.compile(v) for k, v in SIGNALS.items()}


def parse_line(line):
    """An exact match consumes a normalized line. Preserve unparsed text separately."""
    parts = line.split(", ")
    if set(parts) <= KEYWORDS:
        return {"keywords": parts}
    match = re.fullmatch(rf"(equip|cycling|ward|kicker|flashback) ({MANA})", line)
    if match:
        return {"keyword": match[1], "cost": match[2]}
    fields = {}
    for prefix in (TRIGGER, COST, CONDITION):
        if match := prefix.match(line):
            fields.update(match.groupdict())
            line = line[match.end() :]
    for effect, pattern in PATTERNS.items():
        if match := pattern.fullmatch(line):
            fields.update(match.groupdict())
            if "amount" in fields:
                value = fields["amount"]
                fields["amount"] = int(value) if value.isdigit() else NUMBERS[value]
            return {"effect": effect, **fields}
    return None


def inspect_rules(text):
    lines = [s.strip() for s in text.lower().splitlines() if s.strip()]
    parsed, unknown = [], []
    signals = set()
    for line in lines:
        signals.update(k for k, p in SIGNALS.items() if p.search(line))
        if item := parse_line(line):
            parsed.append(item)
        else:
            unknown.append(line)
    if not lines:
        status = "blank"
    elif not unknown:
        status = "matched"
    elif parsed:
        status = "partial"
    elif signals:
        status = "marker_only"
    else:
        status = "unknown"
    return status, parsed, unknown, signals


def split_products(pool, count=10):
    """Choose the latest expansion dates before inspecting card design fields."""
    expansions = sorted(
        (v["release"], k) for k, v in pool.items() if v["family"] == "expansion"
    )
    if not 0 < count < len(expansions):
        raise ValueError("Need earlier expansions and a nonempty holdout")
    cutoff = expansions[-count][0]
    return {
        "cutoff": cutoff,
        "development": sorted(k for k, v in pool.items() if v["release"] < cutoff),
        "holdout": [k for date, k in expansions if date >= cutoff],
        "later_other": sorted(
            k
            for k, v in pool.items()
            if v["release"] >= cutoff and v["family"] != "expansion"
        ),
    }


def dimensions(card, product):
    year = int(product["release"][:4])
    colors = card["color"]
    pips = sum(
        bool(re.search("[WUBRG]", s))
        for s in re.findall(r"\{([^{}]+)\}", card["cost"].upper())
    )
    return {
        "type": min(
            card["front"], key=lambda t: type_priority.get(t, 100), default="Other"
        ),
        "rarity": card["rarity"],
        "mana": str(int(card["mv"])) if card["mv"] < 7 else "7+",
        "colour": colors,
        "pips": str(pips) if pips < 3 else "3+",
        "family": product["family"],
        "era": f"{year // 10 * 10}s",
        "printing": "Reprint" if card["reprint"] else "New",
        "set": card["code"],
    }


def development_cards(pool, catalog, split, counts):
    """Apply the same product split and row filters in every component study."""
    seen = set()
    if not set(split["development"]) <= set(catalog):
        raise ValueError("Missing atlas products")
    for code in split["development"]:
        product = pool[code]
        for card in catalog[code]:
            counts["observed"] += 1
            key = (code, card["name"])
            if key in seen or card["code"] != code:
                raise ValueError(f"Duplicate or misplaced observation {key}")
            seen.add(key)
            if card["src"] != code:
                counts["insert"] += 1
                continue
            if card["rarity"] not in ("common", "uncommon", "rare", "mythic"):
                counts["other_rarity"] += 1
                continue
            if card["nfaces"] != 1 or card["layout"] in {
                "meld",
                "split",
                "aftermath",
                "adventure",
                "transform",
                "flip",
                "modal_dfc",
            }:
                counts["multiple_faces"] += 1
                continue
            counts["included"] += 1
            yield product, card


def audit_history(pool, catalog, split):
    groups = defaultdict(lambda: defaultdict(Counter))
    counts, statuses, signals, unknown, lines = (Counter() for _ in range(5))
    body = defaultdict(Counter)
    examples = {}
    for product, card in development_cards(pool, catalog, split, counts):
        code = card["code"]
        axes = dimensions(card, product)
        status, parsed, residual, markers = inspect_rules(card["text"])
        for axis, key in axes.items():
            groups[axis][key][status] += 1
        statuses[status] += 1
        signals.update(markers)
        lines.update(matched=len(parsed), unmatched=len(residual))
        unknown.update(residual)
        for item in parsed:
            for field in sorted(item):
                examples.setdefault(
                    field, {"set": code, "name": card["name"], "component": item}
                )
        # One observation per original printing. Keep reprints in coverage only.
        if (
            not card["reprint"]
            and axes["type"] == "Creature"
            and card["rarity"] == "common"
            and card["mv"] == 3
            and str(card["power"]).isdigit()
            and str(card["toughness"]).isdigit()
        ):
            size = int(card["power"]) + int(card["toughness"])
            flying = "Flying" in card["kw"]
            for group in ("All", card["color"]):
                body[group]["flying" if flying else "other"] += 1
                body[group][f"{'flying' if flying else 'other'}_{size}"] += 1
    return {
        "split": split,
        "counts": counts,
        "status": statuses,
        "groups": groups,
        "markers": signals,
        "lines": lines,
        "examples": examples,
        "unmatched": unknown.most_common(30),
        "bodies": body,
    }
