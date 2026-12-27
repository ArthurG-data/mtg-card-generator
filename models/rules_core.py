"""Reduce rules text to its core: when something happens, what it does, how much.

Reminder text repeats a keyword, so it is dropped. A keyword is kept by name.
Every other sentence becomes short facts such as "enters: gain life 2". Sentences
with no known effect are kept as unread. They are never counted as free.
"""

import re
from dataclasses import asdict, dataclass

from models.creature_size import ABILITIES
from models.mechanics import PAY_PREFIXES, normalize

REMINDER = re.compile(r"\([^()]*\)")
QUOTED = re.compile(r'"[^"]*"')
ABILITY_WORD = re.compile(r"^(?:max speed|[a-z' ]{3,24}) — (?!\{)")
# These sentences limit or pay for an ability. They do nothing by themselves.
FILLER = re.compile(
    r"activate |this ability triggers only|spend this mana only|you may pay \S+\.$"
    r"|(?:if you do, )?(?:then )?shuffle|you may choose new targets"
    r"|put the rest|you choose an? .* from it|do this only|echo—|repeat this process"
)
DICE = re.compile(r"^\d+(?:—\d+|\+)? \| ")
TOKEN = re.compile(
    r"(?:(a|an|one|two|three|four|five|six|seven|eight|nine|ten|\d+) )?(?:tapped )?(?:and attacking )?(\d+)/(\d+) "
)
CHANGE = re.compile(r"[+-](\d+|x)/[+-](\d+|x)")
SIZE_CHANGES = {"pump itself", "pump team", "pump one", "shrink enemy", "shrink itself"}
OPEN = re.compile(r"\bx\b|\{x\}|equal to|for each|that (?:much|many)|twice")
MODAL = re.compile(r"\bchoose (?:one|two|any number|one or more|one or both)\b")
NUMBERS = {
    word: n
    for n, words in enumerate(
        (
            "a an one",
            "two",
            "three",
            "four",
            "five",
            "six",
            "seven",
            "eight",
            "nine",
            "ten",
        ),
        1,
    )
    for word in words.split()
}
N = r"(a|an|one|two|three|four|five|six|seven|eight|nine|ten|\d+|x|that many)"
SELF = r"(?:this creature|it|~|this permanent)"

# Keywords printed on their own line that the size model does not price one by one.
KEYWORDS = tuple(
    """absorb|affinity|afflict|afterlife|amplify|annihilator|ascend|assist|backup
    |banding|bargain|battle cry|bestow|blitz|bloodthirst|bushido|cascade|casualty
    |champion|changeling|companion|convoke|craft|crew|cumulative upkeep|cycling|dash
    |decayed|delve|dethrone|devoid|devour|disguise|double team|dredge|echo|embalm
    |emerge|encore|enlist|entwine|eternalize|evoke|evolve|exalted|exploit|extort
    |fabricate|fading|fear|flanking|foretell|frenzy|gift|graft|gravestorm|haunt
    |hideaway|impending|improvise|infect|ingest|intimidate|kicker|level up
    |living weapon|madness|megamorph|melee|mentor|miracle|mobilize|modular|morph
    |multikicker|mutate|myriad|ninjutsu|offering|offspring|outlast|partner|persist
    |phasing|plot|poisonous|protection|prototype|provoke|prowl|rampage|ravenous
    |read ahead|rebound|reconfigure|reinforce|renown|riot|ripple|saddle|scavenge
    |shadow|shroud|skulk|soulbond|soulshift|spectacle|split second|squad
    |start your engines!|sunburst|surge|suspend|toxic|training|transmute|tribute
    |undying|unearth|unleash|vanishing|warp|ward|wither|harmonize|firebending
    |indestructible|exhaust|jump-start|flashback|horsemanship|storm""".replace(
        "\n    ", ""
    ).split("|")
)
LANDS = r"(?:plains|island|swamp|mountain|forest|desert|basic land|land|wizard|sliver)"
KEYWORD = re.compile(
    "|".join(re.escape(k) for k in sorted(KEYWORDS, key=len, reverse=True))
)
LANDWALK = re.compile(r"(?:snow |nonbasic |legendary )?[a-z]+walk")
TYPECYCLING = re.compile(LANDS + "cycling")

