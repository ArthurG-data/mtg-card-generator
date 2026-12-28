"""Joint forecasts for additional ability count and self-entry incidence."""

from collections import Counter
from typing import NamedTuple

import numpy as np
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import LogisticRegression

from generation.text_synthesizer import PAYLOAD_ABILITIES
from models.mana_layers import ability_text
from models.mechanics import normalize
from models.rules_core import ABILITY_WORD, CLASSIC, DICE, REMINDER, keyword_line, read
from scripts.audit_ability_distribution import tags
from scripts.audit_color_generation import color
from scripts.effect_text import ENTER

KEYS = CLASSIC | {"ward"}
STATES = ((0, False), (1, False), (1, True), (2, False), (2, True))
FITS = ("pooled", "mana_rarity", "color", "keywords", "era", "recent")
PERIODS = (2020, 2022, 2024)


class Description(NamedTuple):
    evergreen: bool
    kinds: tuple
    payload: bool
    blank: bool

    @property
    def state(self):
        return min(2, len(self.kinds)), "entry" in self.kinds

    @property
    def narrow(self):
        return min(2, sum(k != "mechanic" for k in self.kinds))


def describe(text):
    raw = REMINDER.sub("", normalize(text))
    residual = ability_text(text)
    kinds = []
    evergreen = False
    for raw_line in REMINDER.sub("", normalize(residual)).splitlines():
        line = " ".join(raw_line.split())
        if not line or line.startswith("•") or DICE.match(line):
            continue
        keys = keyword_line(line)
        if keys is not None:
            evergreen |= any(k.name in KEYS for k in keys)
            kinds.extend("mechanic" for k in keys if k.name not in KEYS)
            continue
        line = ABILITY_WORD.sub("", line)
        if ENTER.match(line):
            kind = "entry"
        elif line.startswith(("when ", "whenever ", "at ")):
            kind = "event"
        elif ": " in line:
            kind = "activation"
        else:
            kind = "other"
        kinds.append(kind)
    return Description(
        evergreen,
        tuple(kinds),
        bool(set(tags(residual)).intersection(PAYLOAD_ABILITIES)),
        not raw.strip(),
    )


def printed_rows(cards):
    return [dict(c, color=color(c["pips"]), desc=describe(c["text"])) for c in cards]


def features(r, fit, year):
    depth = FITS.index(fit)
    x = {"base": 1}
    if depth >= 1:
        x.update(mana=str(min(6, r["mv"])), rarity=r["rarity"])
    if depth >= 2:
        x["color"] = r["color"]
    if depth >= 3:
        x["evergreen"] = float(r["desc"].evergreen)
    if fit == "era":
        x["era"] = (year - 2010) / 5
    return x


class Counts:
    def __init__(self, train, year, fit="era"):
        if fit == "recent":
            train = [r for r in train if year - 4 <= r["year"] < year]
        self.year = year
        self.fit = fit
        self.vec = DictVectorizer()
        x = self.vec.fit_transform(features(r, fit, r["year"]) for r in train)
        y = [STATES.index(r["desc"].state) for r in train]
        self.model = LogisticRegression(C=0.5, max_iter=500, tol=1e-7).fit(x, y)

    def predict(self, test):
        x = self.vec.transform(features(r, self.fit, self.year) for r in test)
        out = np.zeros((len(test), len(STATES)))
        out[:, self.model.classes_] = self.model.predict_proba(x)
        return out


def score(probs, test):
    """Multiclass Brier for count and joint, binary Brier for self-entry."""
    truth = np.array([STATES.index(r["desc"].state) for r in test])
    delta = probs - np.eye(len(STATES))[truth]
    by_count = delta @ np.eye(3)[[n for n, _ in STATES]]
    return np.column_stack(
        ((by_count**2).sum(1), delta[:, [2, 4]].sum(1) ** 2, (delta**2).sum(1))
    )


def set_draws(scores, groups):
    """Mean scores and 2,000 means after reweighting whole printed sets."""
    means = scores.mean(axis=0)
    keys = sorted(set(groups))
    membership = np.array(groups)[:, None] == np.array(keys)
    weights = np.random.default_rng(21).exponential(size=(2000, len(keys)))
    totals = membership.T @ scores.reshape(len(scores), -1)
    draws = ((weights @ totals) / (weights @ membership.sum(0))[:, None]).reshape(
        -1, *means.shape
    )
    return means, draws


def summarize(scores, groups):
    means, draws = set_draws(scores, groups)

    def interval(i, j):
        bounds = np.quantile(draws[:, i] - draws[:, j], [0.05, 0.95], axis=0)
        return np.column_stack((means[i] - means[j], bounds.T)).round(6).tolist()

    return {
        m: {
            "score": means[i].round(6).tolist(),
            "vs_previous": interval(i, max(i - 1, 0)),
            "vs_pooled": interval(i, 0),
        }
        for i, m in enumerate(FITS)
    }


def counts(rows):
    desc = [r["desc"] for r in rows]
    multi = [r for r in rows if r["desc"].state[0] == 2 and r["desc"].payload]
    named = [r for r in multi if r["desc"].narrow < 2]
    return {
        "multiple_with_payload": len(multi),
        "payload_reaching_two_via_mechanic": len(named),
        "mechanics_on_those_cards": dict(
            Counter(
                k.name
                for r in named
                for k in read(ability_text(r["text"]))["keywords"]
                if k.name not in KEYS
            )
        ),
        "cards": len(desc),
        "blank": sum(d.blank for d in desc),
        "count": [sum(d.state[0] == i for d in desc) for i in range(3)],
        "nonkeyword": [sum(d.narrow == i for d in desc) for i in range(3)],
        "no_tags_with_rules": sum(
            bool(d.kinds) and not tags(ability_text(r["text"]))
            for d, r in zip(desc, rows, strict=True)
        ),
        "entry": sum(d.state[1] for d in desc),
    }


def rolling(rows):
    periods = {}
    batches = []
    groups = []
    for year in PERIODS:
        train = [r for r in rows if r["year"] < year]
        test = [r for r in rows if year <= r["year"] < year + 2]
        probs = [Counts(train, year, m).predict(test) for m in FITS]
        scores = np.stack([score(p, test) for p in probs], axis=1)
        periods[year] = {
            "training": len(train),
            "recent_training": sum(r["year"] >= year - 4 for r in train),
            "observed": counts(test),
            "scores": scores.mean(0).round(6).tolist(),
            "forecast_count": {
                m: (p.mean(0) @ np.eye(3)[[n for n, _ in STATES]]).round(6).tolist()
                for m, p in zip(FITS, probs, strict=True)
            },
        }
        batches.append(scores)
        groups.extend(r["set"] for r in test)
    return {"periods": periods, "overall": summarize(np.concatenate(batches), groups)}


def study(rows):
    return {
        "metrics": ["count", "entry", "joint"],
        "methods": FITS,
        "differences": "estimate, p05, p95 by printed set",
        "all": rolling(rows),
        "without_payload": rolling([r for r in rows if not r["desc"].payload]),
    }
