"""Study-only domains for abilities and the mana each implementation adds."""

from collections import Counter

import numpy as np
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import Ridge

from models.mana_layers import SUPPORT, ability_text, frozen_prices
from models.rules_core import read
from scripts.audit_mana_layers import FOLDS
from scripts.companion_mechanics import RELATIONS
from scripts.creature_ability_counts import KEYS, describe

# What the player gets. Each mechanic and effect tag belongs to one domain.
DOMAINS = {
    "cards": "cascade cycling hideaway ripple transmute",
    "bodies": "afterlife mobilize myriad offspring",
    "growth": """amplify backup bloodthirst devour evolve exhaust fabricate graft
        mentor modular outlast reinforce renown riot sunburst training tribute
        unleash""",
    "removal": "",
    "mana": "affinity assist convoke delve emerge improvise prowl spectacle surge",
    "life": "extort",
    "combat": """afflict annihilator banding battle cry bushido dethrone enlist
        exalted fear flanking indestructible infect ingest intimidate landwalk
        melee protection provoke rampage saddle shadow shroud skulk soulbond
        toxic wither""",
    "timing": """bargain bestow blitz dash disguise evoke exploit foretell kicker
        madness megamorph morph multikicker ninjutsu plot reconfigure
        start your engines! suspend""",
    "recursion": """dredge embalm encore eternalize haunt persist scavenge
        soulshift undying unearth""",
    "drawback": "champion cumulative upkeep echo fading phasing vanishing",
    "identity": "ascend changeling devoid partner split second",
}
PHRASES = ("battle cry", "cumulative upkeep", "split second", "start your engines!")


def _names(words):
    for phrase in PHRASES:
        if phrase in words:
            yield phrase
            words = words.replace(phrase, "")
    yield from words.split()


MECHANICS = {name: d for d, words in DOMAINS.items() for name in _names(words)}
EFFECTS = {
    "draw": "cards",
    "loot_rummage": "cards",
    "scry_surveil": "cards",
    "tokens": "bodies",
    "counters": "growth",
    "creature_removal": "removal",
    "artifact_enchantment_removal": "removal",
    "graveyard_hate": "removal",
    "ramp": "mana",
    "lifegain": "life",
}
DELIVERY = {
    "entry": "entry",
    "event": "trigger",
    "activation": "activation",
    "other": "static",
    "mechanic": "mechanic",
}
FITS = ("free", "named", "domain", "mechanic", "cost", "relation", "joint")
# The fit each one is compared with. The last two are follow-ups to the plan.
BASE = {
    "named": "free",
    "domain": "named",
    "mechanic": "domain",
    "cost": "mechanic",
    "relation": "named",
    "joint": "relation",
}
STEPS = ("pooled", "domain", "mechanic")
ALPHA = 2.0
PRIOR = 5.0


def domain(name):
    return MECHANICS.get(name, "other")


def keywords(text):
    """Named mechanics with the mana printed on their own line, if any."""
    found = read(ability_text(text))["keywords"]
    return [(k.name, dict(k.pays).get("mana")) for k in found if k.name not in KEYS]


def extra_mana(train, test):
    """Printed mana value minus the frozen body and keyword forecast."""
    expected = frozen_prices(train, test)[-1] @ SUPPORT
    return [r["mv"] - float(e) for r, e in zip(test, expected, strict=True)]


def folds(rows):
    """Yield training and later rows, each with `extra` from earlier years only."""
    for year, end in FOLDS:
        train = [r for r in rows if r["year"] < year]
        test = [r for r in rows if year <= r["year"] < end]
        yield (
            year,
            [
                dict(r, extra=e)
                for r, e in zip(train, extra_mana(train, train), strict=True)
            ],
            [
                dict(r, extra=e)
                for r, e in zip(test, extra_mana(train, test), strict=True)
            ],
        )


def implementation(r):
    """Domain and delivery for a creature with exactly one additional ability."""
    seen = r["seen"]
    kinds = describe(r["text"]).kinds
    if len(kinds) != 1:
        return None
    if seen.mechanics:
        return domain(seen.mechanics[0].name), "mechanic", seen.mechanics[0].name
    place = EFFECTS[seen.effects[0]] if seen.effects else "other"
    return place, DELIVERY[kinds[0]], None


def features(r, fit):
    seen = r["seen"]
    x = {
        "paragraphs": str(seen.paragraphs),
        "effect": EFFECTS[seen.effects[0]] if seen.effects else "none",
    }
    if fit == "free":
        return x
    if fit in ("relation", "joint"):
        # A mechanic tied to the effect, or holding it, is priced apart from one
        # that stands alone.
        for m in seen.mechanics:
            key = "apart" if m.relation == "apart" else "tied"
            x[key] = x.get(key, 0) + 1
            if fit == "joint":
                place = domain(m.name)
                x["domain " + place] = x.get("domain " + place, 0) + 1
        return x
    depth = FITS.index(fit)
    found = keywords(r["text"])
    x["named"] = len(found)
    for name, paid in found:
        place = domain(name)
        if depth >= 2:
            x["domain " + place] = x.get("domain " + place, 0) + 1
        if depth >= 3:
            x["mechanic " + name] = 1
        if depth >= 4 and paid is not None:
            # A printed cost above or below the card's own mana value.
            x["cost " + place] = paid - r["mv"]
    return x


class Price:
    """Ridge forecast of extra mana. An unseen mechanic keeps its domain price."""

    def __init__(self, train, fit):
        self.fit = fit
        self.vec = DictVectorizer()
        x = self.vec.fit_transform(features(r, fit) for r in train)
        self.model = Ridge(alpha=ALPHA).fit(x, [r["extra"] for r in train])

    def predict(self, test):
        return self.model.predict(
            self.vec.transform(features(r, self.fit) for r in test)
        )

    def terms(self, prefix):
        return {
            name.removeprefix(prefix): float(value)
            for name, value in zip(
                self.vec.get_feature_names_out(), self.model.coef_, strict=True
            )
            if name.startswith(prefix)
        }


def instances(rows):
    """One record per named mechanic on a card."""
    return [(r, m.name, m.relation) for r in rows for m in r["seen"].mechanics]


class Relation:
    """Shrink a mechanic's relation mix toward its domain, then the pooled mix."""

    def __init__(self, train, step):
        self.step = step
        found = instances(train)
        total = Counter(relation for _, _, relation in found)
        self.pooled = np.array([total[k] + 0.5 for k in RELATIONS])
        self.pooled /= self.pooled.sum()
        self.by_domain = Counter((domain(n), k) for _, n, k in found)
        self.by_name = Counter((n, k) for _, n, k in found)

    def _shrink(self, counts, key, toward):
        seen = np.array([counts[key, k] for k in RELATIONS], float)
        return (seen + PRIOR * toward) / (seen.sum() + PRIOR)

    def predict(self, name):
        probs = self.pooled
        if self.step != "pooled":
            probs = self._shrink(self.by_domain, domain(name), probs)
        if self.step == "mechanic":
            probs = self._shrink(self.by_name, name, probs)
        return probs
