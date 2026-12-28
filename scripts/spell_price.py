"""Study-only forecast of an instant or sorcery's mana value from its rules text."""

import re

import numpy as np
from scipy.sparse import hstack
from sklearn.feature_extraction import DictVectorizer
from sklearn.feature_extraction.text import CountVectorizer, TfidfVectorizer
from sklearn.linear_model import Ridge

from models.rules_core import REMINDER, describe_rules
from scripts.kicker_price import spell_text

METHODS = ("effects", "words", "nearest")
SPEEDS = ("Instant", "Sorcery")
TOKEN = r"\{[^{}]+\}|[a-z0-9+/'-]+"
PENALTY = {"effects": 4.0, "words": 10.0}
# Earlier spells averaged by the nearest price.
NEAREST = 10
# The reader repeats each effect under its timing. A spell has one timing.
KEPT = ("amount", "variable", "keyword")
LARGEST = 10
SUBJECT = re.compile(r"^(?:it|this creature) (?=gets |gains )")


def paragraphs(text):
    return [x for x in REMINDER.sub("", text).splitlines() if x.strip()]


def as_spell(effect):
    """A kicked entry effect worded as a spell would print it."""
    return SUBJECT.sub("target creature ", spell_text(effect))


def controls(row):
    """Speed, colours and year. Never the number of coloured symbols."""
    colors = sorted(set(row["pips"]) & set("WUBRG")) or ["C"]
    return {
        "instant": int(row["host"] == "Instant"),
        "era": (row["year"] - 2015) / 10,
        **{"color " + c: 1 / len(colors) for c in colors},
    }


def effects(text):
    """What the package reader finds in the text, once per effect."""
    _, _, facts, trace = describe_rules(text)
    found = {
        k: min(v, LARGEST)
        for k, v in facts.items()
        if " / " not in k and (": " not in k or k.partition(": ")[0] in KEPT)
    }
    found["words"] = float(np.log1p(trace["other_words"]))
    return found


class Price:
    """Mana value of a spell from earlier spells, by one of three methods."""

    def __init__(self, method, train):
        if method not in METHODS:
            raise ValueError(method)
        if not train:
            raise ValueError("No earlier spells")
        self.method = method
        self.mv = np.array([r["mv"] for r in train], float)
        texts = [spell_text(r["text"]) for r in train]
        if method == "nearest":
            self.text = TfidfVectorizer(token_pattern=TOKEN, ngram_range=(1, 2))
            self.known = self.text.fit_transform(texts)
            return
        if method == "words":
            self.text = CountVectorizer(
                token_pattern=TOKEN, ngram_range=(1, 2), binary=True, min_df=2
            )
            self.text.fit(texts)
        else:
            self.text = DictVectorizer()
            self.text.fit(effects(t) for t in texts)
        self.context = DictVectorizer().fit(controls(r) for r in train)
        self.fit = Ridge(alpha=PENALTY[method]).fit(self._design(train, texts), self.mv)

    def _design(self, rows, texts):
        described = (
            self.text.transform(texts)
            if self.method == "words"
            else self.text.transform(effects(t) for t in texts)
        )
        return hstack(
            [self.context.transform(controls(r) for r in rows), described]
        ).tocsr()

    def predict(self, rows):
        texts = [spell_text(r["text"]) for r in rows]
        if self.method != "nearest":
            return self.fit.predict(self._design(rows, texts))
        close = (self.text.transform(texts) @ self.known.T).toarray()
        # A stable sort keeps the earliest spell when wordings tie.
        order = np.argsort(-close, axis=1, kind="stable")[:, :NEAREST]
        return self.mv[order].mean(axis=1)
