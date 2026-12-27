"""One year-aware model for a plain body's P+T and for the price of each ability.

Every common and uncommon creature teaches it, including those with other rules
text. Cards near the target year count more, so budget and prices move together.
"""

import re
from collections import Counter
from dataclasses import dataclass
from math import floor, log1p, sqrt

import numpy as np

from models.budget_curve import HALF_LIFE, RARITIES, _exact, mass
from models.joint_affordability import DRAWBACKS, parts
from models.mechanics import normalize, parse_draw
from models.price_backtest import TEST_YEAR, TUNE_YEAR, score
from models.vanilla_budget import DRAW, PACKAGE_KEYWORDS, mana

# "Indestructible" appears on four cards, too few to price.
ABILITIES = (*sorted(PACKAGE_KEYWORDS - {"indestructible"}), "draw")
FIELDS = (
    "set",
    "name",
    "year",
    "mv",
    "pips",
    "uncommon",
    "words",
    "abilities",
    "pt",
    "power",
    "mixed",
)
# Settings chosen on 2010-19. Version 2 lets expensive creatures grow faster than
# cheap ones, bends the effect of long rules text and updates old vanillas.
FIRST = {"half_life": 5, "shrink": 1, "matches": 8, "scale": 0.7}
SECOND = {"version": 2, "half_life": 5, "shrink": 1, "matches": 2, "scale": 0.85}
# Version 3 lets the price of each ability change with mana cost. It also finds
# keywords that share a line with others, such as "flying, protection from red".
CURRENT = {"version": 3, "half_life": 7, "shrink": 1, "matches": 4, "scale": 0.7}
LATER = 2
UNUSED = {1: LATER + len(ABILITIES), 2: len(ABILITIES)}
SPREAD = 0.25
RECENT = 10
RIDGE, BASE_RIDGE, FROZEN = 0.5, 5, 1e7
HALF_LIVES = (None, 15, 10, 7, 5, 3)
SHRINKS = (1, 2, 5, 20)
MATCHES = (0, 1, 2, 4, 8, 16, 32)
SCALES = (0.4, 0.55, 0.7, 0.85, 1)


def mixed_keywords(line):
    """Priced keywords on a line that also holds keywords without a price."""
    if line.endswith(".") or ":" in line or '"' in line:
        return set()
    return {s.strip() for s in re.split("[,;]", line)} & (set(ABILITIES) - {"draw"})


def read_text(text, mixed=True):
    """Return priced abilities and the number of words in all other rules text."""
    abilities, words = set(), 0
    for line in normalize(text.strip()).splitlines():
        names = {s.strip() for s in line.split(",")}
        if names <= set(ABILITIES) - {"draw"}:
            abilities |= names
        elif parse_draw(line) == DRAW:
            abilities.add("draw")
        else:
            words += len(line.split())
            if mixed:
                abilities |= mixed_keywords(line.strip())
    return sorted(abilities), words


def describe(product, c, *, include_zero=False):
    """Reduce one catalogue creature to what the model uses, or None."""
    if "Creature" not in c["front"] or c["rarity"] not in RARITIES:
        return None
    if c["reprint"] or c["layout"] != "normal" or c["supers"]:
        return None
    price = mana(c["cost"])
    if not price or price[0] <= 0 or price[0] != c["mv"]:
        return None
    if not all(str(c[k]).isdigit() for k in ("power", "toughness")):
        return None
    # Counter-aware audits can inspect 0/0s before deciding which survive.
    if not int(c["toughness"]) and not (include_zero and not int(c["power"])):
        return None
    abilities, words = read_text(c["text"], mixed=False)
    return {
        "set": c["code"],
        "name": c["name"],
        "year": int(product["release"][:4]),
        "mv": price[0],
        "pips": price[1],
        "uncommon": c["rarity"] == "uncommon",
        "words": words,
        "abilities": abilities,
        "pt": int(c["power"]) + int(c["toughness"]),
        "power": int(c["power"]),
        "mixed": sorted(set(read_text(c["text"])[0]) - set(abilities)),
    }


