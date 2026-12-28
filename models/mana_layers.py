"""Bottom-up distributions for mana value, conditional on the colored symbols."""

from collections import defaultdict
from statistics import mean

import numpy as np
from scipy.optimize import minimize
from scipy.spatial.distance import cdist
from scipy.special import expit, ndtr, pdtr, stdtr
from sklearn.feature_extraction import DictVectorizer

from models.creature_size import describe
from models.rules_core import describe_rules
from models.starting_size import counters
from models.vanilla_budget import PACKAGE_KEYWORDS, classify

METHODS = ("neighbors", "gaussian", "student", "poisson", "ordinal")
MANA_BASELINE = "green_power_v1"
COLOR_POWER = "color_power_v2"
POWER_CUTOFF = 4
VANILLA_KEYWORD_LAYERS = ("student", "gaussian")
STAGES = ("vanilla", "keyword", "other")
SUPPORT = np.arange(1, 21)
CUTS = SUPPORT[:-1]


def ability_text(text):
    # Keep any actions that occur after entry, including triggered counters.
    retained = []
    for line in text.splitlines():
        fixed = counters(line)
        if not fixed.at_entry or fixed.remaining:
            retained.append(line)
    return "\n".join(retained)


def example(product, card):
    r = describe(product, card, include_zero=True)
    if not r:
        return None
    state = counters(card["text"])
    pt = state.on_entry(r["power"], r["pt"] - r["power"])
    if pt is None:
        return None
    simple = classify(product, card, packages=True)
    kind = simple.kind if simple else None
    stage = 0 if kind == "vanilla" else 1 if kind in PACKAGE_KEYWORDS else 2
    keys, words, facts, _ = describe_rules(ability_text(card["text"]))
    if stage == 1:
        keys = [kind]
    return {
        "set": r["set"],
        "name": r["name"],
        "year": r["year"],
        "mv": r["mv"],
        "pips": r["pips"],
        "rarity": card["rarity"],
        "frame": " ".join(sorted(card["front"])),
        "family": product["family"],
        "pt": pt,
        "stage": stage,
        "package": kind,
        "keys": keys,
        "words": words,
        "facts": facts,
    }


def matched(rows, *, add_draw=False):
    """Give each matched body and cost context one vote, including ties."""
    controls = defaultdict(list)
    variants = defaultdict(lambda: defaultdict(list))
    for r in rows:
        key = tuple(r[k] for k in ("pt", "pips", "rarity", "frame", "family"))
        if add_draw:
            # Hold a single existing keyword (or none) fixed when adding draw.
            if r["stage"] < 2:
                controls[key, r["package"]].append(r)
            elif r["package"]:
                parts = r["package"].split("+")
                if "draw" in parts and len(parts) <= 2:
                    parts.remove("draw")
                    base = parts[0] if parts else "vanilla"
                    variants[base][key, base].append(r)
        elif r["stage"] == 0:
            controls[key].append(r)
        elif r["stage"] == 1:
            variants[r["keys"][0]][key].append(r)
    out = {}
    for name, groups in sorted(variants.items()):
        gaps = []
        recent = []
        count = 0
        for key, treated in groups.items():
            if not (plain := controls.get(key)):
                continue
            count += len(treated)
            gaps.append(mean(x["mv"] for x in treated) - mean(x["mv"] for x in plain))
            close = [
                x["mv"] - y["mv"]
                for x in treated
                for y in plain
                if abs(x["year"] - y["year"]) <= 5
            ]
            if close:
                recent.append(mean(close))
        out[name] = {
            "cards": sum(map(len, groups.values())),
            "groups": len(gaps),
            "matched": count,
            "difference": mean(gaps) if gaps else None,
            "near_groups": len(recent),
            "near_difference": mean(recent) if recent else None,
        }
    return out


BODY_CURVES = ("bend_power", "bend_toughness", "bend_both", "bend_color", "log_tail")


def _curve_stats(body, p, t, colors):
    """Experimental vanilla features with a shared threshold at three."""
    if body == "log_tail":
        p, t = (x if x <= 3 else 3 + np.log1p(x - 3) for x in (p, t))
    stats = {
        "power": p,
        "toughness": t,
        "power G": (p - 2) * ("G" in colors) / len(colors),
    }
    for name, value in (("power", p), ("toughness", t)):
        if body in ("bend_" + name, "bend_both", "bend_color"):
            extra = max(0, value - 3)
            stats["extra " + name] = extra
            if body == "bend_color":
                for c in sorted(colors):
                    stats[f"extra {name} {c}"] = extra / len(colors)
    return stats


