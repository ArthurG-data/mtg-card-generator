import pandas as pd
import numpy as np

def fit_primary_model(
    df: pd.DataFrame,
    rarity_col: str = "rarity_name",
    primary_col: str = "primary_type",
    alpha_strength: float = 80.0,
    rarity_levels: list[str] | None = None,
    primary_levels: list[str] | None = None,
    allowed_primaries_by_rarity: dict[str, set[str]] | None = None,
    eps: float = 1e-6,
):
    """
    Fits a Bayesian categorical model:
        P(primary_type | rarity) with a Dirichlet prior.

    Returns posterior mean probabilities per rarity (DataFrame),
    plus counts and the prior used.
    """

    # Levels
    if rarity_levels is None:
        rarity_levels = sorted(df[rarity_col].dropna().unique())
    if primary_levels is None:
        primary_levels = sorted(df[primary_col].dropna().unique())

    # Counts: rarity x primary
    counts = (
        df.groupby([rarity_col, primary_col])
          .size()
          .unstack(fill_value=0)
          .reindex(index=rarity_levels, columns=primary_levels, fill_value=0)
    ).astype(float)

    # Empirical Bayes prior from global primary distribution
    global_p = (
        df[primary_col].value_counts(normalize=True)
          .reindex(primary_levels)
          .fillna(0.0)
          .values
    )
    global_p = np.clip(global_p, eps, None)
    global_p = global_p / global_p.sum()

    alpha = alpha_strength * global_p  # shape (P,)

    # Posterior mean: (n + alpha) / sum(n + alpha)
    post = counts + alpha
    post = post.div(post.sum(axis=1), axis=0)

    # Optional: enforce allowed primaries by rarity (hard mask + renorm)
    if allowed_primaries_by_rarity:
        post_masked = post.copy()
        for r in rarity_levels:
            allowed = allowed_primaries_by_rarity.get(r)
            if allowed is None:
                continue
            disallowed_cols = [c for c in primary_levels if c not in allowed]
            post_masked.loc[r, disallowed_cols] = 0.0
            s = post_masked.loc[r].sum()
            if s > 0:
                post_masked.loc[r] = post_masked.loc[r] / s
            else:
                # fallback: if everything got masked, revert to unmasked posterior
                post_masked.loc[r] = post.loc[r]
        post = post_masked

    return {
        "rarities": rarity_levels,
        "primaries": primary_levels,
        "counts": counts,
        "alpha": alpha,            # numpy array aligned to primary_levels
        "posterior_mean": post,    # DataFrame: rarity x primary
    }

def fit_combo_model(
    train_df: pd.DataFrame,
    allowed_combos_by_primary: dict[str, set[str]],
    alpha_strength: float = 50.0,
    max_tags_by_rarity: dict[str, int] | None = None,
):
    rarities = sorted(train_df["rarity_name"].unique())
    primaries = sorted(train_df["primary_type"].unique())

    # Define the combo universe per primary based on allowed combos
    combos_by_primary = {
        p: sorted(allowed_combos_by_primary.get(p, {"none"}))
        for p in primaries
    }

    def _combo_tag_count(combo_key: str) -> int:
        return 0 if combo_key == "none" else combo_key.count("+") + 1

    # Count table: for each (rarity, primary), counts over combos
    combo_post = {}  # primary -> DataFrame (rarity x combos)

    for p in primaries:
        combos = combos_by_primary[p]

        sub = train_df[train_df["primary_type"] == p]
        if sub.empty:
            # If absent in data, fallback to uniform
            post = pd.DataFrame(
                np.full((len(rarities), len(combos)), 1.0 / len(combos)),
                index=rarities,
                columns=combos,
            )
        else:
            # Observed counts per rarity x combo
            counts = (
                sub.groupby(["rarity_name", "combo_key"]).size()
                .unstack(fill_value=0)
                .reindex(index=rarities, columns=combos, fill_value=0)
            ).astype(float)

            # Empirical Bayes prior: global combo distribution within this primary
            global_p = sub["combo_key"].value_counts(normalize=True).reindex(combos).fillna(0.0).values
            # Avoid zero-prob prior entries (keeps posterior well-behaved)
            global_p = np.clip(global_p, 1e-6, None)
            global_p = global_p / global_p.sum()

            alpha = alpha_strength * global_p  # Dirichlet prior params for combos

            # Posterior mean per rarity row
            post = counts + alpha
            post = post.div(post.sum(axis=1), axis=0)

        if max_tags_by_rarity:
            for r in rarities:
                cap = max_tags_by_rarity.get(r)
                if cap is None:
                    continue
                disallowed = [c for c in combos if _combo_tag_count(c) > cap]
                if disallowed:
                    row_before = post.loc[r].copy()
                    post.loc[r, disallowed] = 0.0
                    s = post.loc[r].sum()
                    if s > 0:
                        post.loc[r] = post.loc[r] / s
                    else:
                        post.loc[r] = row_before

        combo_post[p] = post

    return {
        "rarities": rarities,
        "primaries": primaries,
        "combos_by_primary": combos_by_primary,
        "combo_post": combo_post,
    }