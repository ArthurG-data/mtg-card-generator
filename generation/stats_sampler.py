from typing import Dict, Optional, Tuple
import numpy as np


def _resolve_cmc_bin_index(cmc_levels: list[str], cmc_bin: str) -> int:
    """Resolve a cmc_bin string (or integer) to an index in stats_model['cmc_levels']."""
    cmc_str = str(cmc_bin)
    if cmc_str in cmc_levels:
        return cmc_levels.index(cmc_str)

    # Map numeric value to matching or closest bin (e.g. '0' -> '1', '8' -> '7+')
    try:
        val = int(cmc_str.replace("+", ""))
    except ValueError as exc:
        raise ValueError(f"Unknown cmc_bin '{cmc_bin}'. Available: {cmc_levels}") from exc

    parsed = [(int(str(lbl).replace("+", "")), "+" in str(lbl), idx) for idx, lbl in enumerate(cmc_levels)]
    for bin_val, is_plus, idx in parsed:
        if is_plus and val >= bin_val:
            return idx
    # Otherwise pick the closest numeric bin
    closest = min(parsed, key=lambda item: abs(item[0] - val))
    return closest[2]


def get_baseline_stats(stats_model: Dict, rarity: str, cmc_bin: str) -> int:
    """Return the deterministic baseline (median P+T) for a (rarity, cmc_bin) cell."""
    rarity_lower = str(rarity).lower()
    if rarity_lower not in stats_model["rarity_levels"]:
        raise ValueError(
            f"Unknown rarity '{rarity}'. Available: {stats_model['rarity_levels']}"
        )
    r_idx = stats_model["rarity_levels"].index(rarity_lower)
    k_idx = _resolve_cmc_bin_index(stats_model["cmc_levels"], cmc_bin)
    return int(stats_model["baseline_stats"][r_idx, k_idx])


def sample_stats_from_model(
    stats_model: Dict,
    rarity: str,
    cmc_bin: str,
    n_samples: int = 1,
    rng: Optional[np.random.Generator] = None,
) -> np.ndarray:
    """
    Sample stat values (Power + Toughness) from the fitted stats model.

    Raises ValueError for unknown rarities instead of silently substituting Common CMC 1.
    """
    if rng is None:
        rng = np.random.default_rng()

    rarity_lower = str(rarity).lower()
    if rarity_lower not in stats_model["rarity_levels"]:
        raise ValueError(
            f"Unknown rarity '{rarity}'. Available: {stats_model['rarity_levels']}"
        )

    r_idx = stats_model["rarity_levels"].index(rarity_lower)
    k_idx = _resolve_cmc_bin_index(stats_model["cmc_levels"], cmc_bin)

    cost_probs = np.asarray(stats_model["prob_cost"][r_idx, k_idx, :], dtype=float)
    baseline = stats_model["baseline_stats"][r_idx, k_idx]
    if cost_probs.sum() <= 0:
        return np.full(n_samples, baseline, dtype=int)

    cost_probs = cost_probs / cost_probs.sum()
    cost_samples = rng.choice(stats_model["cost_levels"], size=n_samples, p=cost_probs)

    stat_samples = baseline + cost_samples
    stat_samples = np.maximum(stat_samples, 1).astype(int)
    return stat_samples


def split_stats_to_power_toughness(total_stats: int, power_share: float) -> Tuple[int, int]:
    """
    Convert a total stat budget (P+T) and a power_share ratio in [0, 1] into valid
    integer MTG creature (power, toughness) with toughness >= 1 and power >= 0.
    """
    total = max(1, int(round(total_stats)))
    share = float(np.clip(power_share, 0.0, 1.0))
    power = int(round(total * share))
    power = max(0, min(power, total - 1))
    toughness = total - power
    return power, toughness