def features(r, stage, method, *, body="split", era=True):
    p, t = r["pt"]
    size = (p + t - 5) / 5
    colors = set(r["pips"]) or {"C"}
    time = {"era": (r["year"] - 2010) / 10} if era else {}
    if stage == 0:
        # Log-link counts use a log size covariate to avoid exponential growth.
        stats = (
            {"power": p, "toughness": t}
            if method != "poisson"
            else {"size": np.log1p(p + t), "shape": (p - t) / (1 + p + t)}
        )
        if body == "equal":
            # Preserve the scale of the common direction under ridge shrinkage.
            stats = {"total": (p + t) / np.sqrt(2)}
        elif body == "color":
            for c in sorted(colors):
                stats["power " + c] = (p - 2) / len(colors)
                stats["toughness " + c] = (t - 2) / len(colors)
        elif body == "green_power":
            stats["power G"] = (p - 2) * ("G" in colors) / len(colors)
        elif body in BODY_CURVES:
            if method != "student":
                raise ValueError("Body curves require the Student vanilla estimator")
            stats = _curve_stats(body, p, t, colors)
        elif body == "no_color":
            colors = set()
        elif body != "split":
            raise ValueError(body)
        return {
            **stats,
            "base": 1,
            **time,
            "pips": len(r["pips"]),
            "uncommon": float(r["rarity"] == "uncommon"),
            "frame": r["frame"],
            "family": r["family"],
            **{f"color {c}": 1 / len(colors) for c in sorted(colors)},
        }
    if stage == 1:
        out = {"keywords": len(r["keys"]) * 0.5}
        for k in r["keys"]:
            out[k] = 1
            out[k + " size"] = size
            for c in sorted(colors):
                out[k + " " + c] = 0.5 / len(colors)
        return out
    out = {
        "other": 1,
        "combination": max(0, len(r["keys"]) - 1),
        "other size": size,
        **time,
        "unread length": np.log1p(r["words"]) if "unread" in r["facts"] else 0,
    }
    for k, v in r["facts"].items():
        out["rule " + k] = np.sqrt(v)
    return out


def _optimize(fn, init):
    res = minimize(fn, init, method="L-BFGS-B", jac=True, options={"maxiter": 500})
    if not res.success:
        raise ValueError(res.message)
    return res.x


def _ordinal(x, y, low, offset, penalty, thresholds, first):
    """Fit cumulative logits at legal thresholds with ordered cut points."""
    active = CUTS >= low[:, None]
    targets = y[:, None] <= CUTS
    n = x.shape[1]

    def cuts(params):
        if not first:
            return thresholds
        return thresholds[0] + np.r_[0, np.cumsum(np.exp(params[n:]))]

    def objective(params):
        beta = params[:n]
        z = 2 * (cuts(params) - (offset + x @ beta)[:, None])
        loss = np.sum(active * (np.logaddexp(0, z) - targets * z))
        residual = 2 * active * (expit(z) - targets)
        grad = -(x.T @ residual.sum(axis=1))
        if first:
            tail = residual.sum(axis=0)[::-1].cumsum()[::-1][1:]
            grad = np.r_[grad, tail * np.exp(params[n:])]
        return loss + 0.5 * penalty @ np.square(params), grad + penalty * params

    if first:
        penalty = np.r_[penalty, np.full(len(CUTS) - 1, 10.0)]
    params = _optimize(objective, np.zeros(len(penalty)))
    return params[:n], cuts(params)


def _neighbors(x, y, offset, query, prior, lower):
    """Shift the earlier forecast by a local distribution of observed residuals."""
    result = np.zeros((len(query), len(SUPPORT)))
    k = min(15, len(x))
    for start in range(0, len(query), 256):
        sl = slice(start, start + 256)
        d = cdist(query[sl], x, "sqeuclidean")
        # Include all equal-distance ties at the boundary.
        max_d = np.partition(d, k - 1, axis=1)[:, k - 1]
        i, j = np.nonzero(d <= max_d[:, None] + 1e-10)
        w = 1 / (0.25 + d[i, j])
        v = np.clip(prior[sl][i] + y[j] - offset[j], lower[sl][i], SUPPORT[-1])
        integer = v.astype(int)
        part = v - integer
        np.add.at(result[sl], (i, integer - 1), w * (1 - part))
        np.add.at(result[sl], (i, np.minimum(integer, len(SUPPORT) - 1)), w * part)
    return result / result.sum(axis=1, keepdims=True)


def _location(method, x, y, low, offset, penalty, thresholds, stage):
    if method == "ordinal":
        beta, thresholds = _ordinal(x, y, low, offset, penalty, thresholds, stage == 0)
        return beta, thresholds, None
    if method == "poisson":

        def objective(beta):
            z = offset + x @ beta
            rate = np.exp(z)
            loss = np.sum(rate - (y - low) * z)
            return loss + 0.5 * penalty @ np.square(beta), x.T @ (
                rate - (y - low)
            ) + penalty * beta

        return _optimize(objective, np.zeros(x.shape[1])), thresholds, None
    target = y - offset
    weights = np.ones(len(y))
    for _ in range(15 if method == "student" else 1):
        gram = (x.T * weights) @ x + np.diag(penalty)
        beta = np.linalg.solve(gram, x.T @ (weights * target))
        e = target - x @ beta
        scale = max(0.35, np.sqrt(np.mean(weights * e**2)))
        weights = 5 / (4 + (e / scale) ** 2)
    return beta, thresholds, scale


