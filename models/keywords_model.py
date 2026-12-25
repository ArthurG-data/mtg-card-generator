"""
Phase 2 Keyword, Ability, and Power-Level Stat-Cost Models.

Fits:
1. Color-pie-aware keyword & ability sampling distributions:
   - P(n_keywords | rarity) and P(keyword | color, rarity) masked to COLOR_PIE_KEYWORDS
   - P(n_abilities | rarity) and P(ability | color, rarity) masked to COLOR_PIE_ABILITIES
2. Cross-validated RidgeCV stat-cost model:
   - Predicts creature Power+Toughness from CMC, rarity, evergreen keywords, and ability tags
   - Exposes interpretable stat costs (-coef: positive reduces stats, negative grants bonus stats)
   - Stores expected feature cost per rarity for mean-centered stat-budget adjustments
"""

from __future__ import annotations

import re

import numpy as np
import pandas as pd
from sklearn.linear_model import RidgeCV
from sklearn.model_selection import cross_val_score

from utils.constants import (
    ABILITY_FEATURES,
    COLOR_PIE_ABILITIES,
    COLOR_PIE_KEYWORDS,
    EVERGREEN_KEYWORDS,
)
from utils.feature_extraction_utils import (
    extract_draw_count,
    extract_numbered_mechanic,
    extract_structure_features,
    extract_token_count,
    parse_keywords,
    strip_reminder_text,
)

RARITY_ORDER = ["common", "uncommon", "rare", "mythic"]
COLOR_ORDER = ["W", "U", "B", "R", "G", "C"]


def extract_mana_colors(mana_cost) -> list[str]:
    """Return ordered list of WUBRG colors present in an MTG mana cost (['C'] if colorless)."""
    if not isinstance(mana_cost, str) or not mana_cost.strip():
        return ["C"]
    colors = [c for c in ["W", "U", "B", "R", "G"] if c in mana_cost]
    return colors if colors else ["C"]


def extract_creature_ability_flags(text) -> dict[str, int]:
    """Extract binary Phase 2 creature ability indicators using the cleaned MTG extractors."""
    clean = strip_reminder_text(text if isinstance(text, str) else "")
    low = clean.lower()
    struct = extract_structure_features(clean)
    return {
        "etb": int(struct["has_etb"]),
        "dies": int(bool(re.search(r"\bwhen(?:ever)?\b[^.\n]*?\bdies\b", low))),
        "attack": int(bool(re.search(r"\bwhenever\b[^.\n]*?\battacks\b", low))),
        "activated": int(struct["has_activated"]),
        "draw": int(extract_draw_count(clean) > 0),
        "tokens": int(extract_token_count(clean) > 0),
        "removal": int(bool(re.search(r"\b(?:destroy|exile)\s+target\b", low))),
        "ramp": int(
            bool(
                re.search(r"\badd\s+\{", low)
                or re.search(r"search your library for a (?:basic )?land", low)
            )
        ),
        "lifegain": int(
            bool(re.search(r"\bgain(?:s)?\s+(?:\d+|x|one|two|three|four|five)\s+life\b", low))
        ),
        "counters": int(bool(re.search(r"\+1/\+1\s+counter", low))),
        "scry_surveil": int(
            (extract_numbered_mechanic(clean, "Scry") + extract_numbered_mechanic(clean, "Surveil")) > 0
        ),
    }


def _normalize_kw_list(raw_kws) -> list[str]:
    if isinstance(raw_kws, (list, tuple, set)):
        return [str(k).strip() for k in raw_kws if str(k).strip()]
    return parse_keywords(raw_kws)


