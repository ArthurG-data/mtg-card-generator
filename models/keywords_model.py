"""
Phase 2 / 2.5 Keyword, Ability, and Power-Level Stat-Association Models.

Fits:
1. Color-pie-aware, CMC-conditioned keyword & ability sampling distributions:
   - P(n_keywords | rarity, cmc_bucket) and P(keyword | color, rarity) masked to COLOR_PIE_KEYWORDS
   - P(n_abilities | rarity, cmc_bucket) and P(ability | color, rarity) masked to COLOR_PIE_ABILITIES
2. Cross-validated RidgeCV stat-association model:
   - Predicts creature Power+Toughness from CMC, rarity, evergreen keywords,
     CMC interactions (e.g. low- vs high-CMC Trample), and cleaned ability tags
   - Reports full R² ablation (CMC-only -> +rarity -> +kits, plus grouped-by-set CV)
   - Computes 95% bootstrap confidence intervals for every feature association
   - Stores expected feature association per (rarity, cmc_bucket) for mean-centered budgeting
"""

from __future__ import annotations

import re

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge, RidgeCV
from sklearn.model_selection import GroupKFold, KFold, cross_val_score

from utils.constants import (
    ABILITY_FEATURES,
    COLOR_PIE_ABILITIES,
    COLOR_PIE_KEYWORDS,
    EVERGREEN_KEYWORDS,
    VALID_RARITIES,
)
from utils.feature_extraction_utils import (
    extract_draw_count,
    extract_numbered_mechanic,
    extract_structure_features,
    extract_token_count,
    parse_keywords,
    strip_reminder_text,
)

RARITY_ORDER = list(VALID_RARITIES)
COLOR_ORDER = ["W", "U", "B", "R", "G", "C"]
CMC_COUNT_BUCKETS = ["1", "2", "3", "4", "5", "6+"]


def cmc_count_bucket(cmc: int | float) -> str:
    """Map integer CMC to a count-conditioning bucket ('1'..'5', '6+')."""
    val = int(round(float(cmc)))
    if val <= 1:
        return "1"
    if val >= 6:
        return "6+"
    return str(val)


def extract_mana_colors(mana_cost) -> list[str]:
    """Return ordered list of WUBRG colors present in an MTG mana cost (['C'] if colorless)."""
    if not isinstance(mana_cost, str) or not mana_cost.strip():
        return ["C"]
    colors = [c for c in ["W", "U", "B", "R", "G"] if c in mana_cost]
    return colors if colors else ["C"]


