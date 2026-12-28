"""Study-only reader and forecasts for what accompanies a creature's known effect."""

import re
from collections import Counter, defaultdict
from typing import NamedTuple

import numpy as np
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import LogisticRegression

from generation.text_synthesizer import PAYLOAD_ABILITIES
from models.mana_layers import ability_text
from models.mechanics import normalize
from models.rules_core import (
    ABILITY_WORD,
    DICE,
    MODAL,
    QUOTED,
    REMINDER,
    keyword_line,
    read,
)
from scripts.audit_ability_distribution import tags
from scripts.audit_color_generation import color
from scripts.creature_ability_counts import KEYS, describe
from scripts.linked_creature_effects import split

RELATIONS = ("carrier", "linked", "apart")
OUTCOMES = ("mechanic", "paragraphs", "abilities")
FITS = ("independent", "pooled", "effect", "slot", "list", "density", "set")
# The first two fits are single frequencies. "set" drops the card's own inputs.
INPUTS = {
    "effect": ("effect",),
    "slot": ("effect", "slot"),
    "list": ("effect", "slot", "list"),
    "density": ("effect", "slot", "list", "density"),
    "set": ("list", "density"),
}
WINDOWS = ("history", "recent")
METHODS = tuple((w, f) for w in WINDOWS for f in FITS)
PERIODS = (2020, 2022, 2024)
# How another paragraph names a mechanic when it does not repeat the keyword.
ALIASES = {
    "cycling": "cycl",
    "kicker": "kick",
    "multikicker": "kick",
    "disguise": "face up|face-down",
    "morph": "face up|face-down",
    "megamorph": "face up|face-down",
    "start your engines!": "max speed",
    "foretell": "foret",
    "training": "trains",
}
# A token's keywords and quoted abilities describe the token, not this card.
TOKEN = re.compile(r'"[^"]*"|\btokens? with [^.]*')


class Mechanic(NamedTuple):
    name: str
    relation: str


class Reading(NamedTuple):
    effects: tuple
    mechanics: tuple
    paragraphs: int
    abilities: int
    compound: bool
    modal: bool
    unread: tuple

    @property
    def relation(self):
        """The closest tie between any named mechanic and the rest of the card."""
        found = {m.relation for m in self.mechanics}
        return next((r for r in RELATIONS if r in found), None)

    @property
    def route(self):
        """How a card with a known effect reaches two abilities, if it does."""
        if self.abilities < 2:
            return "single"
        if self.paragraphs < 2:
            return "mechanic"
        return "both" if self.mechanics else "paragraphs"


def effects(text):
    found = set(tags(text))
    return tuple(k for k in PAYLOAD_ABILITIES if k in found)


def refers(name, line):
    stem = ALIASES.get(name, re.escape(name.removesuffix("e")))
    return re.search(rf"\b(?:{stem})", TOKEN.sub("", line))


def compound(line):
    """Two effect tags after the trigger or cost of one instruction."""
    line = ABILITY_WORD.sub("", QUOTED.sub("", line))
    parsed = split(line)
    return len(effects(parsed[2] if parsed else line)) > 1


def reading(text):
    """Counts follow the ability count study. Relations and compounds are new."""
    desc = describe(text)
    residual = ability_text(text)
    named, bodies = [], []
    for raw in REMINDER.sub("", normalize(residual)).splitlines():
        line = " ".join(raw.replace("~", "this creature").split())
        if not line or line.startswith("•") or DICE.match(line):
            continue
        keys = keyword_line(line)
        if keys is None:
            bodies.append(line)
            continue
        carried = bool(effects(line))
        named += [(k.name, carried) for k in keys if k.name not in KEYS]
    mechanics = tuple(
        Mechanic(
            name,
            "carrier"
            if carried
            else "linked"
            if any(refers(name, b) for b in bodies)
            else "apart",
        )
        for name, carried in named
    )
    return Reading(
        effects(residual),
        mechanics,
        desc.narrow,
        desc.state[0],
        any(compound(b) for b in bodies),
        any(MODAL.search(b) for b in bodies),
        tuple(read(residual)["unread"]),
    )


def observed(seen):
    return bool(seen.mechanics), seen.paragraphs == 2, seen.abilities == 2


def rows(cards):
    """Add each reading and what the other creatures in the same set show."""
    made = [dict(c, color=color(c["pips"]), seen=reading(c["text"])) for c in cards]
    groups = defaultdict(list)
    for r in made:
        groups[r["set"]].append(r)
    for group in groups.values():
        names = Counter(n for r in group for n in {m.name for m in r["seen"].mechanics})
        carriers = sum(bool(r["seen"].mechanics) for r in group)
        for r in group:
            own = {m.name for m in r["seen"].mechanics}
            # Leave this card out of its own set's list and rate.
            r["listed"] = sum(n > (name in own) for name, n in names.items())
            rate = (carriers - bool(own) + 0.5) / len(group)
            r["density"] = float(np.log(rate / (1 - rate)))
    return made


def features(r, fit):
    x = {}
    inputs = INPUTS[fit]
    if "effect" in inputs:
        x["effect"] = r["seen"].effects[0]
    if "slot" in inputs:
        x.update(mana=str(min(6, r["mv"])), rarity=r["rarity"], color=r["color"])
    if "list" in inputs:
        x.update(listed=float(r["listed"] > 0), size=float(np.log1p(r["listed"])))
    if "density" in inputs:
        x["density"] = r["density"]
    return x


def training(rows, year, fit, window):
    """Earlier designs only. The independent rate ignores whether a card has an effect."""
    start = year - 4 if window == "recent" else 0
    return [
        r
        for r in rows
        if start <= r["year"] < year and (fit == "independent" or r["seen"].effects)
    ]


class Companion:
    """One yes or no outcome, as a frequency or a regularized regression."""

    def __init__(self, train, fit, outcome):
        self.fit = fit
        y = [observed(r["seen"])[OUTCOMES.index(outcome)] for r in train]
        self.rate = float(np.mean(y))
        self.model = None
        if fit in INPUTS and 0 < self.rate < 1:
            self.vec = DictVectorizer()
            x = self.vec.fit_transform(features(r, fit) for r in train)
            self.model = LogisticRegression(C=0.5, max_iter=500, tol=1e-7).fit(x, y)

    def predict(self, test):
        if self.model is None:
            return np.full(len(test), self.rate)
        x = self.vec.transform(features(r, self.fit) for r in test)
        return self.model.predict_proba(x)[:, 1]


def forecasts(rows, year):
    """Probabilities by method and outcome for the two years starting at `year`."""
    test = [r for r in rows if year <= r["year"] < year + 2 and r["seen"].effects]
    probs = np.array(
        [
            [
                Companion(training(rows, year, fit, window), fit, o).predict(test)
                for o in OUTCOMES
            ]
            for window, fit in METHODS
        ]
    )
    truth = np.array([observed(r["seen"]) for r in test], float).T
    return test, probs, truth
