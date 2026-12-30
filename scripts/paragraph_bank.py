"""Fill paragraphs taken from earlier print, drawn in the printed mix of what they do."""

import re
from collections import Counter, defaultdict
from random import Random
from typing import NamedTuple

from models.mechanics import normalize
from models.rules_core import (
    ABILITY_WORD,
    CLASSIC,
    REMINDER,
    describe_rules,
    keyword_line,
)
from models.vanilla_budget import mana
from scripts.audit_color_generation import color
from scripts.audit_creature_ability_counts import Fill
from scripts.creature_ability_counts import describe

# Wording before 2016 still carries regeneration and other retired rules.
WINDOW = 2016
LEAD_SETS = 3
CLAUSE_SETS = 2
# Pooled observations added to a colour's own counts, as the count pilot does.
BACKOFF = 20
KINDS = ("activation", "event", "other")
# An entry trigger. The count pilot never fills one, so the bank leaves it out.
ENTRY = "entry"
# Cycling or discarding the card. The creature would need that rule as well.
HAND = "leaves hand"
GRANTED = sorted(
    CLASSIC | {"indestructible", "hexproof", "ward"}, key=len, reverse=True
)
KEYWORD = re.compile(r"\b(?:" + "|".join(map(re.escape, GRANTED)) + r")\b")
BOOST = re.compile(r"[+-]\d+/[+-]\d+")
NUMBER = re.compile(r"\d+|\b(?:a|an|one|two|three|four|five|six|seven)\b")
SYMBOL = re.compile(r"\{([^{}]*)\}")
PAYABLE = re.compile(r"[wubrgxt]|\d+")
CONDITION = r"(?:as long as|during) [^,.]+"
LEADING = re.compile(rf"({CONDITION}), (.*)")
TRAILING = re.compile(rf"(.*?) ({CONDITION})\.$")
SENTENCE = re.compile(r"(^|[.:] )([a-z])")
# Words after a comma in an activation cost, such as "{1}, Sacrifice ...:".
COST_WORD = re.compile(r"(, )([a-z])")
# Subtypes that print capitalises and that a paragraph may name on any card.
NAMES = re.compile(
    r"\b(?:plains|island|swamp|mountain|forest|equipment|aura|vehicle|treasure|food"
    r"|clue)s?\b"
)


class Paragraph(NamedTuple):
    kind: str
    does: tuple
    text: str
    group: str
    color: str
    word: bool
    unread: bool
    # Mana value of the creature it was printed on.
    mv: int = 0


def lines(text):
    """Rules paragraphs of one card, without reminders and keyword lines."""
    for raw in REMINDER.sub("", normalize(text)).splitlines():
        line = " ".join(raw.split())
        if line and keyword_line(line) is None:
            yield line


def does(text):
    """The timing and effect pairs the package reader finds, and whether all is read."""
    trace = describe_rules(text)[3]
    found = tuple(sorted({(e["when"], e["effect"]) for e in trace["effects"]}))
    return found, bool(trace["unread"])


def collect(rows, kinds=KINDS):
    """Every paragraph that could fill a slot, with its labels."""
    for r in rows:
        for line in lines(r["text"]):
            desc = describe(line)
            if len(desc.kinds) != 1 or desc.kinds[0] not in kinds or desc.payload:
                continue
            found, unread = does(line)
            yield Paragraph(
                desc.kinds[0],
                found,
                line,
                r["set"],
                r["color"],
                bool(ABILITY_WORD.match(line)),
                unread,
                int(r.get("mv", 0)),
            )


def split(kind, text):
    """The cost, trigger or condition of a paragraph, and what it then says."""
    text = ABILITY_WORD.sub("", text)
    if kind == "activation":
        lead, _, clause = text.partition(": ")
        return lead + ":", clause
    if kind in ("event", ENTRY):
        lead, _, clause = text.partition(", ")
        return lead + ",", clause
    if found := LEADING.match(text):
        return found.group(1) + ",", found.group(2)
    if found := TRAILING.match(text):
        return found.group(2) + ",", found.group(1) + "."
    return "", text


def pattern(clause):
    """A clause with its keywords, boosts and numbers masked."""
    clause = re.sub(r"^it ", "this creature ", clause)
    return NUMBER.sub("N", BOOST.sub("BOOST", KEYWORD.sub("KEYWORD", clause)))


def cost_pattern(lead):
    """A cost with its colour masked. One red mana and one black mana are one lead."""
    return re.sub(r"\{[wubrg]\}", "{C}", lead)


def creature_type(text, types):
    """Whether the text names a creature type, in the singular or the plural."""
    words = set(re.findall(r"[a-z]+", text))
    return any(
        w in types or (w.endswith("s") and w[:-1] in types) or w in PLURALS
        for w in words
    )


PLURALS = frozenset(
    ("elves", "wolves", "dwarves", "werewolves", "fungi", "mercenaries")
)


def symbols(text):
    return SYMBOL.findall(text)