def extract_creature_ability_flags(text) -> dict[str, int]:
    """
    Extract cleaned binary creature ability indicators from oracle text.

    Splits self-ETB vs other-ETB (including landfall), separates creature removal
    (including red targeted damage & green fight) from artifact/enchantment hate
    and graveyard hate, captures red/blue loot & rummage separately from pure
    card draw, and widens ramp detection to cover 'add one mana' wording.
    """
    clean = strip_reminder_text(text if isinstance(text, str) else "")
    low = clean.lower()
    struct = extract_structure_features(clean)

    # Split self-ETB vs other-permanent ETB (clause-by-clause)
    has_self_etb = False
    has_other_etb = False
    for line in low.split("\n"):
        if "enters" not in line:
            continue
        if re.search(
            r"\bwhen(?:ever)?\s+(?:a|an|another|one or more|any|it or another|this creature or another)\b[^.\n,]*?\benters\b",
            line,
        ):
            has_other_etb = True
        elif re.search(
            r"\bwhen(?:ever)?\s+(?:this\s+(?:creature|permanent|artifact|enchantment|vehicle)|[a-z][a-z0-9,' \-]{0,45}?)\s+enters\b",
            line,
        ):
            has_self_etb = True
        elif re.search(r"\bwhenever\b[^.\n,]*?\benters\b", line):
            has_other_etb = True

    # Looting / rummaging / impulse draw (red & blue card filtering)
    loot_rummage = bool(
        re.search(r"\bdraw\s+(?:a|one|two)\s+cards?,?\s+then\s+discard\b", low)
        or re.search(r"\bdiscard\s+(?:a|one|two|\w+)\s+cards?(?:\.|,|:|\s+then)[^;\n]{0,30}\bdraw\b", low)
        or re.search(r"\bdiscard\s+your\s+hand[^;\n]{0,30}\bdraw\b", low)
        or re.search(
            r"\bexile\s+the\s+top\s+(?:card|\w+\s+cards)\s+of\s+your\s+library[^;\n]{0,45}\bmay\s+(?:play|cast)\b",
            low,
        )
    )

    # Creature / permanent removal (destroy/exile creature/planeswalker/permanent, burn, fight, -X/-X)
    creature_removal = bool(
        re.search(
            r"\b(?:destroy|exile)\s+(?:up to one\s+|another\s+)?target\s+"
            r"(?:nonland\s+|tapped\s+|untapped\s+|attacking\s+|blocking\s+|other\s+)*"
            r"(?:creature|planeswalker|permanent)\b",
            low,
        )
        or re.search(
            r"\bdeals?\s+(?:\d+|x|damage equal to[^.\n]{0,35})\s+damage\s+to\s+"
            r"(?:up to one\s+|another\s+)?(?:any\s+target|target\s+(?:creature|planeswalker))",
            low,
        )
        or re.search(r"\bfights?\s+(?:up to one\s+)?target\b", low)
        or re.search(r"\btarget\s+(?:creature|opponent'?s creature)[^.\n]*?\bgets?\s+-\d+/-\d+\b", low)
    )

    artifact_enchantment_removal = bool(
        re.search(
            r"\b(?:destroy|exile)\s+(?:up to one\s+|another\s+)?target\s+(?:artifact|enchantment)\b",
            low,
        )
    )

    graveyard_hate = bool(
        re.search(
            r"\bexile\s+(?:up to \w+\s+)?target\s+(?:creature\s+|instant\s+|sorcery\s+)?cards?\s+from\s+"
            r"(?:a|an|any|target\s+player'?s|your\s+opponent'?s)?\s*graveyard",
            low,
        )
        or re.search(r"\bexile\s+(?:a|target)\s+player'?s\s+graveyard\b", low)
    )

    ramp = bool(
        re.search(r"\badd\s+(?:\{|one\s+mana|two\s+mana|three\s+mana|an\s+amount\s+of)\b", low)
        or re.search(r"search your library for a (?:basic )?(?:\w+\s+)?land", low)
    )

    raw_draw = extract_draw_count(clean) > 0
    pure_draw = raw_draw and not loot_rummage

    return {
        "self_etb": int(has_self_etb),
        "other_etb": int(has_other_etb),
        "dies": int(bool(re.search(r"\bwhen(?:ever)?\b[^.\n]*?\bdies\b", low))),
        "attack": int(bool(re.search(r"\bwhenever\b[^.\n]*?\battacks\b", low))),
        "activated": int(struct["has_activated"]),
        "draw": int(pure_draw),
        "loot_rummage": int(loot_rummage),
        "tokens": int(extract_token_count(clean) > 0),
        "creature_removal": int(creature_removal),
        "artifact_enchantment_removal": int(artifact_enchantment_removal),
        "graveyard_hate": int(graveyard_hate),
        "ramp": int(ramp),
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
    alpha_cmc_count: float = 10.0,
    alpha_kw: float = 10.0,
    alpha_ability: float = 10.0,
    eps: float = 1e-6,
) -> dict:
    """
    Fit Dirichlet-smoothed, color-pie-masked keyword and ability sampling models,
    including CMC-bucket-conditioned keyword/ability count distributions.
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

    oracle_series = (
        df["oracle_text"] if "oracle_text" in df.columns else pd.Series([""] * len(df), index=df.index)
    )
    ab_dicts = oracle_series.apply(extract_creature_ability_flags)
    df["_abilities"] = ab_dicts.apply(lambda d: [k for k in ABILITY_FEATURES if d[k] > 0])
    df["_n_abilities"] = df["_abilities"].apply(lambda xs: min(2, len(xs)))

    if "cmc" in df.columns:
        df["_cmc_bucket"] = df["cmc"].fillna(3).apply(cmc_count_bucket)
    else:
        df["_cmc_bucket"] = "3"

    if "mana_cost" in df.columns:
        df["_colors"] = df["mana_cost"].apply(extract_mana_colors)
    elif "color" in df.columns:
        df["_colors"] = df["color"].apply(lambda c: [str(c)] if pd.notna(c) else ["C"])
    else:
        df["_colors"] = [["C"]] * len(df)

    count_cols = [0, 1, 2]

    def _fit_count_tables(count_col_name: str):
        # Marginal by rarity
        raw_r = (
            df.groupby(["rarity_name", count_col_name])
            .size()
            .unstack(fill_value=0)
            .reindex(index=rarities, columns=count_cols, fill_value=0)
            .astype(float)
        )
        global_prior = df[count_col_name].value_counts(normalize=True).reindex(count_cols).fillna(0.0).values
        global_prior = np.clip(global_prior, eps, None)
        global_prior = global_prior / global_prior.sum()

        post_r = raw_r + alpha_count * global_prior
        post_r = post_r.div(post_r.sum(axis=1), axis=0)

        # CMC-bucket marginal prior P(n | cmc_bucket)
        raw_c = (
            df.groupby(["_cmc_bucket", count_col_name])
            .size()
            .unstack(fill_value=0)
            .reindex(index=CMC_COUNT_BUCKETS, columns=count_cols, fill_value=0)
            .astype(float)
        )
        post_c = raw_c + (alpha_cmc_count * 0.5) * global_prior
        post_c = post_c.div(post_c.sum(axis=1), axis=0)

        # Joint (rarity, cmc_bucket) shrunk toward P(n | cmc_bucket)
        by_rar_cmc: dict[tuple[str, str], np.ndarray] = {}
        for r in rarities:
            for b in CMC_COUNT_BUCKETS:
                sub = df[(df["rarity_name"] == r) & (df["_cmc_bucket"] == b)]
                cnt = sub[count_col_name].value_counts().reindex(count_cols).fillna(0.0).values.astype(float)
                parent = post_c.loc[b].values.astype(float)
                p = cnt + alpha_cmc_count * parent
                p = p / p.sum()
                by_rar_cmc[(r, b)] = p

        return post_r, post_c, by_rar_cmc

    kw_count_post, kw_count_by_cmc_marginal, kw_count_by_cmc_post = _fit_count_tables("_n_kws")
    ab_count_post, ab_count_by_cmc_marginal, ab_count_by_cmc_post = _fit_count_tables("_n_abilities")

    # Color-pie-masked P(keyword | color, rarity) and P(ability | color, rarity)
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
        "cmc_buckets": list(CMC_COUNT_BUCKETS),
        "keywords": list(EVERGREEN_KEYWORDS),
        "abilities": list(ABILITY_FEATURES),
        "kw_count_post": kw_count_post,
        "ab_count_post": ab_count_post,
        "kw_count_by_cmc_marginal": kw_count_by_cmc_marginal,
        "ab_count_by_cmc_marginal": ab_count_by_cmc_marginal,
        "kw_count_by_cmc_post": kw_count_by_cmc_post,
        "ab_count_by_cmc_post": ab_count_by_cmc_post,
        "kw_post": kw_post,
        "ab_post": ab_post,
        "color_pie_keywords": {k: sorted(v) for k, v in COLOR_PIE_KEYWORDS.items()},
        "color_pie_abilities": {k: sorted(v) for k, v in COLOR_PIE_ABILITIES.items()},
    }


def build_creature_feature_matrix(creatures_df: pd.DataFrame) -> pd.DataFrame:
    """
    Build the creature regression feature matrix (CMC, rarity, evergreen keywords,
    low-CMC Trample interaction, and cleaned ability tags).
    """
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
        cmc_val = float(r["cmc"])
        kws = {k for k in kw_series.loc[idx] if k in evergreen_set}
        ab_flags = extract_creature_ability_flags(oracle_series.loc[idx])
        feat = {
            "cmc": cmc_val,
            "is_uncommon": int(rarity == "uncommon"),
            "is_rare": int(rarity == "rare"),
            "is_mythic": int(rarity == "mythic"),
        }
        for kw in EVERGREEN_KEYWORDS:
            feat[f"kw_{kw}"] = int(kw in kws)
        # CMC interaction for Trample to decouple small- vs big-body selection confounding
        feat["kw_Trample_low_cmc"] = int(("Trample" in kws) and (cmc_val <= 3.0))
        for ab in ABILITY_FEATURES:
            feat[f"ab_{ab}"] = int(ab_flags[ab])
        rows.append(feat)

    return pd.DataFrame(rows, index=creatures_df.index)


def fit_power_level_cost_model(
    creatures_df: pd.DataFrame,
    alphas: list[float] | None = None,
    n_bootstrap: int = 80,
) -> dict:
    """
    Fit a joint cross-validated RidgeCV model estimating descriptive creature P+T
    stat associations for evergreen keywords (including low- vs high-CMC Trample)
    and cleaned ability features simultaneously, with R² ablation and 95% bootstrap CIs.

    Sign convention for lookup tables:
      positive stat_association -> reduces creature stats (e.g. Double strike, Flying, self_etb)
      negative stat_association -> associated with larger bodies (e.g. Defender, high-CMC Trample)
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
    cv_r2_cmc_only = 0.0
    cv_r2_cmc_rarity = 0.0
    cv_mae_cmc_rarity = 0.0
    cv_r2_grouped_set = None

    if len(df) >= 20:
        kf = KFold(n_splits=n_splits, shuffle=True, random_state=42)
        cv_r2 = float(cross_val_score(RidgeCV(alphas=alpha_grid), X, y, cv=kf, scoring="r2").mean())
        cv_mae = float(
            -cross_val_score(RidgeCV(alphas=alpha_grid), X, y, cv=kf, scoring="neg_mean_absolute_error").mean()
        )
        cv_r2_cmc_only = float(
            cross_val_score(RidgeCV(alphas=alpha_grid), X[["cmc"]], y, cv=kf, scoring="r2").mean()
        )
        rarity_cols = ["cmc", "is_uncommon", "is_rare", "is_mythic"]
        cv_r2_cmc_rarity = float(
            cross_val_score(RidgeCV(alphas=alpha_grid), X[rarity_cols], y, cv=kf, scoring="r2").mean()
        )
        cv_mae_cmc_rarity = float(
            -cross_val_score(
                RidgeCV(alphas=alpha_grid), X[rarity_cols], y, cv=kf, scoring="neg_mean_absolute_error"
            ).mean()
        )
        if "set_name" in df.columns and df["set_name"].nunique() >= n_splits:
            gkf = GroupKFold(n_splits=n_splits)
            cv_r2_grouped_set = round(
                float(
                    cross_val_score(
                        RidgeCV(alphas=alpha_grid), X, y, cv=gkf, groups=df["set_name"].values, scoring="r2"
                    ).mean()
                ),
                4,
            )
    else:
        preds = ridge.predict(X)
        ss_res = float(np.sum((y - preds) ** 2))
        ss_tot = float(np.sum((y - y.mean()) ** 2))
        cv_r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else 0.0
        cv_mae = float(np.mean(np.abs(y - preds)))

    coefs = pd.Series(ridge.coef_, index=X.columns)

    keyword_cost_lookup = {kw: round(float(-coefs[f"kw_{kw}"]), 4) for kw in EVERGREEN_KEYWORDS}
    ability_cost_lookup = {ab: round(float(-coefs[f"ab_{ab}"]), 4) for ab in ABILITY_FEATURES}

    trample_high_cost = round(float(-coefs["kw_Trample"]), 4)
    trample_low_cost = round(float(-(coefs["kw_Trample"] + coefs["kw_Trample_low_cmc"])), 4)
    cmc_interaction_costs = {
        "Trample": {
            "low_cmc_max": 3,
            "low_cmc_cost": trample_low_cost,
            "high_cmc_cost": trample_high_cost,
        }
    }

    # Bootstrap 95% confidence intervals at selected alpha
    boot_rng = np.random.default_rng(42)
    X_np = X.values
    n_obs = len(y)
    boot_coefs = np.zeros((max(1, n_bootstrap), X.shape[1]), dtype=float)
    if n_obs >= 20 and n_bootstrap > 0:
        for b in range(n_bootstrap):
            idx_b = boot_rng.integers(0, n_obs, size=n_obs)
            m_b = Ridge(alpha=float(ridge.alpha_))
            m_b.fit(X_np[idx_b], y[idx_b])
            boot_coefs[b] = -m_b.coef_
        col_idx = {c: i for i, c in enumerate(X.columns)}
        keyword_ci = {
            kw: (
                round(float(np.percentile(boot_coefs[:, col_idx[f"kw_{kw}"]], 2.5)), 4),
                round(float(np.percentile(boot_coefs[:, col_idx[f"kw_{kw}"]], 97.5)), 4),
            )
            for kw in EVERGREEN_KEYWORDS
        }
        ability_ci = {
            ab: (
                round(float(np.percentile(boot_coefs[:, col_idx[f"ab_{ab}"]], 2.5)), 4),
                round(float(np.percentile(boot_coefs[:, col_idx[f"ab_{ab}"]], 97.5)), 4),
            )
            for ab in ABILITY_FEATURES
        }
    else:
        keyword_ci = {kw: (c, c) for kw, c in keyword_cost_lookup.items()}
        ability_ci = {ab: (c, c) for ab, c in ability_cost_lookup.items()}

    # Expected average feature association per rarity and (rarity, cmc_bucket)
    feature_cols = [f"kw_{kw}" for kw in EVERGREEN_KEYWORDS] + ["kw_Trample_low_cmc"] + [
        f"ab_{ab}" for ab in ABILITY_FEATURES
    ]
    cost_vec = np.array(
        [keyword_cost_lookup[kw] for kw in EVERGREEN_KEYWORDS]
        + [round(float(-coefs["kw_Trample_low_cmc"]), 4)]
        + [ability_cost_lookup[ab] for ab in ABILITY_FEATURES],
        dtype=float,
    )
    row_costs = X[feature_cols].values @ cost_vec
    df["_row_cost"] = row_costs
    df["_cmc_bucket"] = df["cmc"].apply(cmc_count_bucket)

    expected_feature_cost_by_rarity = {
        r: round(float(df.loc[df["rarity_name"] == r, "_row_cost"].mean()), 4)
        for r in RARITY_ORDER
        if (df["rarity_name"] == r).any()
    }
    global_expected_cost = round(float(row_costs.mean()), 4) if len(row_costs) > 0 else 0.0
    for r in RARITY_ORDER:
        expected_feature_cost_by_rarity.setdefault(r, global_expected_cost)

    expected_feature_cost_by_rarity_cmc: dict[tuple[str, str], float] = {}
    for r in RARITY_ORDER:
        for b in CMC_COUNT_BUCKETS:
            sub = df[(df["rarity_name"] == r) & (df["_cmc_bucket"] == b)]["_row_cost"]
            if len(sub) >= 5:
                expected_feature_cost_by_rarity_cmc[(r, b)] = round(float(sub.mean()), 4)
            else:
                expected_feature_cost_by_rarity_cmc[(r, b)] = expected_feature_cost_by_rarity[r]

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
        "keyword_stat_associations": dict(keyword_cost_lookup),
        "ability_stat_associations": dict(ability_cost_lookup),
        "keyword_ci": keyword_ci,
        "ability_ci": ability_ci,
        "cmc_interaction_costs": cmc_interaction_costs,
        "expected_feature_cost_by_rarity": expected_feature_cost_by_rarity,
        "expected_feature_cost_by_rarity_cmc": expected_feature_cost_by_rarity_cmc,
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
        "cv_r2_cmc_only": round(cv_r2_cmc_only, 4),
        "cv_r2_cmc_rarity": round(cv_r2_cmc_rarity, 4),
        "cv_mae_cmc_rarity": round(cv_mae_cmc_rarity, 4),
        "cv_r2_grouped_set": cv_r2_grouped_set,
        "feature_counts": feature_counts,
        "n_samples": len(df),
    }


