"""Study-only lookup of a spell's mana value from earlier spells that do the same."""

import re
from collections import defaultdict

import numpy as np

from models.rules_core import NUMBERS
from scripts.kicker_price import spell_text

# Tried in this order. The last two repeat the middle two on a looser target.
STEPS = ("text", "amounts", "line", "target amounts", "target line")
# A larger number is left in the text, so it cannot bend a line.
LARGEST = 20
WORDS = {k: v for k, v in NUMBERS.items() if k not in ("a", "an", "x", "that many")}
COLOUR = r"(?:white|blue|black|red|green|colorless)"
TOKEN = re.compile(
    rf"(\d+/\d+) (?:{COLOUR} )?(?:and {COLOUR} )?(?:[a-z-]+ ){{0,3}}?"
    r"((?:artifact )?creature tokens?)"
)
COUNTED = r"card|token|counter|creature|permanent|target|land"
# "A" counts one only in front of something that is counted.
ARTICLE = re.compile(r"\ban? (?=\d+/\d+ |card\b|[+-]1/[+-]1 counter)")
AMOUNT = re.compile(
    r"([+-])(\d+)/([+-])(\d+)|(?<![\w/+-])(\d+|" + "|".join(WORDS) + r")(?![\w/])"
)
PLURAL = re.compile(rf"# ((?:[a-z0-9/+-]+ ){{0,4}}?)({COUNTED})s\b")
TARGET = re.compile(
    r"target (?:non[a-z]+ )?(creature|permanent|artifact|enchantment|land|player)"
    r"(?: (?:you control|an opponent controls|you don't control))?"
)


def skeleton(text):
    """The text with each amount replaced by a mark, and the amounts in order."""
    plain = ARTICLE.sub("one ", TOKEN.sub(r"\1 \2", spell_text(text)))
    amounts = []

    def mark(match):
        if match[5]:
            found = [int(match[5]) if match[5].isdigit() else WORDS[match[5]]]
            made = "#"
        else:
            found = [int(match[2]), int(match[4])]
            made = f"{match[1]}#/{match[3]}#"
        if max(found) > LARGEST:
            return match[0]
        amounts.extend(found)
        return made

    return PLURAL.sub(r"# \1\2", AMOUNT.sub(mark, plain)), tuple(amounts)


def loose(marked):
    """A skeleton whose targets lose their controller and their "non-" word."""
    return TARGET.sub(r"target \1", marked)


def by_amount(members, amounts):
    """The step and price that earlier spells of one skeleton give these amounts."""
    same = [mv for found, mv in members if found == amounts]
    if same:
        return "amounts", float(np.mean(same))
    totals = np.array([sum(found) for found, _ in members], float)
    if len(set(totals)) < 2:
        return None
    slope, start = np.polyfit(totals, [mv for _, mv in members], 1)
    return "line", float(max(1.0, start + slope * sum(amounts)))


class Lookup:
    """Mana value of a spell from the earlier spells closest to it in form."""

    def __init__(self, train):
        self.text = defaultdict(list)
        self.tight = defaultdict(list)
        self.loose = defaultdict(list)
        for row in train:
            marked, amounts = skeleton(row["text"])
            self.text[spell_text(row["text"])].append(row["mv"])
            self.tight[marked].append((amounts, row["mv"]))
            self.loose[loose(marked)].append((amounts, row["mv"]))

    def price(self, text):
        """The first step that applies and its price, or nothing."""
        plain = spell_text(text)
        if plain in self.text:
            return STEPS[0], float(np.median(self.text[plain]))
        marked, amounts = skeleton(text)
        for prefix, table, key in (
            ("", self.tight, marked),
            ("target ", self.loose, loose(marked)),
        ):
            found = by_amount(table[key], amounts) if key in table else None
            if found:
                return prefix + found[0], found[1]
        return None