def printed_case(text, costs=False):
    """Sentence case and upper case symbols, as the generator writes rules.

    `costs` also capitalises cost words after a comma before ": ".
    """
    text = SENTENCE.sub(lambda m: m.group(1) + m.group(2).upper(), text)
    if costs and ": " in text:
        cost, sep, body = text.partition(": ")
        text = COST_WORD.sub(lambda m: m.group(1) + m.group(2).upper(), cost) + sep + body
    text = NAMES.sub(lambda m: m.group(0).capitalize(), text)
    return SYMBOL.sub(lambda m: "{" + m.group(1).upper() + "}", text)


def portable(found, types, payload=False, mask=None, lead_sets=LEAD_SETS, costs=False):
    """Paragraphs that can move to another card, and why the others cannot.

    `payload` says whether the paragraphs carry one of the generator's listed effects.
    `mask` may hide words that say nothing about the card a paragraph is on, before
    the paragraph is compared with others and searched for a creature type.
    """
    found = list(found)
    leads, clauses = defaultdict(set), defaultdict(set)
    parts = []
    shown = [mask(p.text) if mask else p.text for p in found]
    for p, text in zip(found, shown, strict=True):
        lead, clause = split(p.kind, text)
        key = (p.kind, cost_pattern(lead)), (p.kind, pattern(clause))
        leads[key[0]].add(p.group)
        clauses[key[1]].add(p.group)
        parts.append(key)
    kept, dropped = [], Counter()
    for p, text, (lead, clause) in zip(found, shown, parts, strict=True):
        if p.unread or not p.does:
            reason = "unread text"
        elif p.word:
            reason = "ability word"
        elif "~" in p.text:
            reason = "card name"
        elif not all(PAYABLE.fullmatch(s) for s in symbols(p.text)):
            reason = "other symbol"
        elif creature_type(text, types):
            reason = "creature type"
        elif any(when == HAND for when, _ in p.does):
            reason = "trigger from the hand"
        elif len(leads[lead]) < lead_sets:
            reason = "rare lead"
        elif len(clauses[clause]) < CLAUSE_SETS:
            reason = "rare clause"
        else:
            written = printed_case(p.text, costs=costs)
            again = describe(written)
            same = does(written) == (p.does, False)
            if again.kinds == (p.kind,) and again.payload == payload and same:
                kept.append(p._replace(text=written))
                continue
            reason = "reads back differently"
        dropped[reason] += 1
    return kept, dropped


def coverage(found, kept):
    """Share of the printed mix, by kind, whose effects a kept paragraph can write."""
    out = {}
    for kind in KINDS:
        mix = Counter(p.does for p in found if p.kind == kind)
        have = Counter(p.does for p in kept if p.kind == kind)
        total = mix.total() or 1
        out[kind] = {
            "paragraphs": total,
            "kept": have.total(),
            "distinct": len({p.text for p in kept if p.kind == kind}),
            "effects": len(mix),
            "effects_kept": len(have),
            "mix_covered": round(100 * sum(mix[d] for d in have) / total, 1),
            "top": [
                {
                    "does": [" / ".join(pair) for pair in d],
                    "printed": n,
                    "share": round(100 * n / total, 1),
                    "kept": have[d],
                }
                for d, n in mix.most_common(12)
            ],
        }
    return out


class Bank(Fill):
    """The count pilot's fill, with its three fixed templates replaced by print."""

    def __init__(self, train, found, kept):
        super().__init__(train)
        self.mix = defaultdict(Counter)
        self.whole = defaultdict(Counter)
        for p in found:
            self.mix[p.kind, p.color][p.does] += 1
            self.whole[p.kind][p.does] += 1
        self.kept = defaultdict(lambda: defaultdict(Counter))
        self.own = defaultdict(Counter)
        for p in kept:
            self.kept[p.kind][p.does][p.text] += 1
            self.own[p.color][p.text] += 1
        self.status = Counter()
        # Draws by the creature's colour, and those with no paragraph of that colour.
        self.asked = Counter()
        self.borrowed = Counter()

    def options(self, card, kind):
        """Kept paragraphs the creature can pay for that add something to it."""
        colours = {c.lower() for c in card["colors"]}
        held = {k.lower() for k in card["keywords"]}
        out = {}
        for found, texts in self.kept[kind].items():
            fit = [
                t
                for t in sorted(texts)
                if {s.lower() for s in symbols(t)} & set("wubrg") <= colours
                and not held & set(KEYWORD.findall(t.lower()))
            ]
            if fit:
                out[found] = fit
        return out

    def paragraph(self, card, kind, key):
        options = self.options(card, kind)
        if not options:
            return None
        group = color(mana(card["mana_cost"])[1])
        local, whole = self.mix[kind, group], self.whole[kind]
        choices = sorted(options)
        weights = [local[d] + BACKOFF * whole[d] / whole.total() for d in choices]
        found = Random(f"{key}:does").choices(choices, weights=weights)[0]
        texts = options[found]
        own = [self.own[group][t] for t in texts]
        self.asked[group] += 1
        if not any(own):
            self.borrowed[group] += 1
            own = [self.kept[kind][found][t] for t in texts]
        return Random(f"{key}:text").choices(texts, weights=own)[0]

    def draw(self, card, used, key):
        kind, line = super().draw(card, used, key)
        if kind not in KINDS:
            return kind, line
        text = self.paragraph(card, kind, key)
        if text is None:
            self.status["no paragraph fits"] += 1
            return kind, line
        self.status["drawn"] += 1
        return kind, text
