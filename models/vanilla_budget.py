"""Historical price contrasts. Change one component and one payment axis at a time."""

import itertools
import re
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from math import isfinite
from statistics import mean, median

from models.mechanics import Effect, Mechanic, normalize, parse_draw

ERAS = ("before_2010", "2010s", "2020_onward")


def era(year):
    return ERAS[0] if year < 2010 else ERAS[1] if year < 2020 else ERAS[2]


RARITIES = ("common", "uncommon", "rare", "mythic")
KEYWORDS = ("flying", "reach", "haste", "vigilance", "lifelink", "trample", "defender")
PACKAGE_KEYWORDS = frozenset(KEYWORDS) | {
    "first strike",
    "double strike",
    "deathtouch",
    "menace",
    "hexproof",
    "flash",
    "indestructible",
    "prowess",
}
DRAW = Mechanic("self_etb", (Effect("draw"),))
DRAW_LOSS = Mechanic("self_etb", (Effect("draw"), Effect("lose_life")))
COST = re.compile(r"(?:\{(\d+)\})?((?:\{[WUBRG]\})*)")


def mana(cost):
    """Return mana value and a multiset preserving colour and multiplicity."""
    match = COST.fullmatch(cost)
    if not match or not cost:
        return None
    pips = "".join(sorted(re.findall("[WUBRG]", match[2])))
    return int(match[1] or 0) + len(pips), pips


@dataclass(frozen=True)
class Card:
    name: str
    code: str
    year: int
    family: str
    rarity: str
    cost: str
    mv: int
    pips: str
    frame: str
    kind: str
    pt: tuple[int, int] | None = None
    rules: str = ""

    @property
    def key(self):
        return f"{self.code} {self.name}"


def package_kind(rules, keywords):
    """Require exact keyword metadata and complete, independently understood lines."""
    parts = []
    for line in rules.splitlines():
        if parse_draw(line) == DRAW:
            parts.append("draw")
        else:
            names = line.split(", ")
            if not set(names) <= PACKAGE_KEYWORDS:
                return None
            parts.extend(names)
    if not parts or len(set(parts)) != len(parts) or set(parts) - {"draw"} != keywords:
        return None
    return "+".join(sorted(parts))


def classify(product, c, *, packages=False):
    """Accept complete cards only. Never strip an unmatched line from a treatment."""
    if c["reprint"] or c["layout"] != "normal" or c["supers"]:
        return None
    price = mana(c["cost"])
    if not price or price[0] <= 0 or price[0] != c["mv"]:
        return None
    rules = normalize(c["text"].strip())
    frame = " ".join(sorted(c["front"]))
    pt = None
    if frame in ("Instant", "Sorcery"):
        if not rules or c["subs"]:
            return None
        kind, frame = frame.lower(), "spell"
    elif "Creature" in c["front"]:
        if not all(str(c[k]).isdigit() for k in ("power", "toughness")):
            return None
        pt = int(c["power"]), int(c["toughness"])
        if not pt[1]:
            return None
        keywords = {k.lower() for k in c["kw"]}
        if not rules and not keywords:
            kind = "vanilla"
        elif packages:
            kind = package_kind(rules, keywords)
            if kind is None:
                return None
        elif rules in KEYWORDS and keywords == {rules}:
            kind = rules
        elif (
            keywords == {"flying"}
            and rules.startswith("flying\n")
            and parse_draw(rules.split("\n", 1)[1]) == DRAW
        ):
            kind = "flying_draw"
        elif not keywords and len(rules.splitlines()) == 1:
            kind = {DRAW: "draw", DRAW_LOSS: "draw_loss"}.get(parse_draw(rules))
            if kind is None:
                return None
        else:
            return None
        rules = ""
    else:
        return None
    return Card(
        c["name"],
        c["code"],
        int(product["release"][:4]),
        product["family"],
        c["rarity"],
        c["cost"],
        *price,
        frame,
        kind,
        pt,
        rules,
    )


def sample_budget(
    summary, cost, rarity, family, rng, *, frame="Creature", premiums=None, period=None
):
    """Sample a joint vanilla body. Explicit design premiums replace historical rarity conditioning."""
    if period is not None and period not in ERAS:
        raise ValueError("Unsupported period")
    price = mana(cost)
    if rarity not in RARITIES or not price or not price[0]:
        raise ValueError("Unsupported rarity or mana cost")
    if premiums is not None and (
        set(premiums) != set(RARITIES)
        or premiums["common"] != 0
        or not all(
            isfinite(premiums[b]) and premiums[a] < premiums[b]
            for a, b in itertools.pairwise(RARITIES)
        )
    ):
        raise ValueError("Use strictly increasing P+T premiums starting at zero")
    reference = rarity if premiums is None else "common"
    matches = [
        k
        for k, c in summary["cards"].items()
        if c["kind"] == "vanilla"
        and (period is None or era(c["year"]) == period)
        and c["family"] == family
        and c["frame"] == frame
        and c["rarity"] == reference
        and (c["mv"], c["pips"]) == price
    ]
    if not matches:
        return None
    key = rng.choice(sorted(matches))
    pt = summary["cards"][key]["pt"]
    bonus = 0 if premiums is None else premiums[rarity]
    return {
        "reference": key,
        "support": len(matches),
        "reference_rarity": reference,
        "rarity": rarity,
        "pt": list(pt),
        "period": period,
        "designer_bonus": bonus,
        "budget_pt": sum(pt) + bonus,
    }


