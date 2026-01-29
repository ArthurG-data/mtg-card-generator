import numpy as np
import pandas as pd
from typing import Dict

def fit_stats_model(df: pd.DataFrame,
                   alpha_strength: float = 10.0) -> Dict:
    """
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