"""Empirical one-feature price distributions with chronological information cutoffs."""

from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from math import isfinite
from random import Random

from models.vanilla_budget import mana


@dataclass(frozen=True)
class Evidence:
    axis: str
    feature: str
    family: str
    rarity: str
    frame: str
    group: str
    background: str
    variant: str
    year: int
    reference: str
    reference_year: int
    value: int
    body: tuple[int, int] | None = None

    @property
    def pool(self):
        # Vanilla budgets never borrow across costs. For component prices, the
        # underlying comparisons are exact, then we pool the observed changes.
        return (
            self.axis,
            self.feature,
            self.family,
            self.rarity,
            self.frame,
            self.group if self.axis == "body" else None,
        )

    @property
    def available(self):
        return max(self.year, self.reference_year)


def cost_key(cost):
    price = mana(cost)
    if not price or price[0] <= 0:
        raise ValueError("Expected a positive fixed mana cost")
    return f"{price[0]}:{price[1]}"


def _key(card, axis, package):
    if axis == "stats":
        fixed = cost_key(card.cost)
    elif axis == "mana":
        fixed = f"{card.pt[0]}/{card.pt[1]}:{card.pips}"
    else:
        fixed = f"{card.pips}:{card.rules}"
    return card.family, card.rarity, card.frame, fixed, package


def observations(cards):
    """Pair fully recognized designs before applying either card's availability date."""
    index = defaultdict(list)
    for c in cards:
        if c.pt:
            for axis in ("stats", "mana"):
                index[_key(c, axis, c.kind)].append(c)
        elif c.kind == "sorcery":
            index[_key(c, "timing", "sorcery")].append(c)

    for c in cards:
        if c.kind == "vanilla":
            yield Evidence(
                "body",
                "vanilla",
                c.family,
                c.rarity,
                c.frame,
                cost_key(c.cost),
                "",
                c.key,
                c.year,
                "",
                c.year,
                sum(c.pt),
                c.pt,
            )
            continue
        if c.kind == "sorcery":
            continue
        parts = c.kind.split("+")
        for feature in parts:
            other = "+".join(part for part in parts if part != feature)
            reference = other or ("vanilla" if c.pt else "sorcery")
            for axis in ("stats", "mana") if c.pt else ("timing",):
                key = _key(c, axis, reference)
                for base in index[key]:
                    delta = (
                        sum(base.pt) - sum(c.pt) if axis == "stats" else c.mv - base.mv
                    )
                    yield Evidence(
                        axis,
                        feature,
                        c.family,
                        c.rarity,
                        c.frame,
                        key[3],
                        other,
                        c.key,
                        c.year,
                        base.key,
                        base.year,
                        delta,
                    )


def distribution(rows, year, half_life=None, *, packages=True):
    """One pool. Empty support stays unknown. Both sides must predate the target year."""
    if half_life is not None and (not isfinite(half_life) or half_life <= 0):
        raise ValueError("Half-life must be positive and finite")
    sample = [r for r in rows if r.available < year and (packages or not r.background)]
    if not sample:
        return None
    if len({r.pool for r in sample}) != 1:
        raise ValueError("Choose a single price pool")
    # Each matched group has unit mass before decay, regardless of how many
    # pairs it generated. Midpoint decay gives the geometric mean of the two weights.
    counts = Counter((r.group, r.background) for r in sample)
    dates = [(r.year + r.reference_year) / 2 for r in sample]
    latest = max(dates)
    weights = [
        (2 ** ((date - latest) / half_life) if half_life else 1)
        / counts[r.group, r.background]
        for r, date in zip(sample, dates, strict=True)
    ]
    total = sum(weights)
    mass = Counter()
    for r, w in zip(sample, weights, strict=True):
        mass[r.value] += w / total
    return dict(sorted(mass.items())), sample, weights


def quantile(mass, q):
    cumulative = 0
    for value, p in sorted(mass.items()):
        cumulative += p
        if cumulative >= q - 1e-12:
            return value
    return max(mass)


def lookup(
    rows,
    *,
    year,
    axis,
    feature,
    family,
    rarity,
    half_life,
    frame="Creature",
    cost=None,
    packages=True,
):
    """Return a forecast with its evidence and weights, ready for seeded draws."""
    if axis not in {"body", "stats", "mana", "timing"}:
        raise ValueError("Unsupported price axis")
    if axis == "timing":
        frame = "spell"
    if (axis == "body") != (cost is not None):
        raise ValueError("Supply a cost only for a vanilla body")
    pool = (
        axis,
        feature,
        family,
        rarity,
        frame,
        cost_key(cost) if cost is not None else None,
    )
    selected = distribution(
        (r for r in rows if r.pool == pool), year, half_life, packages=packages
    )
    if selected is None:
        return None
    mass, sample, weights = selected
    result = {
        "axis": axis,
        "feature": feature,
        "before": year,
        "family": family,
        "rarity": rarity,
        "frame": frame,
        "cost": cost,
        "half_life": half_life,
        "packages": packages,
        "seed": None,
        "groups": len({(r.group, r.background) for r in sample}),
        "observations": len(sample),
        "latest_year": max(r.available for r in sample),
        "probabilities": mass,
        "mean": sum(k * p for k, p in mass.items()),
        "interval_80": [quantile(mass, 0.1), quantile(mass, 0.9)],
    }
    return result, sample, weights


def pick(found, seed):
    """One historical body or payment. The same seed always gives the same source."""
    _, sample, weights = found
    return Random(seed).choices(sample, weights=weights, k=1)[0]


def quote(rows, *, seed, **query):
    """Return the discrete forecast and a reproducible historical payment example."""
    found = lookup(rows, **query)
    if found is None:
        return None
    return {**found[0], "seed": seed, "draw": asdict(pick(found, seed))}


def forecast(snapshot, *, axis, year, **kwargs):
    """Use the setting selected on 2010–19 without leaking it into earlier years."""
    if year < snapshot["test_start"]:
        raise ValueError("Forecast year predates model selection")
    return quote(
        (Evidence(**r) for r in snapshot["evidence"]),
        axis=axis,
        year=year,
        half_life=snapshot["fitted"][axis]["half_life"],
        **kwargs,
    )
