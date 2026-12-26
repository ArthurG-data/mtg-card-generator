"""
Phase 2 / 2.5 Creature Keyword/Ability Sampling and Stat-Budget Application.
"""

from __future__ import annotations

import numpy as np

from models.keywords_model import cmc_count_bucket
from utils.constants import (
    INCOMPATIBLE_KEYWORD_ABILITY_PAIRS,
    INCOMPATIBLE_KEYWORD_PAIRS,
    WUBRG_ORDER,
)

_WUBRG_SET = set(WUBRG_ORDER)


def _resolve_color_keys(color: str | list[str] | tuple[str, ...], available: set[str]) -> list[str]:
    """Normalize a mono, multicolor ('WU' / ['W','U']), or colorless ('C' / []) spec to valid table keys."""
    if isinstance(color, (list, tuple, set)):
        syms = [str(c) for c in color if str(c) in _WUBRG_SET and str(c) in available]
    elif isinstance(color, str):
        s = color.strip()
        if s == "C" or not s:
            syms = []
        else:
            syms = [ch for ch in s if ch in _WUBRG_SET and ch in available]
    else:
        syms = []

    if syms:
        return list(dict.fromkeys(syms))
    return ["C"] if "C" in available else sorted(available)[:1]


def _is_compatible(candidate: str, chosen: list[str]) -> bool:
    for existing in chosen:
        if frozenset({candidate, existing}) in INCOMPATIBLE_KEYWORD_PAIRS:
            return False
    return True


def _is_ability_compatible(ability: str, keywords: list[str] | None) -> bool:
    if not keywords:
        return True
    for kw in keywords:
        if (kw, ability) in INCOMPATIBLE_KEYWORD_ABILITY_PAIRS:
            return False
    return True


def _sample_count(
    keyword_model: dict,
    rarity_l: str,
    cmc: int | None,
    by_cmc_key: str,
    by_rar_key: str,
    rng: np.random.Generator,
) -> int:
    count_df = keyword_model[by_rar_key]
    if rarity_l not in count_df.index:
        rarity_l = count_df.index[0]
    count_vals = list(count_df.columns)

    by_cmc = keyword_model.get(by_cmc_key)
    if cmc is not None and isinstance(by_cmc, dict):
        bucket = cmc_count_bucket(cmc)
        probs = by_cmc.get((rarity_l, bucket))
        if probs is not None:
            p = np.asarray(probs, dtype=float)
            if p.sum() > 0:
                p = p / p.sum()
                return int(rng.choice(count_vals, p=p))

    count_probs = count_df.loc[rarity_l].values.astype(float)
    count_probs = count_probs / count_probs.sum()
    return int(rng.choice(count_vals, p=count_probs))