def fit_keyword_model(
    creatures_df: pd.DataFrame,
    alpha_count: float = 15.0,
    alpha_kw: float = 10.0,
    alpha_ability: float = 10.0,
    eps: float = 1e-6,
) -> dict:
    """
    Fit Dirichlet-smoothed, color-pie-masked keyword and ability sampling models.
    """
    df = creatures_df.copy()
    df["rarity_name"] = df["rarity_name"].astype(str).str.lower()
    rarities = [r for r in RARITY_ORDER if r in set(df["rarity_name"].unique())]
    if not rarities:
        rarities = sorted(df["rarity_name"].unique().tolist())

    evergreen_set = set(EVERGREEN_KEYWORDS)
    if "kw_list" in df.columns:
        kw_series = df["kw_list"].apply(_normalize_kw_list)
    elif "keywords" in df.columns:
        kw_series = df["keywords"].apply(_normalize_kw_list)
    else:
        kw_series = pd.Series([[] for _ in range(len(df))], index=df.index)

    df["_eg_kws"] = kw_series.apply(lambda kws: [k for k in dict.fromkeys(kws) if k in evergreen_set])
    df["_n_kws"] = df["_eg_kws"].apply(lambda kws: min(2, len(kws)))

    oracle_series = df["oracle_text"] if "oracle_text" in df.columns else pd.Series([""] * len(df), index=df.index)
    ab_dicts = oracle_series.apply(extract_creature_ability_flags)
    df["_abilities"] = ab_dicts.apply(lambda d: [k for k in ABILITY_FEATURES if d[k] > 0])
    df["_n_abilities"] = df["_abilities"].apply(lambda xs: min(2, len(xs)))

    if "mana_cost" in df.columns:
        df["_colors"] = df["mana_cost"].apply(extract_mana_colors)
    elif "color" in df.columns:
        df["_colors"] = df["color"].apply(lambda c: [str(c)] if pd.notna(c) else ["C"])
    else:
        df["_colors"] = [["C"]] * len(df)

    # 1. Keyword count distribution P(n_kw in {0, 1, 2} | rarity)
    count_cols = [0, 1, 2]
    kw_count_raw = (
        df.groupby(["rarity_name", "_n_kws"])
        .size()
        .unstack(fill_value=0)
        .reindex(index=rarities, columns=count_cols, fill_value=0)
        .astype(float)
    )
    kw_count_prior = df["_n_kws"].value_counts(normalize=True).reindex(count_cols).fillna(0.0).values
    kw_count_prior = np.clip(kw_count_prior, eps, None)
    kw_count_prior = kw_count_prior / kw_count_prior.sum()
    kw_count_post = kw_count_raw + alpha_count * kw_count_prior
    kw_count_post = kw_count_post.div(kw_count_post.sum(axis=1), axis=0)

    # 2. Ability count distribution P(n_ab in {0, 1, 2} | rarity)
    ab_count_raw = (
        df.groupby(["rarity_name", "_n_abilities"])
        .size()
        .unstack(fill_value=0)
        .reindex(index=rarities, columns=count_cols, fill_value=0)
        .astype(float)
    )
    ab_count_prior = df["_n_abilities"].value_counts(normalize=True).reindex(count_cols).fillna(0.0).values
    ab_count_prior = np.clip(ab_count_prior, eps, None)
    ab_count_prior = ab_count_prior / ab_count_prior.sum()
    ab_count_post = ab_count_raw + alpha_count * ab_count_prior
    ab_count_post = ab_count_post.div(ab_count_post.sum(axis=1), axis=0)

    # 3. Color-pie-masked P(keyword | color, rarity) and P(ability | color, rarity)
    kw_counts_by_color: dict[str, pd.DataFrame] = {
        c: pd.DataFrame(0.0, index=rarities, columns=EVERGREEN_KEYWORDS) for c in COLOR_ORDER
    }
    ab_counts_by_color: dict[str, pd.DataFrame] = {
        c: pd.DataFrame(0.0, index=rarities, columns=ABILITY_FEATURES) for c in COLOR_ORDER
    }

    for _, row in df.iterrows():
        r = row["rarity_name"]
        if r not in rarities:
            continue
        colors = [c for c in row["_colors"] if c in COLOR_ORDER] or ["C"]
        weight = 1.0 / len(colors)
        for c in colors:
            for kw in row["_eg_kws"]:
                kw_counts_by_color[c].loc[r, kw] += weight
            for ab in row["_abilities"]:
                ab_counts_by_color[c].loc[r, ab] += weight

    kw_post: dict[str, pd.DataFrame] = {}
    ab_post: dict[str, pd.DataFrame] = {}

    for c in COLOR_ORDER:
        # Keywords masked to COLOR_PIE_KEYWORDS[c]
        allowed_kws = COLOR_PIE_KEYWORDS.get(c, set(EVERGREEN_KEYWORDS))
        mask_kw = np.array([1.0 if kw in allowed_kws else 0.0 for kw in EVERGREEN_KEYWORDS])
        c_kw_counts = kw_counts_by_color[c].mul(mask_kw, axis=1)
        col_totals = c_kw_counts.sum(axis=0).values
        if col_totals.sum() > 0:
            prior_kw = np.where(mask_kw > 0, np.clip(col_totals / col_totals.sum(), eps, None), 0.0)
        else:
            prior_kw = mask_kw.copy()
        prior_kw = prior_kw / prior_kw.sum()

        post_kw = c_kw_counts + alpha_kw * prior_kw
        post_kw = post_kw.mul(mask_kw, axis=1)
        post_kw = post_kw.div(post_kw.sum(axis=1), axis=0)
        kw_post[c] = post_kw

        # Abilities masked to COLOR_PIE_ABILITIES[c]
        allowed_abs = COLOR_PIE_ABILITIES.get(c, set(ABILITY_FEATURES))
        mask_ab = np.array([1.0 if ab in allowed_abs else 0.0 for ab in ABILITY_FEATURES])
        c_ab_counts = ab_counts_by_color[c].mul(mask_ab, axis=1)
        ab_totals = c_ab_counts.sum(axis=0).values
        if ab_totals.sum() > 0:
            prior_ab = np.where(mask_ab > 0, np.clip(ab_totals / ab_totals.sum(), eps, None), 0.0)
        else:
            prior_ab = mask_ab.copy()
        prior_ab = prior_ab / prior_ab.sum()

        post_ab = c_ab_counts + alpha_ability * prior_ab
        post_ab = post_ab.mul(mask_ab, axis=1)
        post_ab = post_ab.div(post_ab.sum(axis=1), axis=0)
        ab_post[c] = post_ab

    return {
        "rarities": rarities,
        "colors": list(COLOR_ORDER),
        "keywords": list(EVERGREEN_KEYWORDS),
        "abilities": list(ABILITY_FEATURES),
        "kw_count_post": kw_count_post,
        "ab_count_post": ab_count_post,
        "kw_post": kw_post,
        "ab_post": ab_post,
        "color_pie_keywords": {k: sorted(v) for k, v in COLOR_PIE_KEYWORDS.items()},
        "color_pie_abilities": {k: sorted(v) for k, v in COLOR_PIE_ABILITIES.items()},
    }