def export_cost_tables_csv(cost_model: dict, models_dir: str = "models/saved") -> None:
    """Write human-readable keyword_costs.csv and ability_costs.csv with 95% CIs."""
    from pathlib import Path

    out_dir = Path(models_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    counts = cost_model.get("feature_counts", {})
    kw_ci = cost_model.get("keyword_ci", {})
    ab_ci = cost_model.get("ability_ci", {})

    kw_rows = [
        {
            "keyword": kw,
            "stat_association": cost,
            "stat_cost": cost,
            "ci_low": kw_ci.get(kw, (cost, cost))[0],
            "ci_high": kw_ci.get(kw, (cost, cost))[1],
            "sample_count": counts.get(f"kw_{kw}", 0),
        }
        for kw, cost in sorted(cost_model["keyword_cost_lookup"].items(), key=lambda kv: -kv[1])
    ]
    pd.DataFrame(kw_rows).to_csv(out_dir / "keyword_costs.csv", index=False)

    ab_rows = [
        {
            "ability": ab,
            "stat_association": cost,
            "stat_cost": cost,
            "ci_low": ab_ci.get(ab, (cost, cost))[0],
            "ci_high": ab_ci.get(ab, (cost, cost))[1],
            "sample_count": counts.get(f"ab_{ab}", 0),
        }
        for ab, cost in sorted(cost_model["ability_cost_lookup"].items(), key=lambda kv: -kv[1])
    ]
    pd.DataFrame(ab_rows).to_csv(out_dir / "ability_costs.csv", index=False)
