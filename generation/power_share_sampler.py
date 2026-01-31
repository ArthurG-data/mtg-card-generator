import numpy as np
def sample_power_share(color: str, power_share_config: dict, n: int = 1) -> float | np.ndarray:
    """
    Sample power share ratio(s) for a given color.
    
    Args:
        color: Color symbol ('W', 'U', 'B', 'R', 'G')
        power_share_config: Fitted power share configuration from fit_power_share_models()
        n: Number of samples to generate (default: 1)
    
    Returns:
        Single float if n=1, otherwise numpy array of samples
    """
    if color not in power_share_config:
        raise ValueError(f"Color '{color}' not found in power share configuration. "
                        f"Available colors: {list(power_share_config.keys())}")
    
    sampler = power_share_config[color]["sampler"]
    
    if n == 1:
        return sampler()
    else:
        return np.array([sampler() for _ in range(n)], dtype=float)