def build_creature_feature_matrix(creatures_df: pd.DataFrame) -> pd.DataFrame:
    """Build the Phase 2 regression feature matrix (CMC, rarity, evergreen keywords, abilities)."""
    evergreen_set = set(EVERGREEN_KEYWORDS)
    if "kw_list" in creatures_df.columns:
        kw_series = creatures_df["kw_list"].apply(_normalize_kw_list)
    elif "keywords" in creatures_df.columns:
        kw_series = creatures_df["keywords"].apply(_normalize_kw_list)
    else:
        kw_series = pd.Series([[] for _ in range(len(creatures_df))], index=creatures_df.index)

    oracle_series = (
        creatures_df["oracle_text"]
        if "oracle_text" in creatures_df.columns
        else pd.Series([""] * len(creatures_df), index=creatures_df.index)
    )

    rows = []
    for idx, r in creatures_df.iterrows():
        rarity = str(r["rarity_name"]).lower()
        kws = {k for k in kw_series.loc[idx] if k in evergreen_set}
        ab_flags = extract_creature_ability_flags(oracle_series.loc[idx])
        feat = {
            "cmc": float(r["cmc"]),
            "is_uncommon": int(rarity == "uncommon"),
            "is_rare": int(rarity == "rare"),
            "is_mythic": int(rarity == "mythic"),
        }
        for kw in EVERGREEN_KEYWORDS:
            feat[f"kw_{kw}"] = int(kw in kws)
        for ab in ABILITY_FEATURES:
            feat[f"ab_{ab}"] = int(ab_flags[ab])
        rows.append(feat)

    return pd.DataFrame(rows, index=creatures_df.index)


