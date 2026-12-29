"""The generator's own trigger paragraphs, redrawn from earlier print."""

import re
from collections import Counter, defaultdict
from random import Random

from generation.text_synthesizer import TRIGGER_ABILITIES
from models.keywords_model import extract_creature_ability_flags
from models.vanilla_budget import mana
from scripts.audit_color_generation import color
from scripts.creature_ability_counts import describe
from scripts.paragraph_bank import BACKOFF, ENTRY, KEYWORD, KINDS, symbols

# The trigger each of the generator's tags writes, as the package reader names it.
ROLES = {
    "self_etb": "enters",
    "attack": "attacks",
    "dies": "dies",
    "other_etb": "event",
    "activated": "activated",
}
COLLECTED = (ENTRY, *KINDS)
# The timings a paragraph of each kind may have to replace one of those triggers.
TIMINGS = {
    ENTRY: ("enters",),
    "activation": ("activated",),
    "event": ("attacks", "dies", "event"),
}
# A paragraph is near a slot when its creature's mana value differs by at most this.
NEAR = 1
# The one effect the generator writes for each colour when a trigger has none.
FIXED = re.compile(
    r"(?:tap target creature an opponent controls(?: and put a stun counter on it)?"
    r"|each opponent loses \d life"
    r"|this creature deals \d damage to each opponent"
    r"|target creature you control gets \+\d/\+\d until end of turn"
    r"|untap another target artifact you control)\.$",
    re.IGNORECASE,
)

# Actions and states that need a set built around them. The lead of an entry
# trigger is the same in every set, so recurrence alone does not catch these.
SET_WORDS = re.compile(
    r"\b(?:explores?|proliferate|support \d|monarch|initiative|kicked|amass"
    r"|investigates?|connives?|adapt|bolster|manifests?|exert|populate|venture"
    r"|goad|learn|incubate|discover|energy|cycles?|cycling|crews?|saddles?|foretell"
    r"|day|night|party|monstrous|renowned)\b"
)
OWN_COUNTERS = re.compile(r"\bits counters\b")


def standalone(kept):
    """Kept paragraphs that need no set mechanic and no counters of their own card."""
    out, dropped = [], Counter()
    for p in kept:
        text = p.text.lower()
        if SET_WORDS.search(text):
            dropped["set mechanic"] += 1
        elif OWN_COUNTERS.search(text):
            dropped["its own counters"] += 1
        else:
            out.append(p)
    return out, dropped


def scale(does, weights):
    """The weight of a paragraph: the geometric mean over its timing and effect pairs.

    A pair without a weight of its own takes the weight of its effect.
    """
    found = sorted(set(does))
    product = 1.0
    for pair in found:
        product *= weights.get(pair, weights.get(pair[1], 1.0))
    return product ** (1 / len(found)) if found else 1.0


def role(paragraph, allowed=TIMINGS):
    """The trigger a printed paragraph can stand in for, if it has one timing."""
    timings = {when for when, _ in paragraph.does}
    if len(timings) == 1:
        (when,) = timings
        if when in allowed.get(paragraph.kind, ()):
            return when
    return None


def written(card, target):
    """The tag behind each paragraph after the count pilot's change. Fills are None."""
    triggers = [k for k in TRIGGER_ABILITIES if k in card["abilities"]]
    if describe(card["oracle_text"]).state == target:
        return triggers
    n, entry = target
    out = ["self_etb"] if entry else []
    for tag in triggers:
        if tag != "self_etb" and len(out) < n:
            out.append(tag)
    return out + [None] * (n - len(out))


class Memory:
    """The paragraphs already written in the set that is being drawn.

    A key starts with the seed of the set and the position of the creature.
    """

    def __init__(self):
        self.place = None
        self.texts = set()

    def of(self, key):
        seed, pos = key.split(":")[:2]
        place = (seed, int(pos))
        if self.place is None or seed != self.place[0] or place[1] < self.place[1]:
            self.texts = set()
        self.place = place
        return self.texts


