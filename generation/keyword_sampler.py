"""
Phase 2 Creature Keyword/Ability Sampling and Stat-Budget Application.
"""

from __future__ import annotations

import numpy as np

from utils.constants import INCOMPATIBLE_KEYWORD_PAIRS


def _is_compatible(candidate: str, chosen: list[str]) -> bool:
    for existing in chosen:
        if frozenset({candidate, existing}) in INCOMPATIBLE_KEYWORD_PAIRS:
            return False
    return True


def sample_creature_keywords(
    keyword_model: dict,
    color: str,
    rarity: str,
    rng: np.random.Generator | None = None,
) -> list[str]:
    """
    Sample 0..2 distinct, color-pie-legal, mutually compatible evergreen keywords.
    """
    rng = rng if rng is not None else np.random.default_rng()
    rarity_l = str(rarity).lower()
    count_df = keyword_model["kw_count_post"]
    if rarity_l not in count_df.index:
        rarity_l = count_df.index[0]

    count_vals = list(count_df.columns)
    count_probs = count_df.loc[rarity_l].values.astype(float)
    count_probs = count_probs / count_probs.sum()
    n_kw = int(rng.choice(count_vals, p=count_probs))
    if n_kw == 0:
        return []

    color_key = color if color in keyword_model["kw_post"] else "C"
    kw_df = keyword_model["kw_post"][color_key]
    kw_row = kw_df.loc[rarity_l] if rarity_l in kw_df.index else kw_df.iloc[0]

    candidates = list(kw_row.index)
    probs = kw_row.values.astype(float).copy()

    chosen: list[str] = []
    for _ in range(n_kw):
        # Zero out already chosen or incompatible candidates
        masked = np.array(
            [
                p if (kw not in chosen and _is_compatible(kw, chosen)) else 0.0
                for kw, p in zip(candidates, probs)
            ],
            dtype=float,
        )
        total = masked.sum()
        if total <= 0:
            break
        masked /= total
        pick = str(rng.choice(candidates, p=masked))
        chosen.append(pick)

    return chosen


def sample_creature_abilities(
    keyword_model: dict,
    color: str,
    rarity: str,
    rng: np.random.Generator | None = None,
) -> list[str]:
    """
    Sample 0..2 distinct, color-pie-legal creature ability tags.
    """
    rng = rng if rng is not None else np.random.default_rng()
    rarity_l = str(rarity).lower()
    count_df = keyword_model["ab_count_post"]
    if rarity_l not in count_df.index:
        rarity_l = count_df.index[0]

    count_vals = list(count_df.columns)
    count_probs = count_df.loc[rarity_l].values.astype(float)
    count_probs = count_probs / count_probs.sum()
    n_ab = int(rng.choice(count_vals, p=count_probs))
    if n_ab == 0:
        return []

    color_key = color if color in keyword_model["ab_post"] else "C"
    ab_df = keyword_model["ab_post"][color_key]
    ab_row = ab_df.loc[rarity_l] if rarity_l in ab_df.index else ab_df.iloc[0]

    candidates = list(ab_row.index)
    probs = ab_row.values.astype(float).copy()

    chosen: list[str] = []
    for _ in range(n_ab):
        masked = np.array(
            [p if ab not in chosen else 0.0 for ab, p in zip(candidates, probs)],
            dtype=float,
        )
        total = masked.sum()
        if total <= 0:
            break
        masked /= total
        pick = str(rng.choice(candidates, p=masked))
        chosen.append(pick)

    return chosen


def compute_kit_stat_cost(
    keywords: list[str],
    abilities: list[str],
    cost_model: dict,
) -> float:
    """Total estimated stat cost of a creature's keywords and abilities (positive = costs stats)."""
    kw_lookup = cost_model.get("keyword_cost_lookup", {})
    ab_lookup = cost_model.get("ability_cost_lookup", {})
    kw_cost = sum(float(kw_lookup.get(kw, 0.0)) for kw in keywords)
    ab_cost = sum(float(ab_lookup.get(ab, 0.0)) for ab in abilities)
    return round(kw_cost + ab_cost, 3)


def apply_stat_budget(
    base_stats: int,
    keywords: list[str],
    abilities: list[str],
    cost_model: dict,
    rarity: str,
    cmc: int,
    max_delta: int = 3,
) -> tuple[int, float]:
    """
    Adjust a sampled creature's total P+T stats relative to the average feature load
    for its rarity, so high-cost kits (e.g. Double strike + Flying + ETB) pay stats
    and drawbacks/stomp profiles (e.g. Defender / Trample) receive bonus stats while
    preserving the overall set mean P+T.

    Returns (adjusted_total_stats, kit_stat_cost).
    """
    kit_cost = compute_kit_stat_cost(keywords, abilities, cost_model)
    rarity_l = str(rarity).lower()
    expected_map = cost_model.get("expected_feature_cost_by_rarity", {})
    expected_cost = float(expected_map.get(rarity_l, 0.0))

    # Mean-centered delta: if kit_cost > expected_cost, delta is negative (pays stats)
    raw_delta = expected_cost - kit_cost
    delta = int(np.clip(round(raw_delta), -max_delta, max_delta))

    # Guardrail bounds: toughness >= 1 implies total_stats >= 1;
    # pure vanilla creatures (no keywords/abilities) keep a sensible CMC floor
    lower_bound = max(2, min(max(1, cmc), 6)) if (not keywords and not abilities) else 1
    upper_bound = max(4, round(max(1, cmc) * 2.5 + 5))
    adjusted = int(np.clip(int(base_stats) + delta, lower_bound, upper_bound))
    return adjusted, kit_cost