def power_query(row):
    """Keep the first four points, then discount each successive power increment."""
    power, toughness = row["pt"]
    if power <= POWER_CUTOFF:
        return row
    adjusted = POWER_CUTOFF + np.log1p(power - POWER_CUTOFF)
    return dict(row, pt=(adjusted, toughness))


def frozen_prices(train, test):
    """Return the two color_power_v2 distributions before any ability adjustment."""
    return forecast_layers(VANILLA_KEYWORD_LAYERS, train, test, body=COLOR_POWER)


def forecast(method, train, test, *, body=None, era=None):
    """Freeze each stage before learning the next. Test labels are never read."""
    if method in (MANA_BASELINE, COLOR_POWER):
        if body is not None or era is not None:
            raise ValueError(
                "The baseline has fixed settings. Use hybrid for variants."
            )
        body = "green_power" if method == MANA_BASELINE else COLOR_POWER
        method, era = "hybrid", True
    body = "split" if body is None else body
    era = True if era is None else era
    if method not in (*METHODS, "hybrid"):
        raise ValueError(method)
    layers = (
        (*VANILLA_KEYWORD_LAYERS, "neighbors") if method == "hybrid" else (method,) * 3
    )
    return forecast_layers(layers, train, test, body=body, era=era)


def forecast_layers(layers, train, test, *, body, era=True):
    """Run a staged forecast with fixed choices of estimators."""
    rows = train + test
    vanilla_rows = rows
    if body == COLOR_POWER:
        # Preserve the fitted coefficients and all downstream training residuals.
        # Only the vanilla price of a new design sees discounted power.
        body = "green_power"
        vanilla_rows = train + [power_query(r) for r in test]
    y = np.array([r["mv"] for r in train])
    low = np.array([max(1, len(r["pips"])) for r in rows])
    stages = np.array([r["stage"] for r in rows])
    location = np.zeros(len(rows))
    thresholds = CUTS + 0.5
    probs = np.zeros((len(rows), len(SUPPORT)))
    forecasts = []
    for stage, layer in enumerate(layers):
        if stage and layer == "neighbors" and layers[stage - 1] != "neighbors":
            # Use the legal expected mana value for empirical residuals.
            # The first two layers share a continuous location in mana units.
            location = probs @ SUPPORT
        fit = np.flatnonzero(stages[: len(train)] == stage)
        if not len(fit):
            raise ValueError("Missing training tier")
        use = np.array(
            [
                stage == 0 or (bool(r["keys"]) if stage == 1 else r["stage"] == 2)
                for r in rows
            ]
        )
        # After the final fit only forecasts for later cards are needed.
        if stage == 2:
            use[: len(train)] = False
        vec = DictVectorizer(sparse=False)
        x = vec.fit_transform(
            features(rows[i], stage, layer, body=body, era=era) for i in fit
        )
        inputs = vanilla_rows if stage == 0 else rows
        query = (
            vec.transform(
                features(inputs[i], stage, layer, body=body, era=era)
                for i in np.flatnonzero(use)
            )
            if use.any()
            else None
        )
        if query is None:
            forecasts.append(probs[len(train) :].copy())
            continue
        if layer == "neighbors":
            mass = _neighbors(x, y[fit], location[fit], query, location[use], low[use])
            location[use] = mass @ SUPPORT
        else:
            penalty = np.full(x.shape[1], (2.0, 5.0, 12.0)[stage])
            if stage == 0:
                penalty[vec.vocabulary_["base"]] = 0.01
            beta, thresholds, scale = _location(
                layer, x, y[fit], low[fit], location[fit], penalty, thresholds, stage
            )
            location[use] += query @ beta
            z = thresholds - location[use, None]
            if layer == "ordinal":
                cdf = expit(2 * z)
            elif layer == "poisson":
                cdf = pdtr(
                    np.maximum(0, CUTS - low[use, None]), np.exp(location[use, None])
                )
            elif layer == "student":
                cdf = stdtr(4, z / scale)
            else:
                cdf = ndtr(z / scale)
            cdf[CUTS < low[use, None]] = 0
            mass = np.diff(cdf, axis=1, prepend=0.0, append=1.0)
        probs[use] = mass
        forecasts.append(probs[len(train) :].copy())
    return np.array(forecasts)


def score(probs, actual):
    cdf = probs.cumsum(axis=1)[:, :-1]
    rps = np.sum((cdf - (actual[:, None] <= CUTS)) ** 2, axis=1)
    median = 1 + np.sum(cdf < 0.5, axis=1)
    return np.column_stack((rps, np.abs(median - actual), probs @ SUPPORT - actual))
