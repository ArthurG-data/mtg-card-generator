"""Estimate type-adjusted effect prices and test transfer on later designs."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from scipy.special import ndtr
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import Ridge

from models.color_bodies import BodyAvailability, training_rows
from models.mana_layers import (
    COLOR_POWER,
    SUPPORT,
    example,
    features,
    forecast,
    frozen_prices,
    score,
)
from models.vanilla_budget import mana
from scripts.audit_ability_pricing import comparison
from scripts.audit_mana_layers import FOLDS
from scripts.audit_vanilla import development_sample
from scripts.effect_matches import contrasts, sensitivity, shift_draw, spell_draw
from scripts.effect_text import read_effect
from scripts.frozen_prices import check

HOSTS = ("Creature", "Instant", "Sorcery", "Enchantment")
FITS = ("separate", "shared", "partial")
METHODS = ("current", *FITS, "local_blend", "blend")
FAMILIES = ("draw", "destroy", "exile", "shrink", "damage")


def catalogue(path):
    _, cards = development_sample(path)
    creatures = []
    effects = []
    eligible = []
    for product, card in cards:
        host = next((h for h in HOSTS if h in card["front"]), None)
        if not host:
            continue
        if host == "Creature":
            row = example(product, card)
            if row is None:
                continue
            creatures.append(row)
        else:
            cost = mana(card["cost"])
            if (
                card["reprint"]
                or card["layout"] != "normal"
                or card["supers"]
                or card["rarity"] not in ("common", "uncommon")
                or not cost
                or not 0 < cost[0] <= len(SUPPORT)
                or cost[0] != card["mv"]
            ):
                continue
            row = {
                "name": card["name"],
                "year": int(product["release"][:4]),
                "family": product["family"],
                "mv": cost[0],
                "pips": cost[1],
                "rarity": card["rarity"],
                "set": card["code"],
            }
        eligible.append(dict(row, host=host, text=card["text"]))
        if host == "Creature" and row["stage"] != 2:
            continue
        effect = read_effect(card["text"], host)
        if effect:
            effects.append(dict(row, host=host, effect=effect))
    for actual, expected in zip(creatures, training_rows(), strict=True):
        if any(actual[k] != v for k, v in expected.items()):
            raise ValueError("Changed creature features")
    if len({r["name"] for r in effects}) != len(effects):
        raise ValueError("Duplicate effects across printings")
    return creatures, effects, eligible


def terms(row):
    e = row["effect"]
    colors = set(row["pips"]) or {"C"}
    controls = {
        "pips": len(row["pips"]) - 1,
        "uncommon": int(row["rarity"] == "uncommon"),
        "era": (row["year"] - 2015) / 10,
        "product " + row["family"]: 1,
        **{"color " + c: 1 / len(colors) for c in colors},
    }
    # The main contrasts are relative to drawing one card. Use no printed mana
    # or body information here. Candidate-specific prices enter through the offset.
    effects = {
        "condition": e.gated,
        "payment": e.paid,
        "restricted": e.restricted,
        "flexible": e.flexible,
        "variable": e.variable,
        "aura": e.aura,
        "extra": np.log1p(e.extra),
        "bundled": not e.clean,
        **{"other " + k: 1 for k in e.tags},
    }
    if e.family != "draw":
        effects[e.family] = 1
    if e.family in ("draw", "damage", "shrink") and e.amount is not None:
        effects[e.family + " amount"] = min(e.amount, 7) - 1
    if e.family == "shrink" and e.power is not None:
        effects["power difference"] = (
            np.clip(-e.power - e.amount, -4, 4) if e.amount is not None else 0
        )
    return controls, effects


def design(row, mode):
    controls, effects = terms(row)
    local = row["host"] + " "
    out = {local + k: v for k, v in controls.items()}
    if mode != "separate":
        out.update(effects)
    if mode != "shared":
        scale = 0.5 if mode == "partial" else 1
        out.update({local + k: v * scale for k, v in effects.items()})
    return out


class Estimate:
    """Ridge with unpenalized host means and host-specific residual spread."""

    def __init__(self, train, mode):
        self.mode = mode
        self.vec = DictVectorizer(sparse=False)
        x = self.vec.fit_transform(design(r, mode) for r in train)
        y = np.array([r["price"] for r in train], float)
        hosts = np.array([r["host"] for r in train])
        self.centers = {}
        for host in np.unique(hosts):
            mask = hosts == host
            cx, cy = x[mask].mean(axis=0), y[mask].mean()
            self.centers[host] = cx, cy
            x[mask] -= cx
            y[mask] -= cy
        self.fit = Ridge(alpha=4, fit_intercept=False).fit(x, y)
        errors = y - self.fit.predict(x)
        self.width = {
            h: max(0.25, float(np.std(errors[hosts == h]))) for h in self.centers
        }

    def predict(self, row):
        cx, cy = self.centers[row["host"]]
        x = self.vec.transform([design(row, self.mode)])[0]
        return float((x - cx) @ self.fit.coef_ + cy)


def distribution(location, width, pips):
    """Round continuous mana to integers and accumulate impossible tails at the bounds."""
    cuts = SUPPORT[:-1]
    cdf = ndtr((cuts + 0.5 - np.asarray(location)[..., None]) / width)
    cdf[..., cuts < len(pips)] = 0
    return np.diff(cdf, axis=-1, prepend=0.0, append=1.0)


def posterior(prior, likelihood):
    weights = np.array(list(prior.values())) * likelihood
    if np.any(weights.sum(axis=-1) <= 0):
        raise ValueError("No supported candidate")
    return weights / weights.sum(axis=-1, keepdims=True)


def metrics(row, prices, prior=None, likelihood=None):
    scores = score(prices, np.full(len(prices), row["mv"]))
    out = {"rps": scores[:, 0], "bias": scores[:, 2]}
    if prior is not None:
        probs = posterior(prior, likelihood)
        pts = np.asarray(list(prior))
        out["brier"] = (
            1 - 2 * probs @ np.all(pts == row["pt"], axis=1) + (probs**2).sum(axis=1)
        )
        out["five"] = probs @ (pts[:, 0] >= 5)
    return out


def evaluate(row, fits, base=None, prior=None):
    # Forecast all bodies at once. Row zero represents the printed design.
    offset = 0.0 if base is None else base[1] @ SUPPORT
    preds = [
        distribution(offset + fit.predict(row), fit.width[row["host"]], row["pips"])
        for fit in fits
    ]
    if base is None:
        return metrics(row, np.array(preds))
    prices = np.stack(
        [base[-1], *preds, (base[-1] + preds[0]) / 2, (base[-1] + preds[-1]) / 2]
    )
    return metrics(row, prices[:, 0], prior, prices[:, 1:, row["mv"] - 1])


def results(rows, values, methods):
    sets = np.asarray([r["set"] for r in rows])
    data = {k: np.array([v[k] for v in values]) for k in values[0]}
    groups = {
        "all": np.ones(len(rows), bool),
        "clean": np.array([r["effect"].clean for r in rows]),
    }
    groups["bundled"] = ~groups["clean"]
    groups.update(
        {f: np.array([r["effect"].family == f for r in rows]) for f in FAMILIES}
    )
    if "brier" in data:
        groups["common"] = np.array([r["rarity"] == "common" for r in rows])
        groups["uncommon"] = ~groups["common"]
        groups["black"] = np.array([set(r["pips"]) == {"B"} for r in rows])
        groups["other_colors"] = ~groups["black"]
        groups["black_shrink"] = (
            groups["black"]
            & groups["shrink"]
            & np.array([r["mv"] in (5, 6) for r in rows])
        )
    out = {}
    for label, mask in groups.items():
        if not mask.any():
            continue
        rec = {"n": int(mask.sum()), "sets": len(set(sets[mask]))}
        if "five" in data:
            rec["observed"] = sum(
                r["pt"][0] >= 5 for r, keep in zip(rows, mask, strict=True) if keep
            )
        for i, name in enumerate(methods):
            rec[name] = {
                k: float(v[mask, i].sum() if k == "five" else v[mask, i].mean())
                for k, v in data.items()
            }
            references = list(methods[:2] if "brier" in data else methods[:1])
            if name == "blend":
                references.append("local_blend")
            for ref in references:
                j = methods.index(ref)
                if i <= j or rec["sets"] < 2:
                    continue
                rec[name]["vs_" + ref] = {
                    k: comparison(sets[mask], v[mask, j], v[mask, i])["change_90"]
                    for k, v in data.items()
                    if k in ("rps", "brier")
                }
        out[label] = rec
    return out


def trace(row, train, prior, base, recognized):
    """Repeat the production neighbor lookup for the printed and modal candidates."""
    bodies = list(prior)
    likelihood = base[-1, 1:, row["mv"] - 1]
    weights = posterior(prior, likelihood)
    before = posterior(prior, base[1, 1:, row["mv"] - 1])
    fit = [r for r in train if r["stage"] == 2]
    vec = DictVectorizer(sparse=False)
    x = vec.fit_transform(features(r, 2, "neighbors") for r in fit)

    def candidate(pt):
        q = vec.transform([features(dict(row, pt=pt), 2, "neighbors")])[0]
        d = ((x - q) ** 2).sum(axis=1)
        nearest = np.flatnonzero(d <= np.partition(d, 14)[14] + 1e-10)
        counts = Counter("enters: shrink enemy" in fit[j]["facts"] for j in nearest)
        value = {
            "pt": pt,
            "neighbors": len(nearest),
            "shrink": counts[True],
            "targeted_toughness": sum(fit[j]["name"] in recognized for j in nearest),
            "examples": [fit[j]["name"] for j in np.argsort(d, kind="stable")[:5]],
        }
        if pt not in prior:
            return dict(value, availability=0)
        i = bodies.index(pt)
        return dict(
            value,
            availability=float(prior[pt]),
            cost_likelihood=float(likelihood[i]),
            after_keywords=float(before[i]),
            probability=float(weights[i]),
        )

    return {
        "name": row["name"],
        "mv": row["mv"],
        "printed": candidate(row["pt"]),
        "modal": candidate(bodies[int(weights.argmax())]),
        "five": [
            float(p @ (np.asarray(bodies)[:, 0] >= 5))
            for p in (np.asarray(list(prior.values())), before, weights)
        ],
    }


def fold(creatures, effects, year, end, steps):
    train = [r for r in creatures if r["year"] < year]
    later = [r for r in creatures if year <= r["year"] < end]
    check(year, frozen_prices(train, later))
    past = [r for r in effects if r["year"] < year]
    future = [r for r in effects if year <= r["year"] < end]
    offsets = (
        frozen_prices(train, [r for r in past if r["host"] == "Creature"])[1] @ SUPPORT
    )
    it = iter(offsets)
    priced = [
        dict(r, price=float(r["mv"] - (next(it) if r["host"] == "Creature" else 0)))
        for r in past
    ]
    recognized = {
        r["name"]
        for r in past
        if r["host"] == "Creature" and r["effect"].family == "shrink"
    }
    fits = [Estimate(priced, mode) for mode in FITS]
    availability = BodyAvailability(train, year)
    out = {}
    probes = []
    draw_rows, draw_scores = [], []
    for host in HOSTS:
        rows = [r for r in future if r["host"] == host]
        values = []
        if host == "Creature":
            priors = [availability.probabilities(r["pips"], r["rarity"]) for r in rows]
            queries = [
                q
                for row, prior in zip(rows, priors, strict=True)
                for q in [row] + [dict(row, pt=pt) for pt in prior]
            ]
            forecasts = forecast(COLOR_POWER, train, queries)
            start = 0
            for row, prior in zip(rows, priors, strict=True):
                end_idx = start + 1 + len(prior)
                base = forecasts[:, start:end_idx]
                start = end_idx
                values.append(evaluate(row, fits, base, prior))
                if (
                    row["effect"].family == "draw"
                    and row["effect"].clean
                    and row["effect"].amount == 1
                ):
                    prices = np.stack(
                        [base[-1], shift_draw(base[1], steps, row["pips"])]
                    )
                    draw_rows.append(row)
                    draw_scores.append(
                        metrics(row, prices[:, 0], prior, prices[:, 1:, row["mv"] - 1])
                    )
                if (
                    row["mv"] in (5, 6)
                    and set(row["pips"]) == {"B"}
                    and row["effect"].family == "shrink"
                ):
                    probes.append(trace(row, train, prior, base, recognized))
        else:
            values = [evaluate(row, fits) for row in rows]
        out[host] = results(rows, values, METHODS if host == "Creature" else FITS)
    if draw_rows:
        out["draw_from_spells"] = results(
            draw_rows, draw_scores, ("current", "spell_pairs")
        )["all"]
    return out, probes, priced, fits


def summarize_prices(rows):
    """Observed total costs or creature residuals, with an explicit isolation flag."""
    groups = defaultdict(list)
    for r in rows:
        e = r["effect"]
        label = e.family
        if e.family == "shrink":
            label += " aura" if e.aura else " temporary"
        if e.family in ("damage", "shrink", "draw"):
            label += " variable" if e.variable else f" {e.amount}"
            if e.family == "shrink" and not e.variable:
                label += f" (power {e.power:+d})"
        for scope in ("all", "clean") if e.clean else ("all",):
            groups[label, r["host"], scope].append(r["price"])
    out = {}
    for (label, host, scope), values in sorted(groups.items()):
        out.setdefault(label, {}).setdefault(host, {})[scope] = {
            "n": len(values),
            "mean": float(np.mean(values)),
            "quantiles": np.quantile(values, [0.1, 0.5, 0.9]).tolist(),
            "histogram": dict(
                sorted(Counter(str(round(v * 2) / 2) for v in values).items())
            ),
        }
    return out


def marginal_prices(priced, fit):
    """Changes holding context fixed. Bootstrap whole sets, refitting host means."""
    x = fit.vec.transform(design(r, fit.mode) for r in priced)
    y = np.array([r["price"] for r in priced])
    _, ids = np.unique([r["set"] for r in priced], return_inverse=True)
    host = np.array([[r["host"] == h for h in HOSTS] for r in priced], float)
    rng = np.random.default_rng(21)
    n = ids.max() + 1
    coefs = []
    for _ in range(500):
        weights = np.bincount(rng.integers(n, size=n), minlength=n)[ids]
        sums = weights @ host
        if not sums.all():
            continue
        group = host.T * weights / sums[:, None]
        model = Ridge(alpha=4, fit_intercept=False)
        model.fit(x - host @ (group @ x), y - host @ (group @ y), sample_weight=weights)
        coefs.append(model.coef_)
    vec = np.vstack([fit.fit.coef_, *coefs])

    def coef(term, h):
        values = vec[:, fit.vec.vocabulary_[term]].copy()
        idx = fit.vec.vocabulary_.get(h + " " + term)
        if idx is not None:
            values += 0.5 * vec[:, idx]
        return values

    out = {}
    for term in (
        "draw amount",
        "damage amount",
        "shrink amount",
        "toughness only",
        "destroy",
        "exile",
    ):
        rec = {}
        for h in ("shared", *HOSTS):
            if term == "toughness only":
                values = coef("shrink amount", h) - coef("power difference", h)
                if h != "shared" and not any(
                    r["host"] == h and design(r, fit.mode).get("power difference")
                    for r in priced
                ):
                    continue
            else:
                values = coef(term, h)
            rec[h] = {
                "mana": float(values[0]),
                "range_90": np.quantile(values[1:], [0.05, 0.95]).tolist(),
            }
        out[term] = rec
    return out


def generated(drafts, fits, steps):
    from generation.color_budget import ColorBudget
    from scripts import audit_color_generation as audit
    from scripts.audit_activation_sets import replay

    builder = ColorBudget(audit.YEAR)
    real = [
        dict(r, color=audit.color(r["pips"]))
        for r in training_rows()
        if r["year"] >= audit.YEAR
    ]
    methods = (
        "baseline",
        "default",
        "separate",
        "shared",
        "partial",
        "blend",
        "draw_blend",
        "draw_local_blend",
        "spell_pairs",
    )
    samples = []
    for draft in drafts:
        _seed, frame, _, priced = draft
        requests = []
        active = {}
        for idx, _, prior, _, _ in priced:
            card = frame.loc[idx]
            effect = read_effect(card["oracle_text"], "Creature")
            if not prior or not effect:
                continue
            row, legal, _ = builder._prepare(card)
            if list(legal) != list(prior):
                raise ValueError("Candidate order changed")
            active[idx] = (
                dict(row, effect=effect, host="Creature"),
                len(requests),
                len(prior),
            )
            requests.extend(dict(row, pt=pt) for pt in prior)
        keywords = frozen_prices(builder.train, requests)[1] if active else None

        def likelihoods(idx, text, sample, weights, active=active, keywords=keywords):
            original = weights[-1]
            out = {k: original for k in methods if k != "default"}
            if idx not in active:
                return out
            row, start, n = active[idx]
            effect = row["effect"]
            sample["family"] = effect.family
            forecast = keywords[start : start + n]
            cost = sample["mv"] - 1
            np.testing.assert_allclose(forecast[:, cost], weights[0], atol=1e-8)
            for fit in fits:
                out[fit.mode] = distribution(
                    forecast @ SUPPORT + fit.predict(row),
                    fit.width["Creature"],
                    row["pips"],
                )[:, cost]
            out["blend"] = (original + out["partial"]) / 2
            if effect.family == "draw":
                out["draw_blend"] = out["blend"]
                out["draw_local_blend"] = (original + out["separate"]) / 2
            if effect.clean and effect.family == "draw" and effect.amount == 1:
                out["spell_pairs"] = shift_draw(forecast, steps, row["pips"])[:, cost]
                sample["cantrip"] = True
            return out

        paired = replay(draft, likelihoods)
        if not samples:
            actual = builder.apply(frame, draft[2])
            if [audit.starting(actual.loc[idx]) for idx, *_ in priced] != [
                r["baseline"] for r in paired
            ]:
                raise ValueError("Baseline differs from production")
        samples.extend(paired)
    return {
        "seeds": [d[0] for d in drafts],
        "coverage": dict(Counter(r["family"] for r in samples if "family" in r)),
        "fallback": sum(bool(r.get("fallback")) for r in samples),
        "clean_draw": sum(bool(r.get("cantrip")) for r in samples),
        "changed": {
            k: sum(r[k] != r["baseline"] for r in samples) for k in methods[1:]
        },
        "scores": audit.compare(real, samples, methods=methods),
        "draw_change_90": audit.uncertainty(
            real, samples, methods=("draw_local_blend", "draw_blend")
        ),
        "tv_change_90": audit.uncertainty(real, samples, methods=methods),
    }


def study(path, workers):
    from scripts.audit_activation_sets import drafts

    creatures, effects, eligible = catalogue(path)
    report = {
        "cards": dict(Counter(r["host"] for r in eligible)),
        "recognized": dict(Counter(r["host"] for r in effects)),
    }
    for year, end in FOLDS[1:]:
        matches = contrasts([r for r in eligible if r["year"] < year])
        steps = spell_draw(matches)
        out, traces, priced, fits = fold(creatures, effects, year, end, steps)
        report[str(year)] = {
            "matches": matches,
            "sensitivity": sensitivity(
                matches, [r for r in eligible if r["year"] < year]
            ),
            "prices": summarize_prices(priced),
            "marginal": marginal_prices(priced, fits[-1]),
            "validation": out,
            "trace": traces,
        }
    report["generation"] = generated(
        drafts(workers, seeds=range(321, 361)), fits, steps
    )
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.write_text(
        json.dumps(
            study(args.catalog, args.workers), indent=2, sort_keys=True, allow_nan=False
        )
        + "\n"
    )
