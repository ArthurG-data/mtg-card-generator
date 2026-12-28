"""Study-only forecasts for creature instructions conditional on a known effect."""

import re
from collections import Counter
from typing import NamedTuple

import numpy as np
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import LogisticRegression

from models.mana_layers import ability_text
from models.mechanics import normalize
from models.rules_core import (
    ABILITY_WORD,
    MODAL,
    NUMBERS,
    QUOTED,
    REMINDER,
    N,
    keyword_line,
)
from scripts.audit_ability_distribution import tags
from scripts.audit_color_generation import color
from scripts.audit_draw_variants import AFTER, CAST, COST, GATE
from scripts.effect_text import ENTER, RULES

# Only explicit actions with an identifiable amount. Count tokens, not token stats.
ACTIONS = {
    "draw": RULES["draw"],
    "tokens": re.compile(rf"\bcreate (?:up to )?{N} [^.]*?\bcreature tokens?\b"),
    "counters": re.compile(rf"\bput {N} \+1/\+1 counters? on\b"),
    "lifegain": re.compile(rf"\b(?:you )?gain {N} life\b"),
    "scry_surveil": re.compile(r"\b(?:scry|surveil) (\d+|x)\b"),
}
TIMES = ("self_etb", "dies", "attack", "other_etb", "activated", "other")
GATES = ("plain", "conditional", "paid")
AMOUNTS = ("1", "2", "3+", "variable")
METHODS = ("separate", "effect", "timing", "prerequisites", "quantity")
DRAFTS = ("current", *METHODS[2:])


class Slot(NamedTuple):
    effect: str
    color: str
    rarity: str
    mana: int


class Rule(NamedTuple):
    when: str
    gate: str
    amount: str


def slot(row, effect):
    return Slot(effect, color(row["pips"]), row["rarity"], min(6, row["mv"]))


def split(line):
    """Keep the cost and event separate from the instruction being predicted."""
    if ENTER.match(line):
        return "self_etb", "", line.partition(", ")[2]
    if line.startswith(("when ", "whenever ", "at ")):
        head, sep, body = line.partition(", ")
        if not sep:
            return None
        when = "other"
        if re.fullmatch(r"when(?:ever)? this creature dies", head):
            when = "dies"
        elif re.fullmatch(r"when(?:ever)? this creature attacks", head):
            when = "attack"
        elif "other_etb" in tags(head) and "this creature or another" not in head:
            when = "other_etb"
        return when, "", body
    head, sep, body = line.partition(": ")
    if sep and ("{" in head or head.startswith(("sacrifice ", "discard ", "pay "))):
        return "activated", head, body
    return None


def instructions(text):
    """Yield at most one observation per distinct family per paragraph."""
    raw = REMINDER.sub("", normalize(ability_text(text))).replace("~", "this creature")
    extra = any(
        x.startswith(CAST) and not x.startswith(CAST + "you may ")
        for x in raw.splitlines()
    )
    for line in raw.splitlines():
        line = ABILITY_WORD.sub("", " ".join(QUOTED.sub("ability", line).split()))
        if not line or MODAL.search(line) or keyword_line(line) is not None:
            continue
        parsed = split(line)
        if not parsed:
            continue
        when, head, body = parsed
        for effect, pattern in ACTIONS.items():
            match = pattern.search(body)
            if not match:
                continue
            before, after = body[: match.start()], body[match.end() :]
            if re.search(
                r"\b(?:opponent|player|they|would|can't|to|whenever you|if you|when you|don't) $",
                before,
            ):
                continue
            if effect == "draw" and (
                AFTER.match(after) or "loot_rummage" in tags(line)
            ):
                continue
            paid = (
                (when == "self_etb" and extra)
                or COST.search(before)
                or re.search(r"\b(?:sacrifice|discard|pay|exile)\b", head)
            )
            gated = (
                GATE.search(before)
                or re.match(r" (?:if|unless|for each)\b", after)
                or "activate only if" in after
            )
            gate = "paid" if paid else "conditional" if gated else "plain"
            word = match[1]
            n = int(word) if word.isdigit() else NUMBERS.get(word)
            amount = (
                "variable"
                if not n or "for each" in body or "equal to" in body
                else "3+"
                if n >= 3
                else str(n)
            )
            yield effect, Rule(when, gate, amount)


def features(part, method, x, when=None, gate=None):
    """Only already chosen components can predict the next component."""
    fields = {"color": x.color, "rarity": x.rarity}
    if part != "when" or method != "separate":
        fields["effect"] = x.effect
        fields["effect_color"] = x.effect + x.color
    if part != "when" or method in METHODS[2:]:
        fields["mana"] = str(x.mana)
        fields["effect_band"] = x.effect + ("low" if x.mana <= 2 else "high")
    if (part == "gate" and method in METHODS[3:]) or (
        part == "amount" and method == "quantity"
    ):
        fields.update(when=when, pair=x.effect + when)
        if part == "amount":
            fields["gate"] = gate
    return fields


