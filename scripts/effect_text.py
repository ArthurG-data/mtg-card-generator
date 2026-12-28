"""Conservative, study-only reader for immediate effects on four card types."""

import re
from dataclasses import dataclass

from models.mana_layers import ability_text
from models.mechanics import normalize
from models.rules_core import (
    ABILITY_WORD,
    CLASSIC,
    NUMBERS,
    QUOTED,
    REMINDER,
    keyword_line,
)

ENTER = re.compile(
    r"^when(?:ever)? (?:this (?:creature|aura|enchantment|permanent)|~) enters(?: the battlefield)?, "
)
PRICE = re.compile(
    r"^as an additional cost to cast this spell, |\byou may (?:sacrifice|discard|pay|exile) "
)
GATE = re.compile(r"\b(?:if|unless|as long as|for each)\b")
NUMBER = r"(?:a|one|two|three|four|five|six|seven|eight|nine|ten|\d+|x)"
# Each expression describes a single candidate instruction. Match only the direct
# object of destruction to avoid treating an artifact attached to a creature as removal.
RULES = {
    "destroy": r"destroy (?:up to one |another )?target (?:[a-z-]+ ){0,3}?creature\b",
    "exile": r"exile (?:up to one |another )?target (?:[a-z-]+ ){0,3}?creature\b(?! cards?\b)",
    "shrink": r"(?:target creature(?: an opponent controls)?|enchanted creature|that creature|target creatures? each) gets? (?P<power>[+-](?:\d+|x))/-(?P<n>\d+|x)\b",
    "damage": rf"(?:~|it|this (?:spell|creature|enchantment)) deals (?P<n>{NUMBER}) damage to (?:any target|(?:up to one )?target (?:[a-z-]+ ){{0,2}}?creature\b)",
    "draw": rf"(?<!may )(?<!to )(?:(?:you|you may) )?draw (?P<n>{NUMBER}) cards?\b",
}
RULES = {k: re.compile(r"(?<!\w)" + v) for k, v in RULES.items()}
RESTRICTED = re.compile(
    r"target (?!creature\b)|creature (?:with|without|that|you control|card|of|dealt)\b|attacking|blocking"
)
VARIABLE = re.compile(r"\b(?:for each|equal to|twice|instead)\b")
SKIP = re.compile(r"^(?:when(?:ever)? |at |if you would |instead of )|: |^choose |^•")
TAGS = {
    "life_gain": r"\bgain \w+ life",
    "life_cost": r"\b(?:lose|pay) \w+ life",
    "discard": r"\bdiscard\b",
    "sacrifice": r"\bsacrifice\b",
    "scry": r"\b(?:scry|surveil) ",
    "boost": r"\+\d+/\+\d+",
    "token": r"\bcreate ",
    "mill": r"\bmill ",
    "cycling": r"\bcycling ",
    "return": r"\breturn ",
    "temporary_exile": r"until .* leaves",
    "discount": r"\baffinity for|\bless to cast|\bconvoke\b|\bdelve\b",
    "cantrip": r"\bdraw a card",
    "second_use": r"\b(?:flashback|jump-start|escape|rebound|buyback|disturb)\b",
    "flash": r"\bflash\b",
}
TAGS = {k: re.compile(v) for k, v in TAGS.items()}


@dataclass(frozen=True)
class Effect:
    family: str
    amount: int | None
    power: int | None
    aura: bool
    clean: bool
    paid: bool
    gated: bool
    restricted: bool
    flexible: bool
    variable: bool
    tags: tuple
    extra: int


def lines(text, host):
    """Exclude priced keywords, reminder text and quoted abilities."""
    if host == "Creature":
        text = ability_text(text)
    for raw in REMINDER.sub("", normalize(text)).splitlines():
        line = " ".join(QUOTED.sub("ability", raw).split())
        if not line:
            continue
        keys = keyword_line(line)
        if host == "Creature" and keys and all(k.name in CLASSIC for k in keys):
            continue
        yield ABILITY_WORD.sub("", line)


def read_effect(text, host):
    """Select one main effect per card. Keep bundled instructions out of clean matches."""
    rules = list(lines(text, host))
    joined = " ".join(rules)
    if "•" in joined or "choose one" in joined:
        return None
    hits = []
    for line in rules:
        aura = host == "Enchantment" and line.startswith("enchanted creature gets ")
        if host in ("Creature", "Enchantment") and not aura:
            entry = ENTER.match(line)
            if not entry:
                continue
            body = line[entry.end() :]
        elif SKIP.search(line):
            continue
        else:
            body = line
        for k, pattern in RULES.items():
            for match in pattern.finditer(body):
                if aura and k != "shrink":
                    continue
                if k in ("destroy", "exile") and re.match(
                    r" (?:cards?|you control)\b", body[match.end() :]
                ):
                    continue
                if k == "exile" and re.search(
                    r"you own|\breturn (?:it|them|that card|those cards)\b",
                    body[match.end() :],
                ):
                    continue
                if (
                    k == "damage"
                    and match[0].startswith("it ")
                    and host in ("Instant", "Sorcery")
                ):
                    continue
                if k == "shrink" and match["n"] == "0":
                    continue
                if k == "draw" and re.search(
                    r"(?:opponents?|players?|they|would|can't|letting|may|don't|whenever you|when you|if you) $",
                    body[: match.start()],
                ):
                    continue
                if k == "shrink" and (
                    "that creature gets" in match[0]
                    or (not aura and "until end of turn" not in body)
                ):
                    continue
                hits.append((k, match, body, aura))
    if not hits:
        return None
    # Removal takes priority over a cantrip, even when draw occurs first.
    k, m, body, aura = min(hits, key=lambda item: list(RULES).index(item[0]))
    count = m.groupdict().get("n", "one")
    n = int(count) if count.isdigit() else NUMBERS.get(count)
    power = m.groupdict().get("power")
    power = int(power) if power and "x" not in power else None
    suffix = body[m.end() :]
    clean_suffix = " until end of turn." if k == "shrink" and not aura else "."
    restricted = (
        bool(RESTRICTED.search(m[0] + suffix.partition(".")[0]))
        if k not in ("draw", "shrink")
        else False
    )
    flexible = "any target" in m[0] or " or " in m[0] or suffix.startswith(" or ")
    plain = (
        m[0] in ("destroy target creature", "exile target creature")
        or k in ("draw", "shrink")
        or m[0].endswith(("to target creature", "to any target"))
    )
    simple = (
        m.start() == 0
        and suffix == clean_suffix
        and plain
        and not restricted
        and len(rules) == 1 + int(aura)
        and (not aura or "enchant creature" in rules)
        and not m[0].startswith("you may")
        and n is not None
        and (k != "shrink" or power is not None)
    )
    return Effect(
        k,
        n,
        power,
        aura,
        simple,
        bool(PRICE.search(joined)),
        bool(GATE.search(body)),
        restricted,
        flexible,
        n is None
        or bool(VARIABLE.search(body))
        or "that many" in body
        or (k == "shrink" and power is None),
        tuple(
            tag
            for tag, reg in TAGS.items()
            if reg.search(joined) and not (tag == "cantrip" and k == "draw")
        ),
        0
        if simple
        else max(
            0,
            len(joined.split())
            - len(m[0].split())
            - 2 * int(aura)
            - 4 * int(host in ("Creature", "Enchantment") and not aura),
        ),
    )
