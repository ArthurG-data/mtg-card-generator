"""Rolling calendar-year forecasts of observable payments on development products."""

from collections import defaultdict
from statistics import mean

from models.temporal_prices import distribution, quantile

HALF_LIVES = (None, 15, 7, 3)
AXES = ("body", "stats", "mana", "timing")
TEST_YEAR = 2020
TUNE_YEAR = 2010


def crps(mass, actual):
    """Discrete CRPS in original units. A point forecast reduces to absolute error."""
    error = sum(p * abs(value - actual) for value, p in mass.items())
    spread = sum(p * q * abs(a - b) for a, p in mass.items() for b, q in mass.items())
    return error - spread / 2


def score(mass, values):
    """One vote per variant and feature even when many earlier controls exist."""
    lo, hi = quantile(mass, 0.1), quantile(mass, 0.9)
    return {
        "crps": mean(crps(mass, v) for v in values),
        "coverage": mean(lo <= v <= hi for v in values),
        "width": hi - lo,
    }


def targets(rows):
    cases = defaultdict(list)
    pools = defaultdict(list)
    for r in rows:
        pools[r.pool].append(r)
        if r.year >= TUNE_YEAR and (r.axis == "body" or r.reference_year < r.year):
            cases[r.pool, r.variant, r.year].append(r)
    for (pool, variant, year), group in cases.items():
        yield pools[pool], variant, year, group


def tune(rows):
    scores = {axis: {half: [] for half in HALF_LIVES} for axis in AXES}
    for pool, _, year, group in targets(rows):
        if year >= TEST_YEAR:
            continue
        for half in HALF_LIVES:
            result = distribution(pool, year, half)
            if result:
                scores[group[0].axis][half].append(
                    score(result[0], [r.value for r in group])["crps"]
                )
    fitted = {}
    for axis, candidates in scores.items():
        metrics = [
            {
                "half_life": half,
                "n": len(losses),
                "crps": mean(losses) if losses else None,
            }
            for half, losses in candidates.items()
        ]
        # In a tie (or without evidence) prefer uniform weights.
        best = min(metrics, key=lambda m: round(m["crps"], 10) if m["n"] else 0)
        fitted[axis] = {"half_life": best["half_life"], "candidates": metrics}
    return fitted


def aggregate(scores):
    if not scores:
        return {"n": 0, "crps": None, "coverage": None, "width": None}
    return {
        "n": len(scores),
        **{key: mean(s[key] for s in scores) for key in ("crps", "coverage", "width")},
    }


def improvement_range(cases, baseline):
    """Sensitivity of the paired score improvement to omitting one evaluation product."""
    by_product = defaultdict(list)
    for case in cases:
        by_product[case["variant"].split()[0]].append(
            case[baseline]["crps"] - case["weighted"]["crps"]
        )
    if len(by_product) < 2:
        return None
    values = [
        mean(d for code, ds in by_product.items() if code != skip for d in ds)
        for skip in by_product
    ]
    return [min(values), max(values)]


def evaluate(rows, fitted):
    results = {axis: [] for axis in AXES}
    for pool, variant, year, group in targets(rows):
        if year < TEST_YEAR:
            continue
        r = group[0]
        half = fitted[r.axis]["half_life"]
        values = [x.value for x in group]
        case = {
            "variant": variant,
            "year": year,
            "feature": r.feature,
            "values": values,
            "background": r.background,
        }
        for name, life, packages in (
            ("uniform", None, True),
            ("weighted", half, True),
            ("plain", half, False),
        ):
            forecast = distribution(pool, year, life, packages=packages)
            case[name] = score(forecast[0], values) if forecast else None
        results[r.axis].append(case)
    summary = {}
    for axis, cases in results.items():
        scored = [c for c in cases if c["weighted"]]
        common = [c for c in scored if c["plain"]]
        summary[axis] = {
            "targets": len(cases),
            "products": len({c["variant"].split()[0] for c in scored}),
            "designs": len({c["variant"] for c in scored}),
            "uniform": aggregate([c["uniform"] for c in scored]),
            "weighted": aggregate([c["weighted"] for c in scored]),
            "plain": aggregate([c["plain"] for c in common]),
            "with_packages_on_common": aggregate([c["weighted"] for c in common]),
            "decay_improvement_range": improvement_range(scored, "uniform"),
            "package_improvement_range": improvement_range(common, "plain"),
            "cases": cases,
        }
    return summary