class Distribution:
    """Regularized multinomial fit with a small uniform floor for unseen levels."""

    def __init__(self, rows, part, method, levels):
        self.part, self.method, self.levels = part, method, levels
        self.vec = DictVectorizer()
        design = self.vec.fit_transform(
            features(part, method, x, y.when, y.gate) for x, y in rows
        )
        self.fit = LogisticRegression(C=0.5, max_iter=500, tol=1e-6).fit(
            design, [getattr(y, part) for _, y in rows]
        )
        self.index = [levels.index(k) for k in self.fit.classes_]

    def predict(self, inputs):
        design = self.vec.transform(
            features(self.part, self.method, *args) for args in inputs
        )
        out = np.full((len(inputs), len(self.levels)), 0.001 / len(self.levels))
        out[:, self.index] += 0.999 * self.fit.predict_proba(design)
        return out


class Model:
    def __init__(self, rows):
        self.parts = {}
        for part, levels, methods in [
            ("when", TIMES, METHODS[:3]),
            ("gate", GATES, ("separate", "prerequisites")),
            ("amount", AMOUNTS, ("separate", "quantity")),
        ]:
            for method in methods:
                self.parts[part, method] = Distribution(rows, part, method, levels)

    def table(self, slots):
        """Evaluate every prefix so simulation never needs a future label."""
        slots = sorted(set(slots))
        result = {x: {} for x in slots}
        for (part, method), fit in self.parts.items():
            prefixes = (
                [()]
                if part == "when"
                else [(t,) for t in TIMES]
                if part == "gate"
                else [(t, g) for t in TIMES for g in GATES]
            )
            inputs = [(x, *p) for x in slots for p in prefixes]
            for (x, *p), probs in zip(inputs, fit.predict(inputs), strict=True):
                result[x][part, method, *p] = dict(zip(fit.levels, probs, strict=True))
        return result


def probabilities(table, method, when=None, gate=None):
    if when is None:
        return table["when", method if method in METHODS[:3] else "timing"]
    if gate is None:
        return table[
            "gate", "prerequisites" if method in METHODS[3:] else "separate", when
        ]
    return table[
        "amount", "quantity" if method == "quantity" else "separate", when, gate
    ]


def loss(table, method, y):
    return -np.log(
        [
            probabilities(table, method)[y.when],
            probabilities(table, method, y.when)[y.gate],
            probabilities(table, method, y.when, y.gate)[y.amount],
        ]
    )


def rows(cards):
    return [
        (slot(card, effect), rule)
        for card in cards
        for effect, rule in instructions(card["text"])
    ]


def summarize(cases):
    scores = np.array([s for _, _, s in cases])
    means = scores.mean(axis=0)
    sets = sorted({group for group, _, _ in cases})
    groups = np.array([group for group, _, _ in cases])
    # Each whole set receives one weight shared by every alternative.
    totals = np.array([scores[groups == g].sum(axis=(0, 2)) for g in sets])
    sizes = np.array([(groups == g).sum() for g in sets])
    weights = np.random.default_rng(21).exponential(size=(2000, len(sets)))
    draws = (weights @ totals) / (weights @ sizes)[:, None]

    def interval(i, j):
        delta = draws[:, i] - draws[:, j]
        return [
            float(means[i].sum() - means[j].sum()),
            *np.quantile(delta, [0.05, 0.95]).tolist(),
        ]

    return {
        "instructions": len(cases),
        "sets": len(sets),
        "scores": {
            m: {
                "loss": float(means[i].sum()),
                "components": means[i].tolist(),
                "vs_separate": interval(i, 0),
                "vs_previous": interval(i, max(i - 1, 0)),
            }
            for i, m in enumerate(METHODS)
        },
    }


def printed(cards):
    cases = []
    periods = {}
    by_trigger = {k: [] for k in TIMES}
    for year in (2020, 2022, 2024):
        training = rows([c for c in cards if c["year"] < year])
        model = Model(training)
        period = [c for c in cards if year <= c["year"] < year + 2]
        test = [
            (c["set"], slot(c, k), y)
            for c in period
            for k, y in instructions(c["text"])
        ]
        tables = model.table([x for _, x, _ in test])
        batch = [
            (group, x.effect, [loss(tables[x], m, y) for m in METHODS])
            for group, x, y in test
        ]
        cases.extend(batch)
        for case, (_, _, rule) in zip(batch, test, strict=True):
            by_trigger[rule.when].append(case)
        coverage = Counter(
            "read"
            if list(instructions(c["text"]))
            else "other_text"
            if c["text"].strip()
            else "blank"
            for c in period
        )
        periods[year] = {
            **summarize(batch),
            "training": len(training),
            "coverage": dict(coverage),
            "timing": dict(Counter(y.when for _, _, y in test)),
            "gates": dict(Counter(y.gate for _, _, y in test)),
            "amounts": dict(Counter(y.amount for _, _, y in test)),
        }
    return {
        "overall": summarize(cases),
        "periods": periods,
        "by_trigger": {k: summarize(batch) for k, batch in by_trigger.items() if batch},
        "excluding_activations": summarize(
            [c for k, batch in by_trigger.items() if k != "activated" for c in batch]
        ),
        "families": {k: summarize([r for r in cases if r[1] == k]) for k in ACTIONS},
    }, model