def _group(card, axis, pooled):
    key = (None if pooled else card.family, card.frame)
    if axis == "rarity":
        return (*key, card.mv, card.pips)
    if axis == "commitment":
        return (*key, card.mv, card.rarity, card.pips[0])
    key += (card.rarity, card.pips)
    if axis == "stats":
        return (*key, card.mv)
    return (*key, card.pt, card.rules)


def _delta(base, changed, axis):
    if axis == "mana":
        return changed.mv - base.mv
    if axis in ("commitment", "rarity"):
        return sum(changed.pt) - sum(base.pt)
    return sum(base.pt) - sum(changed.pt)


def _measure(groups, skip=None):
    """Equal weight per group after averaging eligible pairs inside the group."""
    return [
        mean(values)
        for pairs in groups.values()
        if (values := [d for a, b, d in pairs if skip not in (a.code, b.code)])
    ]


def contrast(controls, variants, axis, *, pooled=False, years=None, details=False):
    index = defaultdict(list)
    for card in controls:
        index[_group(card, axis, pooled)].append(card)
    groups = defaultdict(list)
    for b in variants:
        key = _group(b, axis, pooled)
        for a in index[key]:
            if years is None or abs(a.year - b.year) <= years:
                groups[key].append((a, b, _delta(a, b, axis)))
    values = _measure(groups)
    pairs = [pair for group in groups.values() for pair in group]
    result = {
        "eligible": len(variants),
        "matched": len({b.key for _, b, _ in pairs}),
        "controls": len({a.key for a, _, _ in pairs}),
        "groups": len(groups),
        "mean": mean(values) if values else None,
        "median": median(values) if values else None,
    }
    if details:
        if axis == "stats" and groups:
            for i, stat in enumerate(("power", "toughness")):
                result[stat + "_given_up"] = mean(
                    mean(a.pt[i] - b.pt[i] for a, b, _ in group)
                    for group in groups.values()
                )
        result["group_means"] = values
        codes = {c.code for a, b, _ in pairs for c in (a, b)}
        omitted = [mean(v) for code in sorted(codes) if (v := _measure(groups, code))]
        result["leave_one_set_out"] = (
            [min(omitted), max(omitted)]
            if len(omitted) == len(codes) and omitted
            else None
        )
        result["matches"] = [
            [[a.key, b.key, d] for a, b, d in group] for group in groups.values()
        ]
    return result


def study(cards):
    by_kind = defaultdict(list)
    for c in cards:
        by_kind[c.kind].append(c)
    vanilla = by_kind["vanilla"]
    results = {}
    keep = {c.key for c in cards if c.pt}

    def compare(name, a, b, axis):
        primary = contrast(a, b, axis, details=True)
        for group in primary["matches"]:
            for left, right, _ in group:
                keep.update((left, right))
        results[name] = {
            "same_family": primary,
            "by_era": {
                period: contrast(
                    [c for c in a if era(c.year) == period],
                    [c for c in b if era(c.year) == period],
                    axis,
                )
                for period in ERAS
            },
            "within_5_years": contrast(a, b, axis, years=5),
            "all_families": contrast(a, b, axis, pooled=True),
        }

    for rarity in RARITIES[1:]:
        compare(
            rarity,
            [c for c in vanilla if c.rarity == "common"],
            [c for c in vanilla if c.rarity == rarity],
            "rarity",
        )
    compare(
        "second_pip",
        [c for c in vanilla if len(c.pips) == 1],
        [c for c in vanilla if len(c.pips) == 2 and len(set(c.pips)) == 1],
        "commitment",
    )
    for kind in ("draw", *KEYWORDS, "draw_loss", "flying_draw"):
        # Loss changes just one thing relative to plain draw. Do not infer a
        # life credit by subtracting two different colours' vanilla contrasts.
        base_kind = {"draw_loss": "draw", "flying_draw": "flying"}.get(kind, "vanilla")
        controls = by_kind[base_kind]
        for axis in ("stats", "mana"):
            compare(f"{kind}_{axis}", controls, by_kind[kind], axis)
    compare("instant", by_kind["sorcery"], by_kind["instant"], "mana")
    return {
        "cards": {c.key: asdict(c) for c in cards if c.key in keep},
        "counts": dict(Counter(c.kind for c in cards)),
        "vanilla_rarity": {r: sum(c.rarity == r for c in vanilla) for r in RARITIES},
        "comparisons": results,
    }
