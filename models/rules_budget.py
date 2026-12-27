"""Year-weighted body forecasts with parsed rules and monotone amount prices."""

import json
from collections import Counter, defaultdict
from math import sqrt
from pathlib import Path

import numpy as np
from scipy.linalg import cholesky, solve_triangular
from scipy.optimize import nnls
from scipy.sparse import csr_matrix

from models.creature_size import (
    ABILITIES,
    BASE_RIDGE,
    CURRENT,
    RIDGE,
    Sizes,
    text_price,
)
from models.rules_core import describe_rules

DATA = Path(__file__).resolve().parents[1] / "data/rules_features_v1.json"
READER = {**CURRENT, "version": 4, "amounts": False, "color": False}
AMOUNTS = {**READER, "amounts": True}
RULES = {**AMOUNTS, "color": True}
FACT_RIDGE = 20
COLOR_RIDGE = 80


def load_rules(data, creatures, path=DATA):
    """Join by checked set and name. Never silently attach a different card's text."""
    table = json.loads(path.read_bytes())
    if table["source"] != data["source"]:
        raise ValueError("Rules and creatures come from different catalogues")
    rows = []
    for r, (code, name, abilities, words, encoded) in zip(
        creatures, table["rows"], strict=True
    ):
        if (code, name) != (r["set"], r["name"]):
            raise ValueError("Rules and creature names differ")
        facts = {table["names"][i]: v for i, v in encoded}
        rows.append(
            {**r, "abilities": abilities, "mixed": [], "words": words, "facts": facts}
        )
    return rows


def generic_words(words, facts):
    # A known amount has its own price curve. Avoid billing the generic
    # presence of rules text as well. Unread sentences still pay by length.
    # A mana payment on ward or cycling modifies the cost of an existing
    # ability. Its level can be unsupported even when the keyword is priced.
    if "unread" not in facts and any(
        k.startswith("amount: ") and k not in ("amount: ward", "amount: cycling")
        for k in facts
    ):
        return 0
    return words


def terms(facts, abilities, pips, setting):
    """Signed model inputs. A larger payment for cycling makes it less desirable."""
    out = {}
    for key, n in facts.items():
        if key.startswith("amount: "):
            if setting["amounts"]:
                name = key.removeprefix("amount: ")
                out[key] = sqrt(n) if name == "cycling" else -sqrt(n)
                if name in ("scry", "surveil", "draw"):
                    out["amount: card selection"] = -sqrt(n) + out.get(
                        "amount: card selection", 0
                    )
        else:
            out[key] = n
    if setting["color"] and "flying" in abilities:
        colors = set(pips) or {"C"}
        for c in sorted(colors):
            out["flying in " + c] = 1 / len(colors)
    return out


def constrained_fit(gram, target, n):
    """Solve a ridge system with nonnegative last n coefficients.

    Cholesky gives an upper triangular least squares problem. The free
    columns can fit its first rows exactly, leaving only n rows for NNLS.
    """
    upper = cholesky(gram)
    rhs = solve_triangular(upper.T, target, lower=True)
    if not n:
        return solve_triangular(upper, rhs)
    tail = nnls(upper[-n:, -n:], rhs[-n:])[0]
    head = solve_triangular(upper[:-n, :-n], rhs[:-n] - upper[:-n, -n:] @ tail)
    return np.r_[head, tail]


class RuleSizes(Sizes):
    """Append sparse text columns. Fit from strictly earlier years, as in Sizes."""

    def __init__(self, creatures, setting=RULES):
        super().__init__(
            [{**r, "words": generic_words(r["words"], r["facts"])} for r in creatures],
            setting,
        )
        # Shape donors and the residual spread still require genuinely simple cards.
        self.creatures = creatures
        self.simple = np.array([not r["words"] for r in creatures])
        self.evidence = {}
        self.base = self.x.shape[1]
        extras = [
            terms(r["facts"], r["abilities"], r["pips"], setting)
            for r in self.creatures
        ]
        names = {k for extra in extras for k in extra}
        amounts = sorted(
            k
            for k in names
            if k.startswith(
                ("amount: ", "pay mana", "pay life", "pay discard", "pay sacrifice")
            )
        )
        self.names = sorted(names - set(amounts)) + amounts
        self.n = len(amounts)
        self.index = {k: self.base + i for i, k in enumerate(self.names)}
        self.x = np.pad(self.x, ((0, 0), (0, len(names))))
        for i, extra in enumerate(extras):
            for k, v in extra.items():
                self.x[i, self.index[k]] = v
        self.sparse = csr_matrix(self.x)

    def fit(self, before, half_life, shrink, year=None):
        year = before if year is None else year
        key = before, half_life, shrink, year
        if key in self.memo:
            return self.memo[key]
        known = self.year < before
        if not known.any():
            raise ValueError("No creature predates the forecast year")
        x = self.sparse[known]
        y, w = self.y[known], self.weight[known]
        extra = np.array(
            [
                COLOR_RIDGE if k.startswith("flying in ") else FACT_RIDGE
                for k in self.names
            ]
        )

        def solve(weights, penalty, prior):
            gram = (x.T @ x.multiply(weights[:, None])).toarray()
            gram[np.diag_indices_from(gram)] += penalty
            return constrained_fit(gram, x.T @ (weights * y) + penalty * prior, self.n)

        beta = solve(w, np.r_[np.full(self.base, RIDGE), extra], 0)
        if half_life:
            near = w * 2.0 ** (-abs(self.year[known] - year) / half_life)
            penalty = np.r_[
                np.full(self.start, BASE_RIDGE),
                np.full(len(ABILITIES), shrink),
                2 * extra,
            ]
            beta = solve(near, penalty, beta)
        self.memo[key] = beta
        return beta

    def support(self, year):
        if year not in self.evidence:
            counts = defaultdict(Counter)
            for r in self.creatures:
                if r["year"] < year:
                    for k, v in terms(
                        r["facts"], r["abilities"], r["pips"], self.setting
                    ).items():
                        counts[k][v] += 1
            self.evidence[year] = counts
        return self.evidence[year]

    def price_rules(self, slot, year, text):
        """Break down the signed forecast before applying the budget's price floors."""
        abilities, words, facts, trace = describe_rules(text)
        coef = self.fit(year, self.setting["half_life"], self.setting["shrink"])
        base = coef[: self.base].copy()
        items = {}
        counts = self.support(year)
        evidence = {}
        color = 0.0
        for key, value in terms(facts, abilities, slot["pips"], self.setting).items():
            j = self.index.get(key)
            seen = counts.get(key, Counter())
            evidence[key] = {"cards": sum(seen.values()), "exact": seen[value]}
            if j is None or not seen:
                trace["unpriced"].append(key)
                continue
            if (
                key.startswith("amount: ")
                and coef[j] == 0
                and key != "amount: card selection"
            ):
                pooled = (
                    key in ("amount: scry", "amount: surveil", "amount: draw")
                    and coef[self.index["amount: card selection"]] > 0
                )
                if not pooled:
                    trace["unpriced"].append(key)
            if key.startswith("flying in "):
                color -= float(coef[j] * value)
            else:
                items[key] = -float(coef[j] * value)
        base[self.start + ABILITIES.index("flying")] -= color
        prices = text_price(
            base, slot, year, abilities, generic_words(words, facts), signed_text=True
        )
        if words:
            items["shared text and unread words"] = prices.get("rules_text", 0.0)
            raw = sum(items.values())
            prices["rules_text"] = max(0.0, raw)
            if raw < 0:
                items["price floor"] = -raw
        trace.update(items=items, flying_adjustment=color, evidence=evidence)
        return abilities, prices, trace