# The first pattern that fits a trigger, cost or static sentence names its timing.
ONCE, REPEAT, STATIC = "once", "repeat", "static"
TIMINGS = (
    ("enters", ONCE, r"when(?:ever)? (?:this creature|~|it) enters\b(?! or attacks)"),
    ("enters", ONCE, r"when(?:ever)? this creature is turned face up"),
    ("enters", ONCE, r"when you cast this spell"),
    ("dies", ONCE, r"when(?:ever)? this creature (?:dies|leaves the battlefield)"),
    ("attacks", REPEAT, r"when(?:ever)? this creature (?:enters or )?attacks"),
    ("attacks", REPEAT, r"whenever you attack|at the beginning of combat"),
    ("connects", REPEAT, r"when(?:ever)? this creature deals .*damage"),
    ("blocks", REPEAT, r"when(?:ever)? this creature (?:blocks|becomes blocked)"),
    ("each turn", REPEAT, r"at the beginning of"),
    ("leaves hand", ONCE, r"when(?:ever)? you (?:cycle|discard) this card"),
    ("event", REPEAT, r"when(?:ever)? this creature becomes the target"),
    ("event", REPEAT, r"when(?:ever)? .+"),
)
TIMINGS = tuple((name, often, re.compile(p)) for name, often, p in TIMINGS)

