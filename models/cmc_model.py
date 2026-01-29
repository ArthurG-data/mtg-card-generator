import pandas as pd
import numpy as np

def fit_cmc_model_by_rarity_primary(
    df_non_land: pd.DataFrame,
    last_cmc_bin: int = 6,
    alpha_strength_by_rarity: dict[str, float] | None = None,
    eps: float = 1e-6
):
    rarities = sorted(df_non_land["rarity_name"].unique())
    primaries = sorted(df_non_land["primary_type"].unique())
    cmc_labels = [str(i) for i in range(last_cmc_bin)] + [f"{last_cmc_bin}+"]

    bins = list(range(last_cmc_bin+1)) + [float('inf')]

    df_non_land = df_non_land.copy()
    df_non_land['cmc_bin'] = pd.cut(df_non_land['cmc'], bins=bins, labels=cmc_labels, right=False)
    
    #ensure lands are excluded
    df_non_land = df_non_land[(df_non_land['type'] != 'Land')&('Land' not in df_non_land["type_tags"])]
    # counts indexed by (rarity, primary) with columns = cmc bins
    counts = (
        df_non_land
        .groupby(["rarity_name", "primary_type", "cmc_bin"])
        .size()
        .unstack(fill_value=0)
        .reindex(columns=cmc_labels, fill_value=0)
    ).astype(float)

    # Empirical Bayes prior per primary: global P(cmc_bin | primary)
    base_prior_p_by_primary = {}
    for p in primaries:
        sub = df_non_land[df_non_land["primary_type"] == p]
        g = (
            sub["cmc_bin"]
            .value_counts(normalize=True)
            .reindex(cmc_labels)
            .fillna(0.0)
            .values
        )
        g = np.clip(g, eps, None)
        g = g / g.sum()
        base_prior_p_by_primary[p] = g  # probabilities

    # Posterior mean per (rarity, primary)
    post = counts.copy()
    for (r, p) in post.index:
        strength = float(alpha_strength_by_rarity.get(r, 40.0))  # fallback if rarity missing
        alpha = strength * base_prior_p_by_primary[p]            # Dirichlet alpha vector
        post.loc[(r, p), :] = post.loc[(r, p), :].values + alpha

    post = post.div(post.sum(axis=1), axis=0)

    return {
        "rarities": rarities,
        "primaries": primaries,
        "cmc_labels": cmc_labels,
        "counts": counts,
        "base_prior_p_by_primary": base_prior_p_by_primary,  # probabilities
        "alpha_strength_by_rarity": alpha_strength_by_rarity,
        "posterior_mean": post,  # MultiIndex: (rarity, primary) x cmc_bins
    }