def _base(r):
    mv, pips, words = r["mv"], r["pips"], log1p(r["words"])
    decade = (r["year"] - 2015) / 10
    text, any_ability = r["words"] > 0, bool(r["abilities"])
    plain = not text and not any_ability
    return [
        1,
        mv,
        mv * mv / 10,
        mv == 1,
        mv == 2,
        len(pips),
        r["uncommon"],
        r["uncommon"] * mv / 5,
        *((c in pips) / max(1, len(set(pips))) for c in "WUBRG"),
        decade,
        text,
        text * decade,
        words,
        words * mv / 5,
        plain,
        plain * mv / 5,
        any_ability * mv / 5,
        # The last LATER columns are new in version 2.
        decade * (mv - 3) / 5,
        words * words / 5,
    ]


def row(r):
    has = [a in r["abilities"] for a in ABILITIES]
    return [*_base(r), *(h * (r["mv"] - 3) / 2 for h in has), *has]


class Sizes:
    """Fitted coefficients by year. `before` hides every card from that year on."""

    def __init__(self, creatures, setting=CURRENT):
        self.setting = setting
        version = setting.get("version", 1)
        if version >= 3:
            creatures = [
                {**r, "abilities": sorted({*r["abilities"], *r.get("mixed", ())})}
                for r in creatures
            ]
        self.creatures = creatures
        self.x = np.array([row(r) for r in creatures], float)
        self.y = np.array([r["pt"] for r in creatures], float)
        self.year = np.array([r["year"] for r in creatures])
        self.simple = np.array([not r["words"] for r in creatures])
        mv = np.array([r["mv"] for r in creatures], float)
        self.weight = np.maximum(1.5, 1 + 1.3 * mv) ** (-2 * SPREAD)
        self.start = self.x.shape[1] - len(ABILITIES)
        # An empty column earns a coefficient of zero, so the term has no effect.
        if unused := UNUSED.get(version):
            self.x[:, self.start - unused : self.start] = 0
        self.memo = {}

    def _solve(self, known, weight, target, ridge):
        x = self.x[known]
        return np.linalg.solve(
            x.T @ (x * weight[:, None]) + np.diag(ridge), x.T @ (weight * target)
        )

    def fit(self, before, half_life, shrink, year=None):
        """Effects around `year`. Sparse evidence falls back to the all-years effect."""
        year = before if year is None else year
        key = before, half_life, shrink, year
        if key not in self.memo:
            known = self.year < before
            if not known.any():
                raise ValueError("No creature predates the forecast year")
            columns = self.x.shape[1]
            w, y = self.weight[known], self.y[known]
            whole = self._solve(known, w, y, [RIDGE] * columns)
            if half_life:
                near = w * 2.0 ** (-abs(self.year[known] - year) / half_life)
                ridge = [BASE_RIDGE] * self.start + [shrink] * len(ABILITIES)
                whole = whole + self._solve(
                    known, near, y - self.x[known] @ whole, ridge
                )
            self.memo[key] = whole
        return self.memo[key]

    def spread(self, before, half_life, shrink):
        """Typical miss on recent cards with no other rules text, in curve units."""
        key = "spread", before, half_life, shrink
        if key not in self.memo:
            pick = (self.year < before) & (self.year >= before - RECENT) & self.simple
            centre = np.maximum(1, self.x[pick] @ self.fit(before, half_life, shrink))
            gap = (self.y[pick] - centre) / centre**SPREAD
            self.memo[key] = sqrt(float(np.mean(gap**2)))
        return self.memo[key]


def _card(slot, year, abilities=(), words=0):
    return {
        "mv": slot["mv"],
        "pips": slot["pips"],
        "uncommon": slot["rarity"] == "uncommon",
        "year": year,
        "words": words,
        "abilities": list(abilities),
    }