CREATURE_CARD = r"(?:creature|permanent|nonland permanent|attacking|blocking|tapped)"
EFFECTS = (
    # What the creature gives up.
    ("enters tapped", rf"{SELF} enters tapped"),
    ("cannot fight", rf"{SELF} can't (?:attack|block)\b"),
    ("cannot fight", r"defending player controls an? |doesn't untap during your"),
    ("must attack", r"attacks each (?:combat|turn) if able|blocks each"),
    ("sacrifice itself", rf"sacrifice {SELF}|return {SELF} to its owner's hand"),
    ("sacrifice others", r"(?:^|, |you may )sacrifice (?:a|an|another|two) "),
    ("lose life", r"\byou lose .*life|deals \S+ damage to you\b|pay \S+ life"),
    ("shrink itself", rf"put {N} -\d/-\d counters? on (?:{SELF}|a creature you)"),
    ("shrink itself", rf"{SELF} gets -\d"),
    ("sacrifice others", r"as an additional cost to cast this spell"),
    (
        "return your own",
        r"return (?:a|an|another|two|target)\b.* you control to (?:its|their) owner",
    ),
    ("give away", r"(?:opponent|player)s? .*gains control of (?:this creature|it)"),
    # Cards.
    ("draw", rf"\bdraws? (?:up to )?{N} (?:additional )?cards?"),
    ("draw", r"\bdraws? cards"),
    ("investigate", r"\binvestigate\b"),
    (
        "discard your own",
        r"(?:^|then |, |if you do, |may |unless you )discard (?:a|two|your|x)",
    ),
    (
        "opponent discards",
        r"(?:opponent|player)s? (?:\S+ )?discards?|reveals? their hand",
    ),
    (
        "play from top",
        r"exile the top .*(?:play|cast)|(?:play|cast) .*from (?:the top|exile)|until .*you may play that card",
    ),
    ("scry", r"\bscry (\d+|x)"),
    ("surveil", r"\bsurveil (\d+|x)"),
    (
        "look at cards",
        r"look at the top|explores?\b|manifest|(?:reveal|exile)s? .*top .*(?:card|library)|discover \d",
    ),
    (
        "return card",
        r"(?:return|put) .*graveyard.* (?:hand|library)|graveyard to your hand",
    ),
    ("reanimate", r"graveyard (?:on)?to the battlefield|cast .* from your graveyard"),
    ("mill", rf"\bmills? {N}"),
    (
        "fetch land",
        r"search your library for .*(?:land|plains|forest|island|swamp|mountain)",
    ),
    (
        "fetch land",
        r"put (?:a|that|up to \S+) land cards? .*onto the battlefield|additional land",
    ),
    ("search", r"search(?:es)? (?:your|their) library"),
    ("graveyard hate", r"exile .*(?:graveyards?)\b"),
    ("cheat into play", r"from (?:your|their) hand onto the battlefield"),
    (
        "look at cards",
        r"(?:from among|revealed this way|one of (?:them|those)).*into your hand",
    ),
    # Board.
    (
        "make creature",
        rf"creates? (?:up to )?{N} .*creature tokens?|amass|incubate|populate",
    ),
    (
        "make artifact",
        r"create .*(?:treasure|food|clue|map|blood|powerstone|gold|lander|junk|mutagen|equipment|role)",
    ),
    ("grow itself", rf"put {N} \+(\d)/\+\d counters? on {SELF}\b"),
    ("grow itself", r"\b(?:adapt|monstrosity|bolster|connives?|endures?)\b"),
    ("enters larger", rf"{SELF} enters with {N} (?:additional )?\+1/\+1"),
    (
        "grow others",
        rf"put {N} \+1/\+1 counters?|\+1/\+1 counters? on|support \d|proliferate",
    ),
    ("pump itself", rf"{SELF} gets \+(\d+|x)|base power and toughness"),
    (
        "pump team",
        r"[a-z]s you control (?:get|have|gain)|each .*you control (?:gets|has|gains)|other .* (?:get|have|gain)\b",
    ),
    ("pump one", r"(?:creature|it|they).*\bgets? \+(\d+|x)"),
    ("shrink enemy", r"gets? -(\d+|x)|-1/-1 counter|loses all abilities"),
    (
        "gain keyword",
        r"with your choice of a|(?:gains?|has|have) (?:your choice|flying|haste|trample|first strike|double strike|vigil|lifelink|menace|deathtouch|reach|hexp|indes|protec|shroud|intim|fear|an ability|flashback|prowess|landwalk|shadow|horsemanship)",
    ),
    ("gain keyword", rf"{SELF} (?:gains|loses) [a-z ]+ until"),
    ("ignore defender", r"as though it didn't have defender"),
    (
        "force blocks",
        r"able to block .* do so|blocks? (?:it|this creature) .*if able|must be blocked",
    ),
    ("evasion", r"can't be blocked|can block only|can block an additional"),
    ("team cannot be blocked", r"can't block\b"),
    ("untap", r"\buntap\b"),
    # Interaction.
    (
        "damage creature",
        rf"deals? {N} damage (?:divided .*)?to (?:any|up to|target (?!player|opponent)|each (?:other )?creature|that creature|another|it)",
    ),
    (
        "damage creature",
        r"deals? (?:damage .*equal|that much damage).* (?:any|target|creature)|\bfights?\b",
    ),
    (
        "damage player",
        rf"deals? {N} damage|deals? (?:that much )?damage|(?:opponent|player)s? loses? {N}",
    ),
    (
        "destroy artifact",
        r"(?:destroy|exile) .*(?:artifact|enchantment|land|noncreature|vehicle|equipment)",
    ),
    (
        "remove creature",
        rf"(?:destroy|exile) .*{CREATURE_CARD}|sacrifices? (?:a|an)\b.*creature|destroy (?:it|that)",
    ),
    ("blink", r"exile .*return"),
    (
        "bounce",
        r"return .*to (?:its|their) owners?'s? hand|on (?:top|the bottom) of (?:its|their)",
    ),
    (
        "tap enemy",
        r"\btap (?:up to|target|all|each|another|an)|doesn't untap|don't untap|stun counter|detain|goad",
    ),
    ("counter spell", r"\bcounter (?:target|that|it)\b"),
    ("steal", r"gain control|exchange control"),
    (
        "protect",
        r"prevent|can't be countered|regenerate|phase|shield counter|can't be the target",
    ),
    ("gain life", rf"\bgains? (?:{N}|that much) life\b|\bgains? life\b"),
    ("tax", r"cost \{?\d.* more|can't (?:cast|gain|activate|attack)|enters? tapped"),
    ("poison", r"poison counter"),
    (
        "store counters",
        r"\bgets? (?:\{e\}|an experience)|put .*counters? on|remove .*counters? from",
    ),
    # Mana.
    ("make mana", r"\badds? (?:\{|one mana|two mana|x mana|an amount|an additional)"),
    ("cheaper", r"costs? .*less|without paying|as though it had flash|rather than pay"),
    ("transform", r"transform|becomes? |is (?:also )?an? "),
    ("copy", r"\bcop(?:y|ies)\b"),
)
EFFECTS = tuple((name, re.compile(p)) for name, p in EFFECTS)
# Only one of these describes a sentence. The first match wins.
FIRST_OF = (
    ("enters larger", "grow itself", "grow others"),
    ("enters larger", "cannot fight", "team cannot be blocked", "tax"),
    ("shrink itself", "shrink enemy"),
    ("pump itself", "pump team", "pump one"),
    ("pump team", "gain keyword"),
    ("damage creature", "lose life", "damage player"),
    ("destroy artifact", "remove creature"),
    ("fetch land", "search"),
    ("reanimate", "graveyard hate", "return card"),
    ("blink", "remove creature"),
    ("return your own", "bounce"),
    ("grow itself", "grow others", "store counters"),
    ("shrink itself", "shrink enemy", "store counters"),
    ("make creature", "store counters"),
    ("enters tapped", "tax"),
    ("cannot fight", "tap enemy"),
    ("tax", "gain life"),
    ("tap enemy", "store counters"),
    ("give away", "steal"),
    ("force blocks", "must attack"),
)


