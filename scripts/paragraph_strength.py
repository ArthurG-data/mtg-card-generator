"""Strength bounds for listed-effect paragraphs drawn from earlier print."""

from collections import defaultdict
from random import Random

import numpy as np
from scipy.special import ndtr, stdtr
from sklearn.feature_extraction import DictVectorizer

from models.color_bodies import training_rows
from models.keywords_model import extract_creature_ability_flags
from models.mana_layers import (
    CUTS,
    SUPPORT,
    VANILLA_KEYWORD_LAYERS,
    _location,
    example,
    features,
    power_query,
)
from models.starting_size import counters
from models.vanilla_budget import mana
from scripts import audit_color_generation as audit
from scripts.creature_ability_counts import describe
from scripts.listed_effects import Listed, families, label
from scripts.own_triggers import NEAR, scale
from scripts.paragraph_bank import BACKOFF

# 99th percentile (+0.79) of E[mv | 1/1] - mv on 2016-2023 printed creatures.
PRICE_ALLOWANCE = 0.75
NEUTRAL_BODY = (1, 1)
MV_MODES = (None, "near", "ceil1")


class PriceModel:
    """Exact pre-fitted color_power_v2 distribution and expected-mana-value scorer."""

    def __init__(self, year=audit.YEAR):
        self.year = year
        self.train = [r for r in training_rows() if r["year"] < year]
        n = len(self.train)
        y = np.array([r["mv"] for r in self.train])
        low = np.array([max(1, len(r["pips"])) for r in self.train])
        stages = np.array([r["stage"] for r in self.train])
        loc = np.zeros(n)
        thresholds = CUTS + 0.5
        probs = np.zeros((n, len(SUPPORT)))
        for stage, layer in enumerate((*VANILLA_KEYWORD_LAYERS, "neighbors")):
            if stage == 2:
                loc = probs @ SUPPORT
            fit = np.flatnonzero(stages == stage)
            vec = DictVectorizer(sparse=(stage == 2))
            x = vec.fit_transform(
                features(self.train[i], stage, layer, body="green_power", era=True)
                for i in fit
            )
            if stage < 2:
                use = np.array([stage == 0 or bool(r["keys"]) for r in self.train])
                query = vec.transform(
                    features(self.train[i], stage, layer, body="green_power", era=True)
                    for i in np.flatnonzero(use)
                )
                penalty = np.full(x.shape[1], (2.0, 5.0)[stage])
                if stage == 0:
                    penalty[vec.vocabulary_["base"]] = 0.01
                beta, thresholds, spread = _location(
                    layer, x, y[fit], low[fit], loc[fit], penalty, thresholds, stage
                )
                loc[use] += query @ beta
                z = thresholds - loc[use, None]
                cdf = stdtr(4, z / spread) if layer == "student" else ndtr(z / spread)
                cdf[CUTS < low[use, None]] = 0
                probs[use] = np.diff(cdf, axis=1, prepend=0.0, append=1.0)
                if stage == 0:
                    self.s0 = (vec, beta, spread, thresholds.copy())
                else:
                    self.s1 = (vec, beta, spread, thresholds.copy())
            else:
                x_t = x.T.tocsc()
                x_n2 = np.asarray(x.multiply(x).sum(axis=1)).ravel()
                self.s2 = (vec, x_t, x_n2, y[fit] - loc[fit])
        self._cache = {}

    def probabilities(self, rows):
        """Exact color_power_v2 mana-value distribution for each query row."""
        if not rows:
            return np.zeros((0, len(SUPPORT)), dtype=float)
        low = np.array([max(1, len(r["pips"])) for r in rows])
        loc = np.zeros(len(rows))
        vec0, beta0, spread0, thr0 = self.s0
        q0 = vec0.transform(
            features(power_query(r), 0, "student", body="green_power", era=True)
            for r in rows
        )
        loc += q0 @ beta0
        cdf0 = stdtr(4, (thr0 - loc[:, None]) / spread0)
        cdf0[CUTS < low[:, None]] = 0
        probs = np.diff(cdf0, axis=1, prepend=0.0, append=1.0)
        use1 = np.array([bool(r["keys"]) for r in rows])
        if use1.any():
            vec1, beta1, spread1, thr1 = self.s1
            q1 = vec1.transform(
                features(rows[i], 1, "gaussian", body="green_power", era=True)
                for i in np.flatnonzero(use1)
            )
            loc[use1] += q1 @ beta1
            cdf1 = ndtr((thr1 - loc[use1, None]) / spread1)
            cdf1[CUTS < low[use1, None]] = 0
            probs[use1] = np.diff(cdf1, axis=1, prepend=0.0, append=1.0)
        use2 = np.array([r["stage"] == 2 for r in rows])
        if use2.any():
            prior_ev = probs @ SUPPORT
            vec2, x2_t, x2_n2, res2 = self.s2
            idx2 = np.flatnonzero(use2)
            q2 = vec2.transform(
                features(rows[i], 2, "neighbors", body="green_power", era=True)
                for i in idx2
            )
            q2_n2 = np.asarray(q2.multiply(q2).sum(axis=1)).ravel()
            result = np.zeros((len(idx2), len(SUPPORT)))
            k = min(15, len(res2))
            prior2 = prior_ev[idx2]
            low2 = low[idx2]
            for start in range(0, len(idx2), 256):
                sl = slice(start, start + 256)
                d = np.maximum(
                    0.0,
                    q2_n2[sl, None] + x2_n2[None, :] - 2.0 * (q2[sl] @ x2_t).toarray(),
                )
                max_d = np.partition(d, k - 1, axis=1)[:, k - 1]
                ii, jj = np.nonzero(d <= max_d[:, None] + 1e-10)
                w = 1.0 / (0.25 + d[ii, jj])
                v = np.clip(prior2[sl][ii] + res2[jj], low2[sl][ii], SUPPORT[-1])
                integer = v.astype(int)
                part = v - integer
                np.add.at(result[sl], (ii, integer - 1), w * (1 - part))
                np.add.at(
                    result[sl], (ii, np.minimum(integer, len(SUPPORT) - 1)), w * part
                )
            probs[idx2] = result / result.sum(axis=1, keepdims=True)
        return probs

    def expected_mvs(self, rows):
        """Exact color_power_v2 expected mana value for each query row."""
        if not rows:
            return np.array([], dtype=float)
        return self.probabilities(rows) @ SUPPORT

    def row(self, cost, mv, rarity, keywords, front, text, pt=NEUTRAL_BODY):
        """A color_power_v2 query row for one creature at starting body `pt`."""
        delta = counters(text).at_entry
        placeholder = 1 + max(0, -delta)
        built = example(
            {"release": str(self.year), "family": "expansion"},
            {
                "code": "generated",
                "name": "card",
                "cost": cost,
                "mv": mv,
                "rarity": rarity,
                "power": placeholder,
                "toughness": placeholder,
                "kw": list(keywords),
                "text": text,
                "front": list(front),
                "layout": "normal",
                "supers": [],
                "reprint": False,
            },
        )
        return None if built is None else dict(built, pt=tuple(pt))

    def score_many(self, card, texts, pt=NEUTRAL_BODY):
        """Batch expected mana values of `card` across candidate `texts` at `pt`."""
        if not texts:
            return []
        front = tuple(
            t
            for t in card["type_line"].split(" — ")[0].split()
            if t in {"Creature", "Artifact", "Enchantment"}
        )
        keywords = tuple(sorted(card["keywords"]))
        body = tuple(pt)
        keys = [
            (card["mana_cost"], card["rarity_name"], keywords, front, text, body)
            for text in texts
        ]
        missing = {}
        mv = None
        for key, text in zip(keys, texts, strict=True):
            if key not in self._cache and key not in missing:
                if mv is None:
                    mv, _ = mana(card["mana_cost"])
                built = self.row(
                    card["mana_cost"], mv, card["rarity_name"], keywords, front, text, body
                )
                if built is None:
                    self._cache[key] = float("inf")
                else:
                    missing[key] = built
        if missing:
            vals = self.expected_mvs(list(missing.values()))
            for key, val in zip(missing, vals, strict=True):
                self._cache[key] = float(val)
        return [self._cache[key] for key in keys]

    def score(self, card, text, pt=NEUTRAL_BODY):
        """Expected mana value of `card` with `text` at starting body `pt`."""
        return self.score_many(card, [text], pt)[0]

    def warm_samples(self, samples, methods, bodies=(NEUTRAL_BODY, None)):
        """Batch-populate cache for all `(sample, method, body)` queries."""
        missing = {}
        for sample in samples:
            front = tuple(sample["front"])
            keywords = tuple(sorted(sample["keywords"]))
            for method in methods:
                text = sample["text"][method]
                for pt in bodies:
                    body = tuple(sample["body"][method] if pt is None else pt)
                    key = (sample["cost"], sample["rarity"], keywords, front, text, body)
                    if key not in self._cache and key not in missing:
                        built = self.row(
                            sample["cost"],
                            sample["mv"],
                            sample["rarity"],
                            keywords,
                            front,
                            text,
                            body,
                        )
                        if built is None:
                            self._cache[key] = float("inf")
                        else:
                            missing[key] = built
        if missing:
            vals = self.expected_mvs(list(missing.values()))
            for key, val in zip(missing, vals, strict=True):
                self._cache[key] = float(val)

    def score_sample(self, sample, method, pt=None):
        """Expected mana value of an audit sample under `method` at starting body `pt`."""
        body = tuple(sample["body"][method] if pt is None else pt)
        front = tuple(sample["front"])
        keywords = tuple(sorted(sample["keywords"]))
        text = sample["text"][method]
        key = (sample["cost"], sample["rarity"], keywords, front, text, body)
        if key not in self._cache:
            built = self.row(
                sample["cost"],
                sample["mv"],
                sample["rarity"],
                keywords,
                front,
                text,
                body,
            )
            self._cache[key] = (
                float("inf") if built is None else float(self.expected_mvs([built])[0])
            )
        return self._cache[key]