def price(coef, slot, year, feature):
    """P+T a plain body gives up for one ability, or for two such as "flying+haste".

    Part of the price is for having any ability at all. A pair pays that part once,
    so it costs less than its two single prices. Negative means the body grows.
    """
    abilities = parts(feature)
    if unknown := set(abilities) - set(ABILITIES):
        raise ValueError(f"Unknown ability: {', '.join(sorted(unknown))}")
    if len(set(abilities)) != len(abilities) or len(abilities) > 2:
        raise ValueError("Use one ability, or two different ones")
    plain, bought = (
        np.array(row(_card(slot, year, a)), float) for a in ((), abilities)
    )
    return float((plain - bought) @ coef)


def pair_price(coef, slot, year, feature):
    """Itemize a pair. Only a drawback may make the second ability pay you.

    Without one, a pair costs at least its dearer ability. With defender, the pair
    can never return more than defender returns alone.
    """
    alone = {a: price(coef, slot, year, a) for a in parts(feature)}
    # A drawback never costs anything, and nothing else ever pays.
    alone = {
        a: min(0.0, p) if a in DRAWBACKS else max(0.0, p) for a, p in alone.items()
    }
    together = price(coef, slot, year, feature)
    drawbacks = [alone[a] for a in alone if a in DRAWBACKS]
    charged = max(together, min(drawbacks) if drawbacks else max(alone.values()))
    return {
        "alone": alone,
        "discount": sum(alone.values()) - charged,
        "raised_by_rule": charged - together,
        "price": charged,
    }


def text_price(coef, slot, year, abilities, words, *, signed_text=False):
    """Price everything a card says: its abilities, then its other rules text.

    The rules for a pair apply to any number of abilities. Other text never pays.
    """

    def size(some, count=0):
        return float(np.array(row(_card(slot, year, some, count)), float) @ coef)

    out, plain = {}, size(())
    if abilities:
        alone = [min(0.0, plain - size((a,))) for a in abilities if a in DRAWBACKS] or [
            max(0.0, *(plain - size((a,)) for a in abilities))
        ]
        cost = max(plain - size(abilities), min(alone))
        out["abilities"] = min(0.0, cost) if set(abilities) <= DRAWBACKS else cost
    if words:
        raw = size(abilities) - size(abilities, words)
        out["rules_text"] = raw if signed_text else max(0.0, raw)
    return out


def whole_points(value):
    """The two nearest whole prices, weighted so that their average is unchanged."""
    low = floor(value)
    part = value - low
    return {low: 1 - part, low + 1: part} if part > 1e-9 else {low: 1.0}


def _centre(sizes, slot, year, fitted, at):
    """Expected plain body in the year `at`, using cards before `year` only."""
    coef = sizes.fit(year, *fitted, at)
    plain = np.array(row(_card(slot, at)), float)
    # Additional rules columns are zero on a plain creature.
    return max(1, float(plain @ coef[: len(plain)]))


def forecast(sizes, plain, slot, year, setting):
    """Budget for a plain body. Printed vanillas at the same cost pull it closer.

    In version 2, an old vanilla first grows as much as the model says plain
    bodies at this cost have grown since it was printed.
    """
    if slot["rarity"] not in RARITIES:
        return None
    fitted = setting["half_life"], setting["shrink"]
    centre = _centre(sizes, slot, year, fitted, year)
    sd = setting["scale"] * sizes.spread(year, *fitted) * centre**SPREAD
    matches = _exact(plain, slot, year)
    weights = [2 ** ((c["year"] - year) / HALF_LIFE) for c in matches]
    total = sum(weights)
    share = total / (total + setting["matches"]) if total else 0
    blend = Counter({k: p * (1 - share) for k, p in mass(centre, sd, "t5").items()})
    for c, w in zip(matches, weights, strict=True):
        size = sum(c["pt"])
        if setting.get("version", 1) >= 2:
            size += centre - _centre(sizes, slot, year, fitted, c["year"])
        for k, p in whole_points(max(1, size)).items():
            blend[k] += share * w / total * p
    return {
        "probabilities": {k: p for k, p in sorted(blend.items()) if p},
        "mean": sum(k * p for k, p in blend.items()),
        "curve_mean": centre,
        "curve_sd": sd,
        "curve_cards": int((sizes.year < year).sum()),
        "match_weight": share,
        "matches": [
            {"source": c["source"], "year": c["year"], "pt": c["pt"]} for c in matches
        ],
    }