class Own:
    """Printed paragraphs by the trigger they replace, drawn in the printed mix."""

    # A shared Memory keeps a set from printing one paragraph twice. Off by default.
    memory = None

    def __init__(self, found, kept, allowed=TIMINGS):
        self.mix = defaultdict(Counter)
        self.whole = defaultdict(Counter)
        for p in found:
            if at := role(p, allowed):
                self.mix[at, p.color][p.does] += 1
                self.whole[at][p.does] += 1
        self.kept = defaultdict(list)
        for p in kept:
            if at := role(p, allowed):
                self.kept[at].append(p)
        # Fitted weights by effect. Without them the printed mix is drawn as it is.
        self.weights = {}
        self.status = Counter()

    def options(self, card, at):
        """Kept paragraphs the creature can pay for that add something to it."""
        colours = {c.lower() for c in card["colors"]}
        held = {k.lower() for k in card["keywords"]}
        return [
            p
            for p in self.kept[at]
            if {s.lower() for s in symbols(p.text)} & set("wubrg") <= colours
            and not held & set(KEYWORD.findall(p.text.lower()))
        ]

    def draw(self, card, tag, key):
        """A paragraph for one of the generator's tags, or None when none fits."""
        return self.pick(card, ROLES[tag], f"{key}:{tag}")

    def pick(self, card, at, key, used=()):
        """A paragraph for one trigger that the card does not have yet, or None."""
        fit = [p for p in self.options(card, at) if p.text not in used]
        if not fit:
            self.status[f"{at}: no paragraph fits"] += 1
            return None
        self.status[f"{at}: drawn"] += 1
        mv, pips = mana(card["mana_cost"])
        if near := [p for p in fit if abs(p.mv - mv) <= NEAR]:
            fit = near
        else:
            self.status[f"{at}: no paragraph near the mana value"] += 1
        group = color(pips)
        if own := [p for p in fit if p.color == group or p.color in card["colors"]]:
            fit = own
        else:
            self.status[f"{at}: printed in another colour"] += 1
        local, whole = self.mix[at, group], self.whole[at]
        choices = sorted({p.does for p in fit})
        weights = [
            (local[d] + BACKOFF * whole[d] / whole.total()) * scale(d, self.weights)
            for d in choices
        ]
        found = Random(f"{key}:does").choices(choices, weights=weights)[0]
        return self.worded([p for p in fit if p.does == found], at, key)

    def worded(self, fit, at, key):
        """One wording among paragraphs that do the same thing.

        A set memory asks for a wording the set does not have yet. The effect is
        already drawn, so the memory does not change how often it is written.
        """
        written = self.memory.of(key) if self.memory else None
        if written:
            if fresh := [p for p in fit if p.text not in written]:
                fit = fresh
            else:
                self.status[f"{at}: repeated within the set"] += 1
        texts = Counter(p.text for p in fit)
        choices = sorted(texts)
        text = Random(f"{key}:text").choices(
            choices, weights=[texts[t] for t in choices]
        )[0]
        if written is not None:
            written.add(text)
        return text

    def redraw(self, card, changed, target, key):
        """The changed creature with each of its own triggers drawn from print."""
        offset = int(bool(card["keywords"]))
        lines = changed["oracle_text"].splitlines()
        tags = written(card, target)
        if len(lines) - offset != len(tags):
            self.status["other structure"] += 1
            return changed
        for i, tag in enumerate(tags, offset):
            if tag is None:
                continue
            self.status["own paragraphs"] += 1
            self.status["fixed effects"] += bool(FIXED.search(lines[i]))
            if new := self.draw(card, tag, key):
                lines[i] = new
        text = "\n".join(lines)
        before, after = describe(changed["oracle_text"]), describe(text)
        if (
            after.state != before.state
            or after.payload
            or after.evergreen != before.evergreen
        ):
            raise ValueError((before, after, text))
        # A redrawn trigger may fire on another event than the tag names. The
        # generator's validator wants every tag found in the text.
        seen = extract_creature_ability_flags(text)
        tags = [a for a in changed["abilities"] if seen.get(a) == 1]
        self.status["tags dropped"] += len(changed["abilities"]) - len(tags)
        return dict(changed, oracle_text=text, abilities=tags)
