"""Forecast a creature's P+T budget as a distribution over whole numbers.

A curve pools every vanilla by mana value, coloured pips, colour, rarity and
year. Cards with exactly the same cost then pull the forecast towards them.
"""

from collections import Counter
from math import atan, erf, exp, lgamma, log, pi, sqrt
from statistics import mean

import numpy as np

from models.price_backtest import TEST_YEAR, TUNE_YEAR, score

RARITIES = ("common", "uncommon")
SHAPES = ("poisson", "normal", "t5")
SPREADS = (0, 0.25, 0.5)
MATCHES = (0, 1, 2, 4, 8)
GRID = [
    {"shape": shape, "spread": spread, "matches": matches}
    for shape in SHAPES
    for spread in (SPREADS if shape != "poisson" else (0,))
    for matches in MATCHES
]
HALF_LIFE = 7
COLOUR_SHRINK = 4
TERMS = ("base", "mana", "pips", "rarity", "year", *"WUBRG")
TOP = 40


def vanillas(designs):
    return [
        {**c, "source": key}
        for key, c in sorted(designs["cards"].items())
        if c["kind"] == "vanilla" and c["rarity"] in RARITIES
    ]


def _row(slot, year):
    pips = slot["pips"]
    return [
        1,
        slot["mv"],
        len(pips),
        slot["rarity"] == "uncommon",
        (year - 2015) / 10,
        *((c in pips) / max(1, len(set(pips))) for c in "WUBRG"),
    ]


def fit(cards, year, spread):
    """Weighted least squares. Colour effects shrink to zero unless cards insist."""
    known = [c for c in cards if c["year"] < year]
    x = np.array([_row(c, c["year"]) for c in known], float)
    y = np.array([sum(c["pt"]) for c in known], float)
    penalty = np.diag([1e-6] * 5 + [COLOUR_SHRINK] * 5)
    w = np.ones(len(y))
    for _ in range(3 if spread else 1):
        coef = np.linalg.solve(x.T @ (x * w[:, None]) + penalty, x.T @ (y * w))
        centre = np.maximum(1, x @ coef)
        w = centre ** (-2 * spread)
    residual = float(sum(w * (y - x @ coef) ** 2))
    return {
        "coef": dict(zip(TERMS, map(float, coef), strict=True)),
        "scale": sqrt(residual / max(1, len(y) - len(TERMS))),
        "spread": spread,
        "cards": len(known),
    }


def terms(curve, slot, year):
    values = dict(zip(TERMS, _row(slot, year), strict=True))
    parts = {k: curve["coef"][k] * float(v) for k, v in values.items()}
    colour = sum(parts.pop(c) for c in "WUBRG")
    return {**parts, "colour": colour}


def _below(z, shape):
    if shape == "normal":
        return (1 + erf(z / sqrt(2))) / 2
    # Student t with five degrees of freedom, rescaled to unit variance.
    u = z * sqrt(5 / 3) / sqrt(5)
    tail = u / (1 + u * u)
    return 0.5 + (tail * (1 + 2 / (3 * (1 + u * u))) + atan(u)) / pi


def mass(centre, sd, shape):
    """Round a bell curve to whole P+T of at least one, or use a Poisson count."""
    centre = max(1, centre)
    if shape == "poisson":
        p = {k: exp(k * log(centre) - centre - lgamma(k + 1)) for k in range(1, TOP)}
    elif shape in SHAPES:
        p = {
            k: _below((k + 0.5 - centre) / sd, shape)
            - _below((k - 0.5 - centre) / sd, shape)
            for k in range(1, TOP)
        }
    else:
        raise ValueError("Unsupported shape")
    p = {k: v for k, v in p.items() if v > 1e-6}
    total = sum(p.values())
    return {k: v / total for k, v in p.items()}


def _exact(cards, slot, year):
    fields = ("mv", "pips", "rarity", "family", "frame")
    return [
        c for c in cards if c["year"] < year and all(c[f] == slot[f] for f in fields)
    ]


def forecast(cards, slot, year, setting, *, curve=None):
    """Blend the curve with exact matches. Rarities without evidence stay unknown."""
    if slot["rarity"] not in RARITIES:
        return None
    curve = curve or fit(cards, year, setting["spread"])
    parts = terms(curve, slot, year)
    centre = sum(parts.values())
    sd = curve["scale"] * max(1, centre) ** setting["spread"]
    smooth = mass(centre, sd, setting["shape"])
    matches = _exact(cards, slot, year)
    weights = [2 ** ((c["year"] - year) / HALF_LIFE) for c in matches]
    total = sum(weights)
    share = total / (total + setting["matches"]) if total else 0
    blend = Counter({k: p * (1 - share) for k, p in smooth.items() if share < 1})
    for c, w in zip(matches, weights, strict=True):
        blend[sum(c["pt"])] += share * w / total
    return {
        "probabilities": dict(sorted(blend.items())),
        "mean": sum(k * p for k, p in blend.items()),
        "curve_mean": centre,
        "curve_sd": sd,
        "terms": parts,
        "curve_cards": curve["cards"],
        "match_weight": share,
        "matches": [
            {"source": c["source"], "year": c["year"], "pt": c["pt"]} for c in matches
        ],
    }


def backtest(cards, setting, start, stop):
    """Forecast each year's vanillas from strictly earlier cards."""
    scores, matched = [], []
    for year in range(start, stop):
        due = [c for c in cards if c["year"] == year]
        if not due:
            continue
        curve = fit(cards, year, setting["spread"])
        for c in due:
            f = forecast(cards, c, year, setting, curve=curve)
            actual = sum(c["pt"])
            result = score(f["probabilities"], [actual])
            scores.append(result)
            if f["matches"]:
                alone = forecast(
                    cards, c, year, {**setting, "matches": 0}, curve=curve
                )["probabilities"]
                matched.append((result, score(alone, [actual])))
    return {
        "n": len(scores),
        "crps": mean(s["crps"] for s in scores),
        "coverage": mean(s["coverage"] for s in scores),
        "matched": {
            "n": len(matched),
            "crps": mean(a["crps"] for a, _ in matched),
            "coverage": mean(a["coverage"] for a, _ in matched),
            "exact_crps": mean(b["crps"] for _, b in matched),
            "exact_coverage": mean(b["coverage"] for _, b in matched),
        },
    }


def tune(cards, grid=GRID):
    """Choose on 2010–19 only. Prefer the earlier entry on ties."""
    tried = [{"setting": s, **backtest(cards, s, TUNE_YEAR, TEST_YEAR)} for s in grid]
    best = min(tried, key=lambda r: round(r["crps"], 10))
    return {"chosen": best["setting"], "candidates": tried}