# What a cost asks for. Mana is an amount, the rest are yes or no.
PAYMENTS = (
    ("discard", re.compile(r"\bdiscard (?!this card)")),
    ("this card", re.compile(r"discard this card|exile this card")),
    ("sacrifice itself", re.compile(rf"sacrifice {SELF}")),
    ("sacrifice", re.compile(rf"sacrifice (?!{SELF})")),
    ("life", re.compile(r"\bpay .*life")),
    ("tap", re.compile(r"\{t\}")),
)
SYMBOL = re.compile(r"\{([^{}]+)\}")


def payments(cost):
    """Itemize a cost, such as {"mana": 2, "discard": 1}."""
    out = {name: 1 for name, pattern in PAYMENTS if pattern.search(cost)}
    if life := re.search(r"pay (\d+) life", cost):
        out["life"] = int(life[1])
    if "{x}" in cost:
        out["variable"] = 1
    symbols = [s for s in SYMBOL.findall(cost) if s not in ("t", "q", "e")]
    if mana := sum(int(s) if s.isdigit() else s != "x" for s in symbols):
        out["mana"] = mana
    return out


CLASSIC = frozenset(ABILITIES) - {"draw"}


@dataclass(frozen=True)
class Keyword:
    """A keyword and its level. `ward {2}` and `ward—discard a card` stay apart."""

    name: str
    level: int = 0
    pays: tuple = ()
    variable: bool = False


@dataclass(frozen=True)
class Core:
    when: str
    often: str
    effect: str
    amount: int = 1
    pays: tuple = ()
    variable: bool = False


def _keyword(part):
    if part in CLASSIC:
        return Keyword(part)
    if TYPECYCLING.match(part):
        name = "cycling"
    elif LANDWALK.fullmatch(part):
        name = "landwalk"
    elif part.startswith("hexproof from"):
        name = "protection"
    elif (match := KEYWORD.match(part)) and (
        match.end() == len(part) or part[match.end()] in " —{"
    ):
        name = match[0]
    else:
        return None
    level = re.match(re.escape(name) + r" (\d+)\b", part)
    pays = tuple(sorted(payments(part).items()))
    return Keyword(name, int(level[1]) if level else 0, pays, bool(OPEN.search(part)))


def keyword_line(line):
    """Return the keywords if the whole line holds nothing else, or None."""
    if '"' in line or (line.endswith(".") and "—" not in line):
        return None
    if ABILITY_WORD.match(line) and line.partition(" —")[0] not in KEYWORDS:
        return None
    if "—" in line and not re.search(r"[,;] [a-z]+—", line):
        # A keyword with a written cost, such as "ward—discard a card."
        found = [_keyword(line)] if KEYWORD.match(line.partition("—")[0]) else [None]
    else:
        found = [_keyword(p.strip()) for p in re.split(r"[,;] (?!and )", line)]
    return None if None in found else found


def _amount(name, match, sentence):
    """The number an effect depends on, and whether the card leaves it open.

    Tokens and size changes count total power and toughness, so two 1/1 tokens
    and one 2/2 token are the same amount.
    """
    words = [g for g in match.groups() if g]
    n = max([1, *(int(g) if g.isdigit() else NUMBERS.get(g, 0) for g in words)])
    if name == "damage creature" and "fight" in match[0]:
        return n, True
    if name == "make creature":
        sizes = TOKEN.findall(sentence)
        if not sizes:
            return n, True
        n = (
            sum(
                (int(c) if c.isdigit() else NUMBERS.get(c, 1)) * (int(p) + int(t))
                for c, p, t in sizes
            )
            or n
        )
    elif name in SIZE_CHANGES and (change := CHANGE.search(sentence)):
        n = max(1, sum(int(g) for g in change.groups() if g.isdigit()))
    return n, bool(OPEN.search(sentence))


def _effects(sentence):
    found = {}
    for name, pattern in EFFECTS:
        if name not in found and (match := pattern.search(sentence)):
            found[name] = _amount(name, match, sentence)
    for group in FIRST_OF:
        for extra in [n for n in group if n in found][1:]:
            del found[extra]
    return found


