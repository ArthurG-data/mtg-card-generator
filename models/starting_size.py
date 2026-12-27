"""Fixed starting stats for the local audit. No surrounding permanents or later plays."""

import re
from dataclasses import dataclass
from numbers import Integral

from models.mechanics import normalize
from models.rules_core import NUMBERS, REMINDER

COUNT = r"(" + "|".join(NUMBERS) + r"|\d+)"
SIGN = r" (\+1/\+1|-1/-1) counters? on "
ENTER = re.compile(r"this creature enters with " + COUNT + SIGN + r"it\.")
TRIGGER = re.compile(
    r"when this creature enters, put " + COUNT + SIGN + r"this creature\."
)
KEYWORD = re.compile(r"(?:modular|graft) (\d+)")
OIL = re.compile(r"this creature enters with " + COUNT + r" oil counters? on it\.")
OIL_BONUS = "this creature gets +1/+1 for each oil counter on it."


_COUNT_WORDS = {n: word for word, n in NUMBERS.items() if n > 1}


@dataclass(frozen=True)
class StartingBody:
    """One way to realize a paid-for body. The counter line is part of its stats."""

    printed: tuple[int, int]
    counter_count: int

    @property
    def text(self):
        n = self.counter_count
        if not n:
            return ""
        amount = "a" if n == 1 else _COUNT_WORDS.get(n, str(n))
        noun = "counter" if n == 1 else "counters"
        return f"This creature enters with {amount} +1/+1 {noun} on it."


def starting_bodies(power, toughness):
    """Enumerate representations of an effective body, plain first.

    These use replacement effects. Never substitute a trigger or remove a
    pre-existing ability. The caller chooses a representation after budgeting.
    """
    if (
        not isinstance(power, Integral)
        or not isinstance(toughness, Integral)
        or power < 0
        or toughness < 1
    ):
        raise ValueError(
            "Expected nonnegative integer power and positive integer toughness"
        )
    return tuple(
        StartingBody((power - n, toughness - n), n)
        for n in range(min(power, toughness) + 1)
    )


@dataclass(frozen=True)
class StartingCounters:
    at_entry: int
    triggered: int
    remaining: str

    def on_entry(self, power, toughness):
        """A nonpositive toughness cannot wait for a trigger to resolve."""
        if toughness + self.at_entry > 0:
            return power + self.at_entry, toughness + self.at_entry
        return None

    def after_triggers(self, power, toughness):
        start = self.on_entry(power, toughness)
        if start is None or start[1] + self.triggered <= 0:
            return None
        return start[0] + self.triggered, start[1] + self.triggered


def _amount(match):
    n = match[1]
    return int(n) if n.isdigit() else NUMBERS[n]


def counters(text):
    """Count only complete fixed clauses. Leave state-dependent effects in the text.

    Modular and graft also move counters. Preserve those keywords for the later
    rules reader. The oil bonus continues to apply when oil changes.
    """
    lines = [
        (raw, " ".join(REMINDER.sub("", normalize(raw)).split()))
        for raw in text.splitlines()
    ]
    oil = any(line == OIL_BONUS for _, line in lines)
    at_entry = triggered = 0
    remaining = []
    for raw, line in lines:
        if m := ENTER.fullmatch(line):
            at_entry += _amount(m) if m[2] == "+1/+1" else -_amount(m)
        elif m := TRIGGER.fullmatch(line):
            triggered += _amount(m) if m[2] == "+1/+1" else -_amount(m)
        elif oil and (m := OIL.fullmatch(line)):
            at_entry += _amount(m)
        else:
            if m := KEYWORD.fullmatch(line):
                at_entry += int(m[1])
            remaining.append(raw)
    return StartingCounters(at_entry, triggered, "\n".join(remaining))