def sample_creature_keywords(
    keyword_model: dict,
    color: str | list[str],
    rarity: str,
    rng: np.random.Generator | None = None,
    cmc: int | None = None,
) -> list[str]:
    """
    Sample 0..2 distinct, color-pie-legal, mutually compatible evergreen keywords.
    Supports mono-color ('W'), multicolor ('WU' or ['W', 'U']), and colorless ('C' or []),
    and conditions keyword count on CMC bucket when available.
    """
    rng = rng if rng is not None else np.random.default_rng()
    rarity_l = str(rarity).lower()

    n_kw = _sample_count(
        keyword_model,
        rarity_l=rarity_l,
        cmc=cmc,
        by_cmc_key="kw_count_by_cmc_post",
        by_rar_key="kw_count_post",
        rng=rng,
    )
    if n_kw == 0:
        return []

    color_keys = _resolve_color_keys(color, set(keyword_model["kw_post"].keys()))
    candidates = list(keyword_model["kw_post"][color_keys[0]].columns)
    blended = np.zeros(len(candidates), dtype=float)
    for ck in color_keys:
        kw_df = keyword_model["kw_post"][ck]
        kw_row = kw_df.loc[rarity_l] if rarity_l in kw_df.index else kw_df.iloc[0]
        blended += kw_row.values.astype(float)
    blended /= max(1, len(color_keys))

    chosen: list[str] = []
    for _ in range(n_kw):
        masked = np.array(
            [
                p if (kw not in chosen and _is_compatible(kw, chosen)) else 0.0
                for kw, p in zip(candidates, blended)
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
    color: str | list[str],
    rarity: str,
    rng: np.random.Generator | None = None,
    cmc: int | None = None,
    keywords: list[str] | None = None,
) -> list[str]:
    """
    Sample 0..2 distinct, color-pie-legal creature ability tags compatible with
    the creature's sampled keywords (e.g. never assigning 'attack' to 'Defender').
    """
    rng = rng if rng is not None else np.random.default_rng()
    rarity_l = str(rarity).lower()

    n_ab = _sample_count(
        keyword_model,
        rarity_l=rarity_l,
        cmc=cmc,
        by_cmc_key="ab_count_by_cmc_post",
        by_rar_key="ab_count_post",
        rng=rng,
    )
    if n_ab == 0:
        return []

    color_keys = _resolve_color_keys(color, set(keyword_model["ab_post"].keys()))
    candidates = list(keyword_model["ab_post"][color_keys[0]].columns)
    blended = np.zeros(len(candidates), dtype=float)
    for ck in color_keys:
        ab_df = keyword_model["ab_post"][ck]
        ab_row = ab_df.loc[rarity_l] if rarity_l in ab_df.index else ab_df.iloc[0]
        blended += ab_row.values.astype(float)
    blended /= max(1, len(color_keys))

    chosen: list[str] = []
    for _ in range(n_ab):
        masked = np.array(
            [
                p if (ab not in chosen and _is_ability_compatible(ab, keywords)) else 0.0
                for ab, p in zip(candidates, blended)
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


def compute_kit_stat_cost(
    keywords: list[str],
    abilities: list[str],
    cost_model: dict,
    cmc: int | None = None,
    *,
    terms: list | None = None,
) -> float:
    """
    Total estimated descriptive stat association of a creature's keywords and abilities
    (positive = reduces stats; negative = associated with larger stats).
    Applies CMC interaction adjustments (e.g. low- vs high-CMC Trample) when cmc is provided.
    """
    kw_lookup = cost_model.get("keyword_cost_lookup", {})
    ab_lookup = cost_model.get("ability_cost_lookup", {})
    interactions = cost_model.get("cmc_interaction_costs", {})

    def cost(kind, name, table):
        source = kind
        value = table.get(name)
        if kind == "keyword" and cmc is not None and name in interactions:
            inter = interactions[name]
            source = "low_cmc_cost" if int(cmc) <= int(inter["low_cmc_max"]) else "high_cmc_cost"
            value = inter[source]
        if terms is not None:
            interval = cost_model.get(f"{kind}_ci", {}).get(name) if source == kind else None
            terms.append({
                "kind": kind,
                "name": name,
                "source": source,
                "cost": float(value) if value is not None else None,
                "interval": list(interval) if value is not None and interval is not None else None,
            })
        return float(value) if value is not None else 0.0

    kw_cost = 0.0
    for k in keywords:
        kw_cost += cost("keyword", k, kw_lookup)
    ab_cost = sum(cost("ability", a, ab_lookup) for a in abilities)
    return round(kw_cost + ab_cost, 3)


def apply_stat_budget(
    base_stats: int,
    keywords: list[str],
    abilities: list[str],
    cost_model: dict,
    rarity: str,
    cmc: int,
    max_delta: int = 3,
    rng: np.random.Generator | None = None,
    *,
    trace: dict | None = None,
) -> tuple[int, float]:
    """
    Adjust a sampled creature's total P+T stats relative to the average feature load
    for its (rarity, cmc_bucket) using unbiased stochastic rounding so single-keyword
    kits (e.g. Flying, Lifelink, self_etb) produce true mean stat shifts rather than
    rounding to zero.

    Returns (adjusted_total_stats, kit_stat_cost).
    """
    rng = rng if rng is not None else np.random.default_rng()
    terms = [] if trace is not None else None
    kit_cost = compute_kit_stat_cost(keywords, abilities, cost_model, cmc=cmc, terms=terms)
    rarity_l = str(rarity).lower()

    expected_by_rc = cost_model.get("expected_feature_cost_by_rarity_cmc", {})
    expected_by_r = cost_model.get("expected_feature_cost_by_rarity", {})
    bucket = cmc_count_bucket(cmc)
    if (rarity_l, bucket) in expected_by_rc:
        expected_cost = float(expected_by_rc[(rarity_l, bucket)])
    else:
        expected_cost = float(expected_by_r.get(rarity_l, 0.0))

    # Mean-centered unbiased stochastic rounding: E[floor(x + U)] == x
    raw_delta = expected_cost - kit_cost
    draw = float(rng.random())
    stochastic_delta = int(np.floor(raw_delta + draw))
    delta = int(np.clip(stochastic_delta, -max_delta, max_delta))

    # Guardrail bounds: toughness >= 1 implies total_stats >= 1;
    # pure vanillas anchor near baseline_by_cmc - 1 so high-CMC vanillas stay realistic
    if not keywords and not abilities:
        baseline_map = cost_model.get("baseline_by_cmc", {})
        cmc_key = min(max(1, int(cmc)), 7)
        if cmc_key in baseline_map:
            lower_bound = max(2, round(float(baseline_map[cmc_key])) - 1)
        else:
            lower_bound = max(2, min(max(1, int(cmc)), 6))
    else:
        lower_bound = 1

    upper_bound = max(4, round(max(1, int(cmc)) * 2.5 + 5))
    adjusted = int(np.clip(int(base_stats) + delta, lower_bound, upper_bound))
    if trace is not None:
        trace.update(
            base=int(base_stats), terms=terms, kit_cost=kit_cost, expected=expected_cost,
            bucket=bucket, mana_value=int(cmc),
            reference="rarity_mv" if (rarity_l, bucket) in expected_by_rc else
                      "rarity" if rarity_l in expected_by_r else "missing",
            draw=draw, raw_delta=raw_delta, rounded_delta=stochastic_delta,
            limit=max_delta, limited_delta=delta, bounds=[lower_bound, upper_bound], adjusted=adjusted,
        )
    return adjusted, kit_cost