def _split(line):
    """Separate the trigger or cost from what the ability does."""
    head, colon, body = line.partition(": ")
    if colon and not head.startswith(("when", "at the", "if")):
        often = (
            ONCE
            if {"sacrifice itself", "this card"} & set(cost := payments(head))
            else REPEAT
        )
        return ("activated", often), tuple(sorted(cost.items())), body
    for name, often, pattern in TIMINGS:
        if match := pattern.match(line):
            _, comma, body = line[match.start() :].partition(", ")
            for prefix, payment in PAY_PREFIXES.items():
                if body.startswith(prefix):
                    return (
                        (name, often),
                        ((payment.kind, payment.amount),),
                        body.removeprefix(prefix),
                    )
            return (name, often), (), body if comma else line
    return ("always", STATIC), (), line


def read(text):
    """Return keywords, core facts and the sentences that stay unread."""
    keywords, cores, unread = [], [], []
    other_words = 0
    when, pays = None, ()
    for raw in REMINDER.sub("", normalize(text)).splitlines():
        line = " ".join(raw.split())
        if not line:
            continue
        if (names := keyword_line(line)) is not None:
            other_words += sum(
                len(part.split())
                for part in re.split("[,;]", line)
                if part.strip() not in CLASSIC
            )
            keywords += names
            continue
        other_words += len(line.split())
        # Choices and dice results belong to the ability above them.
        bullet = line.startswith("•") or DICE.match(line)
        line = ABILITY_WORD.sub("", DICE.sub("", line.lstrip("• ")))
        if bullet and when:
            body = line
        else:
            when, pays, body = _split(QUOTED.sub("an ability", line))
        for sentence in re.split(
            r"(?<=[.!]) |, then (?=scry |surveil |draw |create )", body
        ):
            found = _effects(sentence)
            cores += [Core(*when, name, n, pays, x) for name, (n, x) in found.items()]
            if not (found or FILLER.match(sentence) or MODAL.search(sentence)):
                unread.append(sentence)
    return {
        "keywords": keywords,
        "effects": cores,
        "unread": unread,
        "other_words": other_words,
    }


# These are the effects where the reader knows the units of the amount.
AMOUNTS = {
    "draw",
    "scry",
    "surveil",
    "damage creature",
    "damage player",
    "gain life",
    "make creature",
}


def describe_rules(text):
    """The same features for the catalogue, the generator and individual quotes.

    Price one occurrence of each distinct fact per card. Keep repeated or
    modal instructions in the trace, using the largest observed amount for
    the fit rather than assuming all choices are taken.
    """
    found = read(text)
    abilities = set()
    facts = {}
    unpriced = []

    def quantity(name, n):
        key = "amount: " + name
        facts[key] = max(facts.get(key, 0), n)

    for k in found["keywords"]:
        if k.name in CLASSIC:
            abilities.add(k.name)
            continue
        name = k.name
        cost = dict(k.pays)
        if k.variable:
            unpriced.append(name + " variable cost or level")
        elif name == "toxic" and k.level:
            quantity(name, k.level)
        elif name in ("ward", "cycling") and set(cost) == {"mana"}:
            quantity(name, cost["mana"])
        elif k.pays or k.level:
            unpriced.append(name + " cost or level")
            if name in ("ward", "cycling"):
                name += " " + "+".join(sorted(cost))
        facts["keyword: " + name] = 1
    for c in found["effects"]:
        name = c.effect
        facts[name] = 1
        facts[f"{c.often} / {name}"] = 1
        facts[f"{c.when}: {name}"] = 1
        if c.variable:
            unpriced.append(name + " variable amount")
            facts["variable: " + name] = 1
        elif name in AMOUNTS:
            quantity(name, c.amount)
        elif c.amount != 1:
            unpriced.append(name + " amount")
        for pay, n in c.pays:
            if pay == "variable":
                unpriced.append(name + " variable payment")
                continue
            key = "pay " + pay
            facts[key] = max(facts.get(key, 0), n)
            specific = f"{key} for {name}"
            facts[specific] = max(facts.get(specific, 0), n)
    if found["unread"]:
        facts["unread"] = 1
        unpriced.append("unread text")
    # Use length only where the reader failed. Known effects keep a common
    # presence indicator so rewriting a number cannot change the word charge.
    words = sum(len(line.split()) for line in found["unread"]) or int(bool(facts))

    def record(x):
        return {**asdict(x), "pays": dict(x.pays)}

    trace = {
        "keywords": [record(k) for k in found["keywords"]],
        "effects": [record(c) for c in found["effects"]],
        "unread": found["unread"],
        "other_words": found["other_words"],
        "unpriced": unpriced,
    }
    return sorted(abilities), words, facts, trace