@dataclass(frozen=True)
class Payment:
    axis: str
    feature: str
    year: int
    value: int


def quote(sizes, slot, year, ability, setting):
    """A price in the same form as a matched historical quote.

    A pair needs evidence for each ability, not for the exact combination.
    """
    known = sizes.year < year
    abilities = parts(ability)
    columns = [sizes.start + ABILITIES.index(a) for a in abilities]
    printed = sizes.x[:, columns] > 0
    if not (known[:, None] & printed).any(axis=0).all():
        return None
    has = printed.all(axis=1)
    coef = sizes.fit(year, setting["half_life"], setting["shrink"])
    mean = price(coef, slot, year, ability)
    if ability in DRAWBACKS:
        mean = min(0.0, mean)
    extra = {}
    if len(abilities) > 1:
        extra = pair_price(coef, slot, year, ability)
        mean = extra.pop("price")
    odds = whole_points(mean)
    summary = {
        "axis": "stats",
        "feature": ability,
        "before": year,
        "rarity": slot["rarity"],
        "half_life": setting["half_life"],
        "cards": int((known & has).sum()),
        "latest_year": max(sizes.year[known & has].tolist(), default=None),
        "probabilities": odds,
        "mean": mean,
        **extra,
    }
    payments = [Payment("stats", ability, year, v) for v in odds]
    return summary, payments, list(odds.values())


def errors(sizes, half_life, shrink, start, stop):
    """Squared miss, in variance units, on creatures with at least one ability."""
    out = []
    has = sizes.x[:, sizes.start :].any(axis=1)
    for year in range(start, stop):
        due = np.flatnonzero((sizes.year == year) & has)
        if len(due):
            coef = sizes.fit(year, half_life, shrink)
            gap = sizes.y[due] - sizes.x[due] @ coef
            out += zip(due.tolist(), (sizes.weight[due] * gap**2).tolist(), strict=True)
    return out


def tune(sizes, simple):
    """Choose on 2010–19 only. `simple(setting, start, stop)` scores finished cards."""
    version = {k: v for k, v in sizes.setting.items() if k == "version"}
    tried = []
    for half in HALF_LIVES:
        for shrink in SHRINKS if half else (SHRINKS[0],):
            loss = [e for _, e in errors(sizes, half, shrink, TUNE_YEAR, TEST_YEAR)]
            tried.append(
                {"half_life": half, "shrink": shrink, "error": float(np.mean(loss))}
            )
    best = min(tried, key=lambda r: round(r["error"], 10))
    fitted = {k: best[k] for k in ("half_life", "shrink")}
    finished = []
    for matches in MATCHES:
        for scale in SCALES:
            setting = {**version, **fitted, "matches": matches, "scale": scale}
            finished.append(
                {
                    "matches": matches,
                    "scale": scale,
                    "crps": simple(setting, TUNE_YEAR, TEST_YEAR),
                }
            )
    last = min(finished, key=lambda r: round(r["crps"], 10))
    return {
        "chosen": {
            **version,
            **fitted,
            "matches": last["matches"],
            "scale": last["scale"],
        },
        "years": tried,
        "finish": finished,
    }


def finished_score(odds, actual):
    result = score(odds, [actual])
    mean = sum(k * p for k, p in odds.items())
    return {
        "crps": result["crps"],
        "coverage": result["coverage"],
        "error": actual - mean,
    }
