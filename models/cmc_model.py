import numpy as np
import pandas as pd

from utils.card_preprocessing import make_and_ensure_non_land


def fit_cmc_model_by_rarity_primary(
    df_non_land: pd.DataFrame,
    last_cmc_bin: int = 6,
    alpha_strength_by_rarity: dict[str, float] | None = None,
    eps: float = 1e-6,
):
    alpha_strength_by_rarity = alpha_strength_by_rarity or {}
    cmc_labels = [str(i) for i in range(last_cmc_bin)] + [f"{last_cmc_bin}+"]
    bins = list(range(last_cmc_bin + 1)) + [float("inf")]

    df_clean = df_non_land.copy()
    if "primary_type" in df_clean.columns:
        df_clean = make_and_ensure_non_land(df_clean)
    elif "type" in df_clean.columns:
        df_clean = df_clean[df_clean["type"] != "Land"].copy()

    df_clean["cmc_bin"] = pd.cut(
        df_clean["cmc"],
        bins=bins,
        labels=cmc_labels,
        right=False,
        include_lowest=True,
    )

    rarities = sorted(df_clean["rarity_name"].dropna().unique())
    primaries = sorted(df_clean["primary_type"].dropna().unique())

    # Counts indexed by (rarity, primary) with columns = cmc bins
    counts = (
        df_clean.groupby(["rarity_name", "primary_type", "cmc_bin"], observed=False)
        .size()
        .unstack(fill_value=0)
        .reindex(columns=cmc_labels, fill_value=0)
    ).astype(float)

    # Empirical Bayes prior per primary: global P(cmc_bin | primary)
    base_prior_p_by_primary = {}
    for p in primaries:
        sub = df_clean[df_clean["primary_type"] == p]
        g = (
            sub["cmc_bin"]
            .value_counts(normalize=True)
            .reindex(cmc_labels)
            .fillna(0.0)
            .values
        )
        g = np.clip(g, eps, None)
        g = g / g.sum()
        base_prior_p_by_primary[p] = g

    # Posterior mean per (rarity, primary)
    post = counts.copy()
    for (r, p) in post.index:
        strength = float(alpha_strength_by_rarity.get(r, 40.0))
        alpha = strength * base_prior_p_by_primary[p]
        post.loc[(r, p), :] = post.loc[(r, p), :].values + alpha

    post = post.div(post.sum(axis=1), axis=0)

    # Empirical tail distribution for cmc >= last_cmc_bin (avoids uniform 6..10 bias)
    tail_series = df_clean.loc[df_clean["cmc"] >= last_cmc_bin, "cmc"].dropna().astype(int)
    if len(tail_series) > 0:
        tail_vc = tail_series.value_counts().sort_index()
        tail_cmc_values = tail_vc.index.to_numpy(dtype=int)
        tail_cmc_probs = (tail_vc.values / tail_vc.values.sum()).astype(float)
    else:
        tail_cmc_values = np.array([last_cmc_bin], dtype=int)
        tail_cmc_probs = np.array([1.0], dtype=float)

    return {
        "rarities": rarities,
        "primaries": primaries,
        "cmc_labels": cmc_labels,
        "last_cmc_bin": last_cmc_bin,
        "counts": counts,
        "base_prior_p_by_primary": base_prior_p_by_primary,
        "alpha_strength_by_rarity": dict(alpha_strength_by_rarity),
        "posterior_mean": post,
        "tail_cmc_values": tail_cmc_values,
        "tail_cmc_probs": tail_cmc_probs,
    }

