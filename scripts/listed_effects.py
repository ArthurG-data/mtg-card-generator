"""Paragraphs with one of the generator's listed effects, drawn from earlier print."""

import re
from collections import Counter, defaultdict
from random import Random

from generation.text_synthesizer import PAYLOAD_ABILITIES
from models.keywords_model import extract_creature_ability_flags
from models.vanilla_budget import mana
from scripts.audit_ability_distribution import tags
from scripts.audit_color_generation import color
from scripts.creature_ability_counts import describe
from scripts.own_triggers import COLLECTED, NEAR, Own, scale
from scripts.paragraph_bank import (
    ABILITY_WORD,
    BACKOFF,
    CLAUSE_SETS,
    ENTRY,
    Paragraph,
    does,
    lines,
    printed_case,
    split,
)

HAPPENS = tuple(kind for kind in COLLECTED if kind != "other")
COLOURS = {"white": "W", "blue": "U", "black": "B", "red": "R", "green": "G"}
# What a created creature is: its colours and its types. A token's type is not a
# reference to the creature types of the set.
TOKEN = re.compile(
    r"(\d+/\d+) ((?:(?:white|blue|black|red|green|colorless)(?: and )?)+) "
    r"((?!artifact )[a-z]+(?: (?!artifact )[a-z]+)?) ((?:artifact )?creature tokens?)",
    re.IGNORECASE,
)


def masked(text):
    """A paragraph with the colour and type of the creature it creates left out."""
    return TOKEN.sub(lambda m: f"{m.group(1)} made {m.group(4)}", text)


# Artifact tokens the rules define, which any set may create. An artifact creature
# may carry the same word as a subtype. That does not make it a creature type.
MADE = re.compile(
    r"(\bcreate [^.]*?)\b(?:treasure|food|clue)( tokens?\b)", re.IGNORECASE
)


def masked_wide(text):
    """`masked`, and the name of a defined artifact token the paragraph creates."""
    return MADE.sub(lambda m: f"{m.group(1)}made{m.group(2)}", masked(text))


def token_colours(text):
    """The colours of the creatures a paragraph creates."""
    return {
        COLOURS[word]
        for found in TOKEN.finditer(text)
        for word in found.group(2).lower().split()
        if word in COLOURS
    }


def named(text):
    """Token types in capitals, as the generator writes them."""
    return TOKEN.sub(
        lambda m: f"{m.group(1)} {m.group(2)} {m.group(3).title()} {m.group(4)}", text
    )


TRIGGERS = ("event", ENTRY)
# Triggers that happen once in the life of a creature. A clause printed on one of
# them is not moved to a trigger that can happen every turn, or the other way.
ONCE = ("enters", "dies")
# A clause that points back at its trigger cannot follow another trigger.
BACK = re.compile(
    r"\b(?:that|those|this way|if you do|when you do|instead|its|they|them|their)\b",
    re.IGNORECASE,
)
# "It" in a clause, the nouns it can point at, and what else a lead may name.
IT = re.compile(r"\b(?:it|it's)\b", re.IGNORECASE)
NOUN = re.compile(
    r"\b(?:creature|card|token|permanent|spell|land|artifact|enchantment|player"
    r"|opponent)s?\b",
    re.IGNORECASE,
)
# Leads that are two triggers in one, or that end the creature in another way.
MIXED = re.compile(r"\b(?:or dies|or blocks|leaves the battlefield)\b", re.IGNORECASE)
# A composed paragraph counts as often as its lead is kept, up to this.
COPIES = 5


def timing(paragraph):
    """The one timing of a trigger, or None."""
    found = {when for when, _ in paragraph.does}
    return next(iter(found)) if len(found) == 1 else None


def dangling(lead, clause):
    """Whether "it" in the clause has nothing to point at after this lead.

    A noun earlier in the clause is something to point at. So is the creature itself
    when the lead names it and nothing else.
    """
    found = IT.search(clause)
    if not found or NOUN.search(clause[: found.start()]):
        return False
    own = lead.lower().count("this creature") == 1
    return not own or bool(NOUN.search(lead.lower().replace("this creature", "")))


# What a lead waits for, and a clause that causes it. Such a trigger sets itself off.
FEEDS = tuple(
    (re.compile(lead), re.compile(clause))
    for lead, clause in (
        (r"\byou gain life\b", r"\byou gain \S+ life\b"),
        (r"(?<!this )\bcreatures? (?:you control )?enters\b", r"\bcreature tokens?\b"),
        (
            r"\bartifacts? (?:you control )?enters\b",
            r"\b(?:artifact|treasure|food|clue)\b[^.]*\btokens?\b",
        ),
        (r"\byou draw a card\b", r"\bdraws? \S+ cards?\b"),
        (r"\byou discard\b", r"\bdiscards? \S+ cards?\b"),
        (r"\bcounters? (?:is|are) put on\b", r"\bput \S+ \S+ counters?\b"),
        (r"\blands? (?:you control )?enters\b", r"\bonto the battlefield\b"),
        (r"\byou sacrifice\b", r"\bsacrifices? "),
    )
)


