"""Independent body frequencies and mana likelihoods for cost-first generation."""

import gzip
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from models.mana_layers import COLOR_POWER, forecast

DATA = Path(__file__).resolve().parents[1] / "data"
HALF_LIFE = 7
PRIOR_CARDS = 20
MIN_DESIGNS = 3


def training_rows():
    """Load the development features without requiring the source catalogue."""
    data = json.loads(gzip.decompress((DATA / "color_bodies_v1.json.gz").read_bytes()))
    if (
        data["source"]
        != json.loads((DATA / "mana_baseline_v1.json").read_bytes())["source"]
    ):
        raise ValueError("Body features and mana baseline use different catalogues")
    rows = []
    for values in data["rows"]:
        r = dict(zip(data["fields"], values, strict=True))
        r["pt"] = tuple(r["pt"])
        rows.append(r)
    return rows


class BodyAvailability:
    """P(starting power, toughness | color combination, rarity), independent of cost."""

    def __init__(self, rows, year):
        self.pooled = defaultdict(Counter)
        self.by_color = defaultdict(Counter)
        # Prevent one-off extremes from dominating when conditioning on rare costs.
        earlier = [r for r in rows if r["year"] < year]
        supported = Counter(r["pt"] for r in earlier)
        for r in earlier:
            if supported[r["pt"]] < MIN_DESIGNS:
                continue
            weight = 2 ** ((r["year"] - year) / HALF_LIFE)
            rarity = r["rarity"]
            body = r["pt"]
            self.pooled[rarity][body] += weight
            self.by_color[rarity, frozenset(r["pips"])][body] += weight

    def probabilities(self, pips, rarity):
        """Shrink sparse color combinations toward all designs at this rarity."""
        pool = self.pooled[rarity]
        if not pool:
            return {}
        local = self.by_color[rarity, frozenset(pips)]
        total = sum(local.values()) + PRIOR_CARDS
        scale = PRIOR_CARDS / sum(pool.values())
        return {pt: (local[pt] + count * scale) / total for pt, count in pool.items()}


def body_weights(train, requests):
    """Score all legal bodies in one model fit. Each request is (card, prior).

    The printed mana value indexes the forecast after prediction. Neither the
    training frequencies nor the model's query features use it as a predictor.
    """
    requests = list(requests)
    queries = []
    for row, prior in requests:
        queries.extend(dict(row, pt=body) for body in prior)
    if not queries:
        return [{} for _ in requests]
    probabilities = forecast(COLOR_POWER, train, queries)[-1]
    offset = 0
    results = []
    for row, prior in requests:
        end = offset + len(prior)
        likelihood = probabilities[offset:end, row["mv"] - 1]
        weights = np.array(list(prior.values())) * likelihood
        total = float(weights.sum())
        if total <= 0:
            results.append({})
            offset = end
            continue
        results.append(
            {
                body: {
                    "availability": prior[body],
                    "mana_probability": float(likelihood[i]),
                    "normalizer": total,
                    "probability": float(weights[i] / total),
                }
                for i, body in enumerate(prior)
                if weights[i] > 0
            }
        )
        offset = end
    return results
