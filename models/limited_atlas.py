"""Joint, seeded set profiles for the optional historical generator mode."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

SNAPSHOT = Path(__file__).resolve().parents[1] / "data/limited_atlas_v1.jsonl"
FEATURES = (
    "creatures",
    "early_bodies",
    "interaction",
    "fixing",
    "gold",
    "nonland_mv",
    "words",
)
REFERENCE_SHARE = 0.60
CONCENTRATION = 1.5
PARENT_PRODUCTS = 8
PARENT_DESIGNS = 8


def load_atlas(path: Path = SNAPSHOT) -> dict:
    """Read the aggregate snapshot. No production connection or model pickle required."""
    atlas = {}
    for line in path.read_text(encoding="utf8").splitlines():
        row = json.loads(line)
        code = row["code"]
        if code in atlas or set(row["features"]) != set(FEATURES):
            raise ValueError(f"Invalid or duplicate profile for {code}")
        atlas[code] = row
    return atlas


def training_pool(atlas: dict) -> dict:
    return {
        code: r
        for code, r in atlas.items()
        if r["recipe"] in {"draft", "play"}
        and r["family"] in {"expansion", "core", "masters", "draft_innovation"}
        and r["types"]
    }


def peer_weights(pool: dict, family: str, recipe: str) -> np.ndarray:
    """Global → product family → recipe within family, in pool insertion order."""
    weights = np.full(len(pool), 1 / len(pool))
    family_match = np.array([r["family"] == family for r in pool.values()])
    recipe_match = np.array([r["recipe"] == recipe for r in pool.values()])
    for match in (family_match, family_match & recipe_match):
        weights = (match + PARENT_PRODUCTS * weights) / (match.sum() + PARENT_PRODUCTS)
    return weights


def feature_matrix(pool: dict) -> np.ndarray:
    return np.array([[r["features"][name] for name in FEATURES] for r in pool.values()])


def draw_profile(
    atlas: dict,
    references: list[str],
    seed: int,
    reference_share: float = REFERENCE_SHARE,
) -> dict:
    """Use one draw of product weights for all features, rarities and mana curves."""
    if not 0 <= reference_share <= 1:
        raise ValueError("Reference share must be between 0 and 1")
    pool = training_pool(atlas)
    codes = sorted({s.strip().upper() for s in references})
    if not codes or len(codes) != len(references):
        raise ValueError("Specify at least one reference with no duplicate codes")
    missing = set(codes) - pool.keys()
    if missing:
        raise ValueError(
            f"Need a draft/play reference with native designs: {sorted(missing)}"
        )
    peers = np.mean(
        [peer_weights(pool, pool[k]["family"], pool[k]["recipe"]) for k in codes],
        axis=0,
    )
    anchors = np.array([float(k in codes) / len(codes) for k in pool])
    rng = np.random.default_rng(np.random.SeedSequence(seed, spawn_key=(0,)))
    weights = reference_share * anchors + (1 - reference_share) * rng.dirichlet(
        CONCENTRATION * peers
    )
    values = feature_matrix(pool)
    centered = values - peers @ values
    covariance = (centered.T * peers) @ centered
    return {
        "snapshot": SNAPSHOT.name,
        "references": codes,
        "profile_seed": seed,
        "reference_share": reference_share,
        "concentration": CONCENTRATION,
        "product_weights": dict(zip(pool, weights.tolist(), strict=True)),
        "feature_order": list(FEATURES),
        "expected_features": (
            (reference_share * anchors + (1 - reference_share) * peers) @ values
        ).tolist(),
        "sampled_features": (weights @ values).tolist(),
        "peer_covariance": covariance.tolist(),
        "draw_covariance": (
            covariance * (1 - reference_share) ** 2 / (1 + CONCENTRATION)
        ).tolist(),
    }


def condition_models(
    atlas: dict, profile: dict, primary_model: dict, cmc_model: dict
) -> tuple[dict, dict]:
    """Partially pool native count tables against the generator's existing priors."""
    primary = primary_model["posterior_mean"].copy()
    mana = cmc_model["posterior_mean"].copy()
    if list(mana.columns) != ["0", "1", "2", "3", "4", "5", "6+"]:
        raise ValueError(
            "Historical profiles require the standard 0 through 6+ mana bins"
        )
    weighted = [
        (w, atlas[k]["types"]) for k, w in profile["product_weights"].items() if w > 0
    ]
    weights = np.array([w for w, _ in weighted])

    def posterior(hist, base):
        # Keep any forbidden cells from the model's hard mask at zero.
        smoothed = (hist + PARENT_DESIGNS * base) * (base > 0)
        return weights @ (smoothed / smoothed.sum(axis=1, keepdims=True))

    for rarity in primary.index:
        # One product gets one vote regardless of set size. An absent cell falls
        # back to its baseline, including pre-mythic sets and rare type pairs.
        counts = np.array(
            [
                [table.get(rarity, {}).get(t, [0] * 7) for t in primary.columns]
                for _, table in weighted
            ],
            dtype=float,
        )
        primary.loc[rarity] = posterior(
            counts.sum(axis=2), primary.loc[rarity].to_numpy()
        )
        for i, card_type in enumerate(primary.columns):
            key = (rarity, card_type)
            if key in mana.index:
                mana.loc[key] = posterior(counts[:, i], mana.loc[key].to_numpy())
    return {**primary_model, "posterior_mean": primary}, {
        **cmc_model,
        "posterior_mean": mana,
    }


def sample_roles(atlas: dict, analogue: str, rarity_counts: dict, seed: int) -> dict:
    """Predict a joint role budget. These draws do not insert rules text into cards."""
    code, _, link = analogue.partition(":")
    code = code.strip().upper()
    roles = atlas.get(code, {}).get("roles", {}).get(link)
    if not roles:
        raise ValueError(f"Unknown or empty relationship {analogue!r}. Try MKM:Clues")
    overall = np.sum(list(roles.values()), axis=0)
    if not (overall[1] + overall[3] and overall[2] + overall[3]):
        raise ValueError(f"Both roles need native examples for {analogue}")
    prior = PARENT_DESIGNS * overall / overall.sum()
    rng = np.random.default_rng(np.random.SeedSequence(seed, spawn_key=(1,)))
    result = {}
    for rarity, size in sorted(rarity_counts.items()):
        alpha = prior + roles.get(rarity, np.zeros(4))
        probabilities = np.zeros(4)
        probabilities[alpha > 0] = rng.dirichlet(alpha[alpha > 0])
        neither, a, b, both = rng.multinomial(size, probabilities).tolist()
        result[rarity] = {"a_only": a, "b_only": b, "both": both, "neither": neither}
    return {
        "analogue": analogue,
        "signals": atlas[code]["signals"][link],
        "status": "planning_only",
        "totals": {
            key: sum(r[key] for r in result.values())
            for key in ("a_only", "b_only", "both", "neither")
        },
        "by_rarity": result,
    }