def feeds(lead, clause):
    """Whether the clause causes the event the lead waits for."""
    lead, clause = lead.lower(), clause.lower()
    return any(a.search(lead) and b.search(clause) for a, b in FEEDS)


# What a clause asks of the creature that only a creature on the battlefield can do.
PRESENT = re.compile(
    r"\b(?:it|this creature) (?:fights?|gets|gains)\b|\bhave it fight\b"
    r"|\bcounters? on (?:it|this creature)\b|\b(?:un)?tap (?:it|this creature)\b",
    re.IGNORECASE,
)


def gone(lead, clause):
    """Whether the clause needs the creature after the death the lead waits for."""
    return "this creature dies" in lead.lower() and bool(PRESENT.search(clause))


def side(lead, when):
    """How often a trigger happens: once, at a step of every turn, or on an event."""
    if when in ONCE:
        return "once"
    return "step" if lead.lower().startswith("at the beginning") else "event"


def twice(lead, clause):
    """Whether the clause limits to once a turn a trigger that a step already limits."""
    return lead.lower().startswith("at the beginning") and clause.lower().endswith(
        "this ability triggers only once each turn."
    )


def composed(leads, clauses, found, strict=False, lead_mv=False, costs=False):
    """Triggers made of a kept lead and the clause of another printed trigger.

    The pair of timing and effect must be in print, in as many sets as a clause
    pattern needs, and the whole must read back with the same listed effects.
    `strict` keeps a clause printed on an event off a trigger at a step of every
    turn, and the other way. It also drops a clause whose "it" has nothing to point
    at, a clause that needs the creature after its death, a limit of once a turn on
    a trigger at a step and a clause that causes what its lead waits for.
    `lead_mv` sets the composed trigger's mana value to at least the lowest
    printed mana value of its lead.
    """
    printed = defaultdict(set)
    for p in found:
        for pair in p.does:
            printed[pair].add(p.group)
    known = {pair for pair, groups in printed.items() if len(groups) >= CLAUSE_SETS}
    heads = Counter()
    lead_min = {}
    for p in leads:
        lead = split(p.kind, p.text)[0]
        if p.kind in TRIGGERS and timing(p) and not MIXED.search(lead):
            key = (p.kind, lead, timing(p))
            heads[key] += 1
            if key not in lead_min or p.mv < lead_min[key]:
                lead_min[key] = p.mv
    seen = {p.text for p in clauses} | {p.text for p in leads}
    out = []
    for p in clauses:
        if p.kind not in TRIGGERS or not timing(p):
            continue
        source, clause = split(p.kind, p.text)
        if BACK.search(clause) or clause.lower().startswith(("if ", "you may pay")):
            continue
        wanted = families(p.text)
        for (kind, lead, when), n in sorted(heads.items()):
            if (when in ONCE) != (timing(p) in ONCE):
                continue
            if strict and (
                side(lead, when) != side(source, timing(p))
                or dangling(lead, clause)
                or gone(lead, clause)
                or twice(lead, clause)
                or feeds(lead, clause)
            ):
                continue
            text = named(
                printed_case(f"{lead} {clause[0].lower()}{clause[1:]}", costs=costs)
            )
            if text in seen:
                continue
            desc = describe(text)
            pairs, unread = does(text)
            if (
                desc.kinds != (kind,)
                or unread
                or not pairs
                or families(text) != wanted
                or not set(pairs) <= known
                or {w for w, _ in pairs} != {when}
            ):
                continue
            seen.add(text)
            mv = max(p.mv, lead_min[kind, lead, when]) if lead_mv else p.mv
            made = Paragraph(kind, pairs, text, p.group, p.color, False, False, mv)
            out.extend([made] * min(COPIES, n))
    return out


def families(text):
    """The listed effects one paragraph carries."""
    return tuple(sorted(set(tags(text)).intersection(PAYLOAD_ABILITIES)))


def collect(rows):
    """Every printed paragraph with a listed effect, with its labels."""
    for r in rows:
        for line in lines(r["text"]):
            desc = describe(line)
            # A listed effect is something that happens: a trigger or an activation.
            if len(desc.kinds) != 1 or desc.kinds[0] not in HAPPENS:
                continue
            if not desc.payload:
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


def label(found):
    return " + ".join(found)


