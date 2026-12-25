import inspect
from typing import Optional
import numpy as np


def sample_power_share(
    color: str,
    power_share_config: dict,
    n: int = 1,
    rng: Optional[np.random.Generator] = None,
) -> float | np.ndarray:
    """
    Sample power share ratio(s) for a given color.

    Args:
        color: Color symbol ('W', 'U', 'B', 'R', 'G')
        power_share_config: Fitted power share configuration from fit_power_share_models()
        n: Number of samples to generate (default: 1)
        rng: Optional numpy Generator for reproducible sampling
    """
    if color not in power_share_config:
        raise ValueError(
            f"Color '{color}' not found in power share configuration. "
            f"Available colors: {list(power_share_config.keys())}"
        )

    sampler = power_share_config[color]["sampler"]
    accepts_rng = "rng" in inspect.signature(sampler).parameters
    rng = rng if rng is not None else np.random.default_rng()

    def _draw() -> float:
        return float(sampler(rng=rng)) if accepts_rng else float(sampler())

    if n == 1:
        return _draw()
    return np.array([_draw() for _ in range(n)], dtype=float)