def fit_power_level_cost_model(
    creatures_df: pd.DataFrame,
    alphas: list[float] | None = None,
) -> dict:
    """
    Fit a joint cross-validated RidgeCV model estimating creature P+T stat costs
    for all evergreen keywords and extracted ability features simultaneously.

    Sign convention for lookup tables:
      positive cost -> reduces creature stats (e.g. Double strike +1.5, Flying +0.4, ETB +0.6)
      negative cost -> grants bonus stats (e.g. Defender -1.3, Trample -1.4)
    """
    df = creatures_df.copy()
    stats_col = "Stats" if "Stats" in df.columns else "stats"
    df = df.dropna(subset=[stats_col, "cmc", "rarity_name"]).copy()
    df["rarity_name"] = df["rarity_name"].astype(str).str.lower()

    X = build_creature_feature_matrix(df)
    y = df[stats_col].astype(float).values

    alpha_grid = alphas if alphas is not None else [0.5, 1.0, 2.5, 5.0, 10.0, 25.0, 50.0, 100.0]
    ridge = RidgeCV(alphas=alpha_grid)
    ridge.fit(X, y)

    n_splits = min(5, max(2, len(df) // 10))
    if len(df) >= 20:
        cv_r2 = float(cross_val_score(RidgeCV(alphas=alpha_grid), X, y, cv=n_splits, scoring="r2").mean())
        cv_mae = float(
            -cross_val_score(RidgeCV(alphas=alpha_grid), X, y, cv=n_splits, scoring="neg_mean_absolute_error").mean()
        )
    else:
        preds = ridge.predict(X)
        ss_res = float(np.sum((y - preds) ** 2))
        ss_tot = float(np.sum((y - y.mean()) ** 2))
        cv_r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else 0.0
        cv_mae = float(np.mean(np.abs(y - preds)))

    coefs = pd.Series(ridge.coef_, index=X.columns)

    keyword_cost_lookup = {
        kw: round(float(-coefs[f"kw_{kw}"]), 4) for kw in EVERGREEN_KEYWORDS
    }
    ability_cost_lookup = {
        ab: round(float(-coefs[f"ab_{ab}"]), 4) for ab in ABILITY_FEATURES
    }

    # Expected average feature cost per rarity (for mean-centered stat-budget adjustments)
    feature_cols = [f"kw_{kw}" for kw in EVERGREEN_KEYWORDS] + [f"ab_{ab}" for ab in ABILITY_FEATURES]
    cost_vec = np.array(
        [keyword_cost_lookup[kw] for kw in EVERGREEN_KEYWORDS]
        + [ability_cost_lookup[ab] for ab in ABILITY_FEATURES],
        dtype=float,
    )
    row_costs = X[feature_cols].values @ cost_vec
    df["_row_cost"] = row_costs

    expected_feature_cost_by_rarity = {
        r: round(float(df.loc[df["rarity_name"] == r, "_row_cost"].mean()), 4)
        for r in RARITY_ORDER
        if (df["rarity_name"] == r).any()
    }
    global_expected_cost = round(float(row_costs.mean()), 4) if len(row_costs) > 0 else 0.0
    for r in RARITY_ORDER:
        expected_feature_cost_by_rarity.setdefault(r, global_expected_cost)

    # Clean empirical median baseline by CMC (common rarity, capped at 7+)
    common_df = df[df["rarity_name"] == "common"]
    source_for_base = common_df if len(common_df) >= 10 else df
    baseline_by_cmc: dict[int, float] = {}
    for cmc_val in range(1, 7):
        sub = source_for_base[source_for_base["cmc"] == cmc_val][stats_col]
        if len(sub) > 0:
            baseline_by_cmc[cmc_val] = round(float(sub.median()), 2)
    tail_sub = source_for_base[source_for_base["cmc"] >= 7][stats_col]
    if len(tail_sub) > 0:
        baseline_by_cmc[7] = round(float(tail_sub.median()), 2)

    feature_counts = {col: int((X[col] > 0).sum()) for col in feature_cols}

    return {
        "keyword_cost_lookup": keyword_cost_lookup,
        "ability_cost_lookup": ability_cost_lookup,
        "expected_feature_cost_by_rarity": expected_feature_cost_by_rarity,
        "baseline_by_cmc": baseline_by_cmc,
        "cmc_slope": round(float(coefs["cmc"]), 4),
        "rarity_bumps": {
            "common": 0.0,
            "uncommon": round(float(coefs["is_uncommon"]), 4),
            "rare": round(float(coefs["is_rare"]), 4),
            "mythic": round(float(coefs["is_mythic"]), 4),
        },
        "intercept": round(float(ridge.intercept_), 4),
        "alpha": float(ridge.alpha_),
        "cv_r2": round(cv_r2, 4),
        "cv_mae": round(cv_mae, 4),
        "feature_counts": feature_counts,
        "n_samples": len(df),
    }


def export_cost_tables_csv(cost_model: dict, models_dir: str = "models/saved") -> None:
    """Write human-readable keyword_costs.csv and ability_costs.csv alongside the pickled model."""
    from pathlib import Path

    out_dir = Path(models_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    counts = cost_model.get("feature_counts", {})

    kw_rows = [
        {"keyword": kw, "stat_cost": cost, "sample_count": counts.get(f"kw_{kw}", 0)}
        for kw, cost in sorted(cost_model["keyword_cost_lookup"].items(), key=lambda kv: -kv[1])
    ]
    pd.DataFrame(kw_rows).to_csv(out_dir / "keyword_costs.csv", index=False)

    ab_rows = [
        {"ability": ab, "stat_cost": cost, "sample_count": counts.get(f"ab_{ab}", 0)}
        for ab, cost in sorted(cost_model["ability_cost_lookup"].items(), key=lambda kv: -kv[1])
    ]
    pd.DataFrame(ab_rows).to_csv(out_dir / "ability_costs.csv", index=False)
