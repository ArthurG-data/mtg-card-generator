import numpy as np
import pandas as pd
from typing import Dict

def fit_stats_model(df: pd.DataFrame,
                   alpha_strength: float = 10.0) -> Dict:
    """
    deprecated 
    Use fit_stats_model_enhanced instead.           
    Fit a statistical model for Power+Toughness distribution by rarity and CMC.
    
    Args:
        df: DataFrame with creature data including 'Stats', 'rarity_name', 'cmc_bin'
        last_cmc_bin: Maximum CMC bin (6+ gets grouped)
        alpha_strength: Dirichlet smoothing strength
        
    Returns:
        Dictionary containing the fitted model components
    """
    
    # Setup levels and bins
    rarity_order = ['common', 'uncommon', 'rare', 'mythic']
    rarity_levels = [r for r in rarity_order if r in df['rarity_name'].unique()]
    cmc_levels = sorted(df['cmc_bin'].unique())
    stats_levels = sorted(df['Stats'].unique())
    
    R = len(rarity_levels)
    K = len(cmc_levels)
    Z = len(stats_levels)
    
    # Build count matrix: counts[rarity, cmc_bin, stats_value]
    counts_stat = np.zeros((R, K, Z), dtype=int)
    
    for (rarity_id, cmc_bin), group in df.groupby(['rarity_name', 'cmc_bin']):
        if rarity_id in rarity_levels:
            rarity_idx = rarity_levels.index(rarity_id)
            cmc_idx = cmc_levels.index(cmc_bin)
            
            value_counts = group['Stats'].value_counts()
            for stat_val, count in value_counts.items():
                if stat_val in stats_levels:
                    z_idx = stats_levels.index(stat_val)
                    counts_stat[rarity_idx, cmc_idx, z_idx] += int(count)
    
    # Convert to probabilities with Dirichlet smoothing
    counts = counts_stat.astype(float)
    row_sums = counts.sum(axis=2, keepdims=True)
    
    # Add Dirichlet prior (uniform)
    alpha = alpha_strength / Z
    counts_smoothed = counts + alpha
    row_sums_smoothed = counts_smoothed.sum(axis=2, keepdims=True)
    prob_stats = counts_smoothed / row_sums_smoothed
    
    # Calculate baseline (median) stats for each (rarity, cmc) combination
    stats_vals = np.array(stats_levels)
    cdf = np.cumsum(prob_stats, axis=2)
    median_idx = (cdf >= 0.5).argmax(axis=2)
    baseline_stats = stats_vals[median_idx]
    
    # Build cost distribution model
    min_stat, max_stat = int(stats_vals.min()), int(stats_vals.max())
    max_abs_cost = max(abs(baseline_stats.max() - min_stat), 
                      abs(baseline_stats.min() - max_stat)) + 10
    cost_levels = np.arange(-max_abs_cost, max_abs_cost + 1)
    C = len(cost_levels)
    
    # Convert stats probabilities to cost probabilities
    prob_cost = np.zeros((R, K, C), dtype=float)
    
    for r in range(R):
        for k in range(K):
            if row_sums_smoothed[r, k, 0] == 0:
                continue
                
            baseline = baseline_stats[r, k]
            
            # Map each stat value to its cost relative to baseline
            for z, stat_val in enumerate(stats_vals):
                cost = int(stat_val - baseline)  # Positive = above baseline
                cost_idx = np.where(cost_levels == cost)[0]
                if len(cost_idx) > 0:
                    prob_cost[r, k, cost_idx[0]] += prob_stats[r, k, z]
    
    # Calculate summary statistics
    expected_cost = (prob_cost * cost_levels[None, None, :]).sum(axis=2)
    p_above_baseline = prob_cost[:, :, cost_levels > 0].sum(axis=2)
    p_below_baseline = prob_cost[:, :, cost_levels < 0].sum(axis=2)
    
    return {
        'rarity_levels': rarity_levels,
        'cmc_levels': cmc_levels,
        'stats_levels': stats_levels,
        'cost_levels': cost_levels,
        'counts_raw': counts_stat,
        'prob_stats': prob_stats,
        'prob_cost': prob_cost,
        'baseline_stats': baseline_stats,
        'expected_cost': expected_cost,
        'p_above_baseline': p_above_baseline,
        'p_below_baseline': p_below_baseline,
        'alpha_strength': alpha_strength
    }

