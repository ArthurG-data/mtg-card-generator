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


def sample_power_toughness_split(
    total_stats: int,
    color: str,
    power_share_config: Optional[dict] = None,
    has_defender: bool = False,
    min_power: int = 0,
    rng: Optional[np.random.Generator] = None,
) -> Tuple[int, int]:
    """
    Sample a realistic integer (power, toughness) split using the size- and
    color-conditioned P-T difference model when available, falling back to the
    legacy power_share sampler otherwise.
    """
    from generation.power_share_sampler import sample_power_share
    from models.stats_model import _resolve_pt_color_group, _stats_bucket

    rng = rng if rng is not None else np.random.default_rng()
    total = max(1, int(round(total_stats)))
    min_p = max(0, int(min_power))
    if total <= min_p:
        total = min_p + 1

    pt_model = power_share_config.get("pt_diff_model") if isinstance(power_share_config, dict) else None
    if pt_model is not None:
        cg = _resolve_pt_color_group(color)
        bucket = _stats_bucket(total)
        pair = pt_model["cell_probs"].get((cg, bucket)) or pt_model["bucket_marginal"].get(bucket)
        if pair is not None:
            diff_vals, diff_probs = pair
            diff_vals = np.asarray(diff_vals, dtype=int)
            diff_probs = np.asarray(diff_probs, dtype=float)

            # Restrict to diffs matching parity of total_stats with valid P >= min_p, T >= 1
            p_cand = (total + diff_vals) // 2
            t_cand = (total - diff_vals) // 2
            valid = ((diff_vals - total) % 2 == 0) & (p_cand >= min_p) & (t_cand >= 1)

            if has_defender:
                # Prefer strong toughness skew for Defender walls, falling back to any P <= T
                def_strict = valid & (p_cand <= max(min_p, int(np.floor(total * 0.35)))) & (p_cand <= t_cand)
                if np.any(def_strict) and diff_probs[def_strict].sum() > 0:
                    valid = def_strict
                else:
                    def_loose = valid & (p_cand <= t_cand)
                    if np.any(def_loose) and diff_probs[def_loose].sum() > 0:
                        valid = def_loose

            if np.any(valid) and diff_probs[valid].sum() > 0:
                p_valid = diff_probs[valid]
                p_valid = p_valid / p_valid.sum()
                chosen_diff = int(rng.choice(diff_vals[valid], p=p_valid))
                power = (total + chosen_diff) // 2
                toughness = total - power
                return int(power), int(toughness)

    # Fallback path (legacy config without pt_diff_model or extreme edge case)
    if power_share_config and color in power_share_config and "sampler" in power_share_config[color]:
        share = float(sample_power_share(color, power_share_config, n=1, rng=rng))
    else:
        share = 0.5
    if has_defender:
        share = min(share * 0.45, 0.35)
    p, t = split_stats_to_power_toughness(total, share)
    if p < min_p:
        p = min_p
        t = max(1, total - p)
    return int(p), int(t)