def mv_bounds(held, made):
    """Lowest and highest printed/composed mana value for each bank wording."""
    seen = defaultdict(set)
    for p in (*held, *made):
        seen[p.text.lower()].add(p.mv)
    return {t: (min(vs), max(vs)) for t, vs in seen.items()}


class BoundedListed(Listed):
    """Listed-effect draw with optional printed-MV and color_power_v2 price bounds."""

    def __init__(
        self,
        found,
        kept,
        more=(),
        *,
        back_off=True,
        mv_mode=None,
        price_tol=None,
        scorer=None,
        rescue_over=None,
    ):
        if mv_mode not in MV_MODES:
            raise ValueError(f"Unknown mv_mode: {mv_mode}")
        if price_tol is not None and scorer is None:
            raise ValueError("price_tol requires a PriceModel scorer")
        if rescue_over is not None and (scorer is None or price_tol is None):
            raise ValueError("rescue_over requires both price_tol and a PriceModel scorer")
        super().__init__(found, kept, more, back_off=back_off)
        self.mv_mode = mv_mode
        self.price_tol = price_tol
        self.scorer = scorer
        self.rescue_over = rescue_over
        self.rewrites = []
        self.rescues = []

    def _within_mv(self, options, mv):
        if self.mv_mode == "near":
            return [p for p in options if abs(p.mv - mv) <= NEAR]
        if self.mv_mode == "ceil1":
            return [p for p in options if p.mv <= mv + NEAR]
        return options

    def _rescue_pool(self, card, rows, index, options, mv, group):
        """Own-color affordable paragraphs in `options` when current text exceeds `rescue_over`."""
        cur_score = self.scorer.score(card, "\n".join(rows))
        if cur_score <= mv + self.rescue_over:
            return []
        own_opts = [
            p for p in options if p.color == group or p.color in card["colors"]
        ]
        if not own_opts:
            return []
        limit = mv + self.price_tol
        cands = sorted({p.text for p in own_opts})
        full_texts = [
            "\n".join([*rows[:index], t, *rows[index + 1 :]]) for t in cands
        ]
        scores = self.scorer.score_many(card, full_texts)
        affordable = {
            t for t, val in zip(cands, scores, strict=True) if val <= limit
        }
        return [p for p in own_opts if p.text in affordable]

    def pick_for_row(self, card, rows, index, at, key, used=()):
        """Draw a paragraph replacing `rows[index]`, respecting strength bounds."""
        mv, pips = mana(card["mana_cost"])
        group = audit.color(pips)
        local, whole = self.mix[at, group], self.whole[at]
        if not whole:
            self.status[f"{at}: not in print"] += 1
            return None
        choices = sorted(whole)
        weights = [
            (local[d] + BACKOFF * whole[d] / whole.total()) * scale(d, self.weights)
            for d in choices
        ]
        found = Random(f"{key}:does").choices(choices, weights=weights)[0]
        mv_options = self._within_mv(
            [p for p in self.options(card, at) if p.text not in used], mv
        )
        if self.price_tol is not None:
            limit = mv + self.price_tol
            wanted = set(found)
            candidates = sorted(
                {
                    p.text
                    for p in mv_options
                    if p.does == found
                    or (self.back_off and p.does and set(p.does) < wanted)
                }
            )
            full_texts = [
                "\n".join([*rows[:index], t, *rows[index + 1 :]]) for t in candidates
            ]
            scores = self.scorer.score_many(card, full_texts)
            affordable = {
                t for t, val in zip(candidates, scores, strict=True) if val <= limit
            }
            options = [p for p in mv_options if p.text in affordable]
        else:
            options = mv_options
        fit = [p for p in options if p.does == found]
        if not fit and self.back_off:
            fit = self.part(options, found, dict(zip(choices, weights)), key)
            if fit:
                self.status[f"{at}: wrote a part of it"] += 1
        rescued = False
        if not fit and self.rescue_over is not None:
            pool = self._rescue_pool(card, rows, index, mv_options, mv, group)
            if pool:
                weight_by_does = dict(zip(choices, weights))
                p_choices = sorted({p.does for p in pool})
                p_weights = [weight_by_does.get(d, 1e-6) for d in p_choices]
                rescued_does = Random(f"{key}:rescue_does").choices(
                    p_choices, weights=p_weights
                )[0]
                fit = [p for p in pool if p.does == rescued_does]
                self.status[f"{at}: rescued"] += 1
                rescued = True
        if not fit:
            self.status[f"{at}: no kept paragraph does it"] += 1
            return None
        self.status[f"{at}: drawn"] += 1
        if near := [p for p in fit if abs(p.mv - mv) <= NEAR]:
            fit = near
        if own := [p for p in fit if p.color == group or p.color in card["colors"]]:
            fit = own
        chosen = self.worded(fit, at, key)
        if rescued:
            self.rescues.append(
                {
                    "seed": int(key.split(":")[0]),
                    "mv": mv,
                    "cost": card["mana_cost"],
                    "family": at,
                    "old": rows[index],
                    "new": chosen,
                }
            )
        return chosen

    def rewrite(self, card, changed, key):
        """The creature with each listed-effect paragraph drawn within bounds."""
        offset = int(bool(card["keywords"]))
        rows = changed["oracle_text"].splitlines()
        before = describe(changed["oracle_text"])
        self.status["creatures"] += 1
        entered = {i for i, row in enumerate(rows) if "entry" in describe(row).kinds}
        used = set(rows)
        seed = int(key.split(":")[0])
        mv, _ = mana(card["mana_cost"])
        for i in range(offset, len(rows)):
            found = families(rows[i])
            if not found or len(describe(rows[i]).kinds) != 1:
                continue
            self.status["paragraphs"] += 1
            barred = self.entry if entered - {i} else set()
            new = self.pick_for_row(
                card, rows, i, label(found), f"{key}:listed:{i}", used | barred
            )
            if new is None:
                continue
            trial = [*rows[:i], new, *rows[i + 1 :]]
            trial_text = "\n".join(trial)
            after = describe(trial_text)
            seen = extract_creature_ability_flags(trial_text)
            if (
                not after.payload
                or after.evergreen != before.evergreen
                or len(after.kinds) != len(before.kinds)
                or any(seen.get(tag) != 1 for tag in found)
            ):
                self.status["kept the generator's paragraph"] += 1
                continue
            rows = trial
            used.add(new)
            if new in self.entry:
                entered.add(i)
            else:
                entered.discard(i)
            self.status["rewritten"] += 1
            overshoot = (
                round(self.scorer.score(card, trial_text) - mv, 4)
                if self.scorer is not None
                else None
            )
            self.rewrites.append(
                {
                    "seed": seed,
                    "mv": mv,
                    "cost": card["mana_cost"],
                    "paragraph": new,
                    "trial_text": trial_text,
                    "overshoot_11": overshoot,
                }
            )
        text = "\n".join(rows)
        seen = extract_creature_ability_flags(text)
        kept = [a for a in changed["abilities"] if seen.get(a) == 1]
        self.status["tags dropped"] += len(changed["abilities"]) - len(kept)
        return dict(changed, oracle_text=text, abilities=kept)
