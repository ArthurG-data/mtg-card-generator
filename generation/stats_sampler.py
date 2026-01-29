import numpy as np
import pandas as pd
from typing import Dict, Tuple, Optional

def sample_stats_from_model(stats_model: Dict, 
                           rarity: str, 
                           cmc_bin: str, 
                           n_samples: int = 1,
                           rng: Optional[np.random.Generator] = None) -> np.ndarray:
    """
    Sample stat values from the fitted model.
    
    Args:
        stats_model: Fitted stats model from fit_stats_model()
        rarity: Rarity level ('common', 'uncommon', 'rare', 'mythic')
        cmc_bin: CMC bin ('0', '1', '2', ..., '6+')
        n_samples: Number of samples to generate
        rng: Random number generator
        
    Returns:
        Array of sampled stat values (Power + Toughness)
    """
    if rng is None:
        rng = np.random.default_rng()
    
    try:
        r_idx = stats_model['rarity_levels'].index(rarity)
        k_idx = stats_model['cmc_levels'].index(cmc_bin)
    except ValueError:
        # Fallback to baseline if rarity/cmc not found
        baseline = stats_model['baseline_stats'][0, 0]  # Common, CMC 1
        return np.full(n_samples, baseline)
    
    # Sample from cost distribution
    cost_probs = stats_model['prob_cost'][r_idx, k_idx, :]
    if cost_probs.sum() == 0:
        # Fallback to baseline if no data
        baseline = stats_model['baseline_stats'][r_idx, k_idx]
        return np.full(n_samples, baseline)
    
    cost_probs = cost_probs / cost_probs.sum()  # Normalize
    cost_samples = rng.choice(stats_model['cost_levels'], 
                             size=n_samples, 
                             p=cost_probs)
    
    # Convert costs back to stat values
    baseline = stats_model['baseline_stats'][r_idx, k_idx]
    stat_samples = baseline + cost_samples
    
    # Ensure non-negative stats
    stat_samples = np.maximum(stat_samples, 0)
    
    return stat_samples