class Listed(Own):
    """Printed paragraphs by the listed effects they carry, drawn in the printed mix.

    The generator's choice of effect is kept. Its wording and its timing are drawn.
    """

    def __init__(self, found, kept, more=(), back_off=False):
        self.back_off = back_off
        self.mix = defaultdict(Counter)
        self.whole = defaultdict(Counter)
        for p in found:
            if at := families(p.text):
                self.mix[label(at), p.color][p.does] += 1
                self.whole[label(at)][p.does] += 1
        self.kept = defaultdict(list)
        self.entry = set()
        for p in (*kept, *more):
            if at := families(p.text):
                self.kept[label(at)].append(p)
                if p.kind == ENTRY:
                    self.entry.add(p.text)
        self.weights = {}
        self.status = Counter()

    def options(self, card, at):
        """Paragraphs the creature can pay for whose tokens are of its colours."""
        colours = set(card["colors"])
        return [
            p for p in super().options(card, at) if token_colours(p.text) <= colours
        ]

    def pick(self, card, at, key, used=()):
        """A paragraph that does what print would do with these effects, or None.

        What it does is drawn from the whole printed mix, whether or not a kept
        paragraph does it. So the kept paragraphs never take the share of the others.
        """
        mv, pips = mana(card["mana_cost"])
        group = color(pips)
        local, whole = self.mix[at, group], self.whole[at]
        if not whole:
            self.status[f"{at}: not in print"] += 1
            return None
        choices = sorted(whole)
        weights = [
            (local[d] + BACKOFF * whole[d] / whole.total()) * scale(d, self.weights)
            for d in choices
        ]
        found = Random(f"{key}:does").choices(choices, weights=weights)[0]
        options = [p for p in self.options(card, at) if p.text not in used]
        fit = [p for p in options if p.does == found]
        if not fit and self.back_off:
            fit = self.part(options, found, dict(zip(choices, weights)), key)
            if fit:
                self.status[f"{at}: wrote a part of it"] += 1
        if not fit:
            self.status[f"{at}: no kept paragraph does it"] += 1
            return None
        self.status[f"{at}: drawn"] += 1
        if near := [p for p in fit if abs(p.mv - mv) <= NEAR]:
            fit = near
        if own := [p for p in fit if p.color == group or p.color in card["colors"]]:
            fit = own
        return self.worded(fit, at, key)

    @staticmethod
    def part(options, found, weights, key):
        """Paragraphs that do the largest part of what was drawn, and nothing else.

        Print's rarer paragraphs often do one common thing and one more. When no
        kept paragraph does it all, one that does the common thing keeps the timing
        and the effect in their printed share.
        """
        wanted = set(found)
        parts = {p.does for p in options if p.does and set(p.does) < wanted}
        if not parts:
            return []
        size = max(len(d) for d in parts)
        largest = sorted(d for d in parts if len(d) == size)
        chosen = Random(f"{key}:part").choices(
            largest, weights=[weights.get(d, 0) or 1e-9 for d in largest]
        )[0]
        return [p for p in options if p.does == chosen]

    def rewrite(self, card, changed, key):
        """The creature with each paragraph that carries a listed effect drawn again."""
        offset = int(bool(card["keywords"]))
        rows = changed["oracle_text"].splitlines()
        before = describe(changed["oracle_text"])
        self.status["creatures"] += 1
        # Print does not give one creature two triggers on its own entry.
        entered = {i for i, row in enumerate(rows) if "entry" in describe(row).kinds}
        used = set(rows)
        for i in range(offset, len(rows)):
            found = families(rows[i])
            if not found or len(describe(rows[i]).kinds) != 1:
                continue
            self.status["paragraphs"] += 1
            barred = self.entry if entered - {i} else set()
            new = self.pick(card, label(found), f"{key}:listed:{i}", used | barred)
            if new is None:
                continue
            trial = [*rows[:i], new, *rows[i + 1 :]]
            after = describe("\n".join(trial))
            seen = extract_creature_ability_flags("\n".join(trial))
            if (
                not after.payload
                or after.evergreen != before.evergreen
                or len(after.kinds) != len(before.kinds)
                or any(seen.get(tag) != 1 for tag in found)
            ):
                self.status["kept the generator's paragraph"] += 1
                continue
            rows = trial
            used.add(new)
            if new in self.entry:
                entered.add(i)
            else:
                entered.discard(i)
            self.status["rewritten"] += 1
        text = "\n".join(rows)
        seen = extract_creature_ability_flags(text)
        kept = [a for a in changed["abilities"] if seen.get(a) == 1]
        self.status["tags dropped"] += len(changed["abilities"]) - len(kept)
        return dict(changed, oracle_text=text, abilities=kept)