def fit_stats_model_enhanced(df
                    ,save_model: bool = False
                    , file_path: str ="models/saved/stat_model_enhanced.pkl"
                   , print_summary=False):
    import statsmodels.formula.api as smf
    from datetime import datetime

    # Define the formula for the regression model
    formula_stats = """
stats ~ 
       0
       + colored_pips
       + generic_mana
       + W + U + B + R + G
"""
    # Fit the model with regularization (Ridge regression)
    model = smf.ols(formula=formula_stats, data=df).fit()
    model_wrapper = {
            'model': model,  # The actual regression results
            '_metadata': {
                'model_type': 'stat_model',
                'version': '1.0.0',
                'created_at': datetime.now().isoformat(),
                'formula': formula_stats
            }
        }

    if print_summary:
        print(model.summary())
    if save_model:
        from models.model_utils import save_model_to_disk

        save_model_to_disk(model_wrapper
                           ,model_type="stat_model_enhanced"
                           , version="1.0.0"
                           , training_df=df.copy()
                           ,file_path=file_path)
    return model_wrapper

def fit_power_share_models(df: pd.DataFrame) -> dict:
    """
    Fit power share distribution models for each color from training data.
    
    Args:
        df: DataFrame with columns ['power', 'stats', 'color_identities']
            where color_identities contains color symbols like ['W'], ['U'], etc.
    
    Returns:
        Dictionary with power share models and samplers for each color
    """
    from scipy.stats import beta
    import numpy as np
    
    # Calculate power share and extract color
    df_prep = df.copy()
    df_prep["power_share"] = df_prep["power"] / df_prep["stats"]
    df_prep["color"] = df_prep["color_identities"].str[0]
    
    # Get statistics per color
    color_stats = (
        df_prep.groupby("color")["power_share"]
        .agg(["mean", "median", "std", "min", "max"])
    )
    
    print("Power Share Statistics by Color:")
    print(color_stats)
    print()
    
    # Helper functions (defined locally to avoid dependencies)
    def beta_alpha_beta_from_mean_std(m, s, eps=1e-9):
        m = float(np.clip(m, eps, 1 - eps))
        v = float(s) ** 2
        max_v = m * (1 - m) - eps
        v = min(v, max_v)
        k = (m * (1 - m) / v) - 1.0
        a = m * k
        b = (1 - m) * k
        return a, b

    def scaled_beta_alpha_beta_from_mean_std(mean, std, min_, max_, eps=1e-9):
        min_ = float(min_)
        max_ = float(max_)
        width = max_ - min_
        if width <= 0:
            raise ValueError("max_ must be > min_")
        mu_u = (mean - min_) / width
        std_u = std / width
        a, b = beta_alpha_beta_from_mean_std(mu_u, std_u, eps=eps)
        return a, b

    def white_inverse_exponential_sampler(min_, max_, lam):
        width = max_ - min_
        u = np.random.rand()
        x = -np.log(1 - u * (1 - np.exp(-lam * width))) / lam
        return max_ - x

    def mean_trunc_exp(lam, width):
        return (1/lam) - (width / (np.exp(lam*width) - 1))

    def solve_lambda_from_mean(mean, min_, max_):
        from scipy.optimize import brentq
        width = max_ - min_
        d_mean = max_ - mean
        return brentq(
            lambda lam: mean_trunc_exp(lam, width) - d_mean,
            1e-3, 100
        )
    
    def beta_params_from_mode_kappa(mode_u: float, kappa: float):
        if not (0 < mode_u < 1):
            raise ValueError("mode_u must be in (0,1)")
        if kappa <= 2:
            raise ValueError("kappa must be > 2")
        a = 1 + mode_u * (kappa - 2)
        b = 1 + (1 - mode_u) * (kappa - 2)
        return a, b

    def scaled_beta_rvs(a_shape, b_shape, lo, hi, size=None):
        return lo + (hi - lo) * beta.rvs(a_shape, b_shape, size=size)

    def make_black_three_peak_sampler(
        lo, hi, mode_x, peak_lo_x=None, peak_hi_x=None,
        kappa_center=14, kappa_edges=8,
        w_lo=0.12, w_center=0.76, w_hi=0.12
    ):
        width = hi - lo
        if width <= 0:
            raise ValueError("hi must be > lo")

        if peak_lo_x is None:
            peak_lo_x = lo + 0.08 * width
        if peak_hi_x is None:
            peak_hi_x = hi - 0.08 * width

        mode_center_u = (mode_x - lo) / width
        mode_lo_u = (peak_lo_x - lo) / width
        mode_hi_u = (peak_hi_x - lo) / width

        eps = 1e-4
        mode_center_u = float(np.clip(mode_center_u, eps, 1-eps))
        mode_lo_u = float(np.clip(mode_lo_u, eps, 1-eps))
        mode_hi_u = float(np.clip(mode_hi_u, eps, 1-eps))

        a_c, b_c = beta_params_from_mode_kappa(mode_center_u, kappa_center)
        a_l, b_l = beta_params_from_mode_kappa(mode_lo_u, kappa_edges)
        a_r, b_r = beta_params_from_mode_kappa(mode_hi_u, kappa_edges)

        weights = np.array([w_lo, w_center, w_hi], dtype=float)
        weights = weights / weights.sum()

        def sampler():
            r = np.random.rand()
            if r < weights[0]:
                return scaled_beta_rvs(a_l, b_l, lo, hi)
            elif r < weights[0] + weights[1]:
                return scaled_beta_rvs(a_c, b_c, lo, hi)
            else:
                return scaled_beta_rvs(a_r, b_r, lo, hi)

        meta = {
            "lo": lo, "hi": hi,
            "modes_x": {"left": peak_lo_x, "center": mode_x, "right": peak_hi_x},
            "kappas": {"left/right": kappa_edges, "center": kappa_center},
            "weights": {"left": float(weights[0]), "center": float(weights[1]), "right": float(weights[2])},
            "shapes": {"left": (a_l, b_l), "center": (a_c, b_c), "right": (a_r, b_r)}
        }
        return sampler, meta
    
    # Build configuration for each color
    power_share_config = {}
    
    # Blue (U): Uniform distribution
    if "U" in color_stats.index:
        stats_U = color_stats.loc["U"]
        power_share_config["U"] = {
            "type": "uniform",
            "min": float(stats_U["min"]),
            "max": float(stats_U["max"]),
            "mean": float(stats_U["mean"]),
            "median": float(stats_U["median"]),
            "std": float(stats_U["std"]),
            "sampler": lambda min_=stats_U["min"], max_=stats_U["max"]: np.random.uniform(min_, max_)
        }
    
    # White (W): Inverse exponential (skewed high)
    if "W" in color_stats.index:
        stats_W = color_stats.loc["W"]
        lambda_W = solve_lambda_from_mean(stats_W["mean"], stats_W["min"], stats_W["max"])
        power_share_config["W"] = {
            "type": "inverse_exponential",
            "min": float(stats_W["min"]),
            "max": float(stats_W["max"]),
            "mean": float(stats_W["mean"]),
            "median": float(stats_W["median"]),
            "std": float(stats_W["std"]),
            "lambda": float(lambda_W),
            "sampler": lambda min_=stats_W["min"], max_=stats_W["max"], lam=lambda_W: 
                white_inverse_exponential_sampler(min_, max_, lam)
        }
    
    # Black (B): Three-peak beta mixture (symmetric around median)
    if "B" in color_stats.index:
        stats_B = color_stats.loc["B"]
        sampler_B, meta_B = make_black_three_peak_sampler(
            lo=stats_B["min"],
            hi=stats_B["max"],
            mode_x=stats_B["median"],
            peak_lo_x=stats_B["min"] + 0.06 * (stats_B["max"] - stats_B["min"]),
            peak_hi_x=stats_B["max"] - 0.06 * (stats_B["max"] - stats_B["min"]),
            kappa_center=16,
            kappa_edges=16,
            w_lo=0.20, w_center=0.65, w_hi=0.15
        )
        power_share_config["B"] = {
            "type": "three_peak_beta",
            "min": float(stats_B["min"]),
            "max": float(stats_B["max"]),
            "mean": float(stats_B["mean"]),
            "median": float(stats_B["median"]),
            "std": float(stats_B["std"]),
            "meta": meta_B,
            "sampler": sampler_B
        }
    
    # Green (G): Tight beta distribution (concentrated around mean)
    if "G" in color_stats.index:
        stats_G = color_stats.loc["G"]
        alpha_G, beta_G = scaled_beta_alpha_beta_from_mean_std(
            stats_G["mean"], stats_G["std"], stats_G["min"], stats_G["max"]
        )
        power_share_config["G"] = {
            "type": "scaled_beta_tight",
            "min": float(stats_G["min"]),
            "max": float(stats_G["max"]),
            "mean": float(stats_G["mean"]),
            "median": float(stats_G["median"]),
            "std": float(stats_G["std"]),
            "alpha": float(alpha_G),
            "beta": float(beta_G),
            "sampler": lambda min_=stats_G["min"], max_=stats_G["max"], a=alpha_G, b=beta_G:
                min_ + (max_ - min_) * beta.rvs(a, b)
        }
    
    # Red (R): Uniform distribution (wide range)
    if "R" in color_stats.index:
        stats_R = color_stats.loc["R"]
        power_share_config["R"] = {
            "type": "uniform",
            "min": float(stats_R["min"]),
            "max": float(stats_R["max"]),
            "mean": float(stats_R["mean"]),
            "median": float(stats_R["median"]),
            "std": float(stats_R["std"]),
            "sampler": lambda min_=stats_R["min"], max_=stats_R["max"]: np.random.uniform(min_, max_)
        }
    
    print(f"✓ Power share models fitted for {len(power_share_config)} colors: {list(power_share_config.keys())}")
    
    return power_share_config
