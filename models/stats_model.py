from dataclasses import dataclass
from typing import Dict, Optional
import numpy as np
import pandas as pd


@dataclass
class PowerShareSampler:
    """Picklable, RNG-aware sampler for color power-share ratios."""

    dist_type: str
    params: dict

    def __call__(self, rng: Optional[np.random.Generator] = None) -> float:
        rng = rng if rng is not None else np.random.default_rng()
        lo = float(self.params["min"])
        hi = float(self.params["max"])
        if hi <= lo:
            return lo

        if self.dist_type == "uniform":
            return float(rng.uniform(lo, hi))
        if self.dist_type == "inverse_exponential":
            lam = float(self.params["lambda"])
            width = hi - lo
            u = float(rng.random())
            x = -np.log(1.0 - u * (1.0 - np.exp(-lam * width))) / lam
            return float(np.clip(hi - x, lo, hi))
        if self.dist_type == "scaled_beta_tight":
            a = float(self.params["alpha"])
            b = float(self.params["beta"])
            return float(lo + (hi - lo) * rng.beta(a, b))
        if self.dist_type == "three_peak_beta":
            meta = self.params["meta"]
            weights = meta["weights"]
            shapes = meta["shapes"]
            r = float(rng.random())
            if r < weights["left"]:
                a, b = shapes["left"]
            elif r < weights["left"] + weights["center"]:
                a, b = shapes["center"]
            else:
                a, b = shapes["right"]
            return float(lo + (hi - lo) * rng.beta(a, b))
        raise ValueError(f"Unknown power share distribution type: {self.dist_type}")


def fit_stats_model(
    df: pd.DataFrame,
    alpha_strength: float = 10.0,
    eps: float = 1e-6,
) -> Dict:
    """
    Fit a statistical model for Power+Toughness distribution by rarity and CMC
    using an Empirical Bayes CMC-marginal Dirichlet prior (shrinking sparse
    (rarity, cmc) cells toward the same-CMC distribution across all rarities
    instead of a flat uniform prior over all 0..30 stat values).
    """
    stats_col = "Stats" if "Stats" in df.columns else "stats"
    rarity_order = ["common", "uncommon", "rare", "mythic"]
    rarity_levels = [r for r in rarity_order if r in df["rarity_name"].unique()]
    cmc_levels = sorted(df["cmc_bin"].unique(), key=lambda x: (int(str(x).replace("+", "")), "+" in str(x)))
    stats_levels = sorted(df[stats_col].dropna().astype(int).unique().tolist())

    R = len(rarity_levels)
    K = len(cmc_levels)
    Z = len(stats_levels)

    # Build count matrix: counts[rarity, cmc_bin, stats_value]
    counts_stat = np.zeros((R, K, Z), dtype=int)

    for (rarity_id, cmc_bin), group in df.groupby(["rarity_name", "cmc_bin"], observed=False):
        if rarity_id in rarity_levels and cmc_bin in cmc_levels:
            rarity_idx = rarity_levels.index(rarity_id)
            cmc_idx = cmc_levels.index(cmc_bin)

            value_counts = group[stats_col].dropna().astype(int).value_counts()
            for stat_val, count in value_counts.items():
                if stat_val in stats_levels:
                    z_idx = stats_levels.index(stat_val)
                    counts_stat[rarity_idx, cmc_idx, z_idx] += int(count)

    # Empirical Bayes prior per CMC bin: P(Stats | cmc_bin) across all rarities
    counts = counts_stat.astype(float)
    cmc_totals = counts.sum(axis=0)  # shape (K, Z)
    global_stats = counts.sum(axis=(0, 1))
    global_prior = (global_stats + eps) / (global_stats.sum() + eps * Z)

    prior_by_cmc = np.zeros((K, Z), dtype=float)
    for k in range(K):
        row_sum = cmc_totals[k].sum()
        if row_sum > 0:
            p = cmc_totals[k] / row_sum
            p = np.clip(p, eps, None)
            prior_by_cmc[k] = p / p.sum()
        else:
            prior_by_cmc[k] = global_prior

    # Posterior mean: (n_{r,k,z} + alpha_strength * prior_{k,z}) / sum_z(...)
    counts_smoothed = counts + alpha_strength * prior_by_cmc[None, :, :]
    row_sums_smoothed = counts_smoothed.sum(axis=2, keepdims=True)
    prob_stats = counts_smoothed / row_sums_smoothed

    # Calculate baseline (median) stats for each (rarity, cmc) combination
    stats_vals = np.array(stats_levels)
    cdf = np.cumsum(prob_stats, axis=2)
    median_idx = (cdf >= 0.5).argmax(axis=2)
    baseline_stats = stats_vals[median_idx]

    # Build cost distribution model relative to baseline
    min_stat, max_stat = int(stats_vals.min()), int(stats_vals.max())
    max_abs_cost = max(abs(int(baseline_stats.max()) - min_stat), abs(int(baseline_stats.min()) - max_stat)) + 10
    cost_levels = np.arange(-max_abs_cost, max_abs_cost + 1)
    C = len(cost_levels)

    prob_cost = np.zeros((R, K, C), dtype=float)
    for r in range(R):
        for k in range(K):
            if row_sums_smoothed[r, k, 0] == 0:
                continue
            baseline = baseline_stats[r, k]
            for z, stat_val in enumerate(stats_vals):
                cost = int(stat_val - baseline)
                cost_idx = np.where(cost_levels == cost)[0]
                if len(cost_idx) > 0:
                    prob_cost[r, k, cost_idx[0]] += prob_stats[r, k, z]

    expected_cost = (prob_cost * cost_levels[None, None, :]).sum(axis=2)
    p_above_baseline = prob_cost[:, :, cost_levels > 0].sum(axis=2)
    p_below_baseline = prob_cost[:, :, cost_levels < 0].sum(axis=2)

    return {
        "rarity_levels": rarity_levels,
        "cmc_levels": cmc_levels,
        "stats_levels": stats_levels,
        "cost_levels": cost_levels,
        "counts_raw": counts_stat,
        "prob_stats": prob_stats,
        "prob_cost": prob_cost,
        "baseline_stats": baseline_stats,
        "expected_cost": expected_cost,
        "p_above_baseline": p_above_baseline,
        "p_below_baseline": p_below_baseline,
        "alpha_strength": alpha_strength,
    }


def fit_stats_model_enhanced(
    df: pd.DataFrame,
    save_model: bool = False,
    file_path: str = "models/saved/stat_model_enhanced.pkl",
    print_summary: bool = False,
):
    from datetime import datetime
    import statsmodels.formula.api as smf

    # Include an intercept so R^2 is properly centered (plain OLS on mana components)
    formula_stats = """
stats ~
       colored_pips
       + generic_mana
       + W + U + B + R + G
"""
    model = smf.ols(formula=formula_stats, data=df).fit()
    model_wrapper = {
        "model": model,
        "_metadata": {
            "model_type": "stat_model_enhanced",
            "version": "1.0.0",
            "created_at": datetime.now().isoformat(),
            "formula": formula_stats.strip(),
        },
    }

    if print_summary:
        print(model.summary())
    if save_model:
        from models.model_utils import save_model_to_disk

        save_model_to_disk(
            model_wrapper,
            model_type="stat_model_enhanced",
            version="1.0.0",
            training_df=df.copy(),
            file_path=file_path,
        )
    return model_wrapper


def _stats_bucket(total_stats: int) -> str:
    """Group total P+T stats into calibration buckets so P-T spread tracks creature size."""
    s = int(total_stats)
    if s <= 2:
        return "1-2"
    if s <= 4:
        return "3-4"
    if s <= 6:
        return "5-6"
    if s <= 9:
        return "7-9"
    return "10+"


def _resolve_pt_color_group(row_color_val) -> str:
    """Map mana_cost, color_identities, or color string to one of W/U/B/R/G/C/M."""
    from models.color_model import extract_color_identity_list

    if isinstance(row_color_val, (list, tuple)):
        cs = [c for c in row_color_val if c in {"W", "U", "B", "R", "G"}]
    elif isinstance(row_color_val, str):
        s = row_color_val.strip()
        if "{" in s:
            cs = extract_color_identity_list(s)
        elif s == "C" or not s:
            cs = []
        else:
            cs = [c for c in ["W", "U", "B", "R", "G"] if c in s]
    else:
        cs = []

    if len(cs) == 0:
        return "C"
    if len(cs) == 1:
        return cs[0]
    return "M"


def fit_pt_diff_model(
    df: pd.DataFrame,
    alpha_color: float = 15.0,
) -> dict:
    """
    Fit an Empirical-Bayes size- and color-conditioned P-T difference model on
    all creatures so P/T spread naturally stays realistic across every CMC and color.
    """
    stats_col = "Stats" if "Stats" in df.columns else "stats"
    prep = df.copy()
    prep = prep.dropna(subset=["power", "toughness"]).copy()
    prep["power"] = prep["power"].astype(int)
    prep["toughness"] = prep["toughness"].astype(int)
    if stats_col not in prep.columns:
        prep[stats_col] = prep["power"] + prep["toughness"]
    prep = prep[prep[stats_col] > 0].copy()

    prep["_diff"] = prep["power"] - prep["toughness"]
    prep["_bucket"] = prep[stats_col].apply(_stats_bucket)

    if "mana_cost" in prep.columns:
        prep["_cgroup"] = prep["mana_cost"].apply(_resolve_pt_color_group)
    elif "color_identities" in prep.columns:
        prep["_cgroup"] = prep["color_identities"].apply(_resolve_pt_color_group)
    elif "color" in prep.columns:
        prep["_cgroup"] = prep["color"].apply(_resolve_pt_color_group)
    else:
        prep["_cgroup"] = "C"

    buckets = ["1-2", "3-4", "5-6", "7-9", "10+"]
    color_groups = ["W", "U", "B", "R", "G", "C", "M"]

    # Build empirical diff distributions per bucket, then shrink each color_group toward its bucket marginal
    bucket_marginal: dict[str, tuple[np.ndarray, np.ndarray]] = {}
    cell_probs: dict[tuple[str, str], tuple[np.ndarray, np.ndarray]] = {}

    global_vc = prep["_diff"].value_counts().sort_index()
    global_vals = global_vc.index.to_numpy(dtype=int)
    global_p = global_vc.to_numpy(dtype=float)
    global_p = global_p / global_p.sum() if global_p.sum() > 0 else np.array([1.0])

    for b in buckets:
        b_sub = prep[prep["_bucket"] == b]
        if len(b_sub) == 0:
            bucket_marginal[b] = (global_vals.copy(), global_p.copy())
            continue
        vc = b_sub["_diff"].value_counts().sort_index()
        b_vals = vc.index.to_numpy(dtype=int)
        b_counts = vc.to_numpy(dtype=float)
        b_prior = b_counts / b_counts.sum()
        bucket_marginal[b] = (b_vals, b_prior)

        val_to_idx = {int(v): i for i, v in enumerate(b_vals)}
        for cg in color_groups:
            cg_sub = b_sub[b_sub["_cgroup"] == cg]
            cnt = np.zeros(len(b_vals), dtype=float)
            for d_val, c_num in cg_sub["_diff"].value_counts().items():
                if int(d_val) in val_to_idx:
                    cnt[val_to_idx[int(d_val)]] = float(c_num)
            post = (cnt + alpha_color * b_prior) / (cnt.sum() + alpha_color)
            post = post / post.sum()
            cell_probs[(cg, b)] = (b_vals.copy(), post)

    return {
        "buckets": buckets,
        "color_groups": color_groups,
        "bucket_marginal": bucket_marginal,
        "cell_probs": cell_probs,
        "n_samples": len(prep),
        "alpha_color": alpha_color,
    }


def fit_power_share_models(df: pd.DataFrame) -> dict:
    """
    Fit picklable, RNG-aware power share distribution models for each color plus
    a size- and color-aware P-T difference model (pt_diff_model) fitted on the
    full creature dataset.

    Args:
        df: DataFrame with creature stats ['power', 'toughness' (optional),
            'stats'/'Stats', and 'mana_cost'/'color'/'color_identities']
    """
    from scipy.optimize import brentq

    stats_col = "stats" if "stats" in df.columns else "Stats"
    df_prep = df.copy()
    if stats_col not in df_prep.columns and {"power", "toughness"}.issubset(df_prep.columns):
        df_prep[stats_col] = df_prep["power"] + df_prep["toughness"]
    df_prep = df_prep[df_prep[stats_col] > 0].copy()
    df_prep["power_share"] = df_prep["power"] / df_prep[stats_col]

    if "color" not in df_prep.columns:
        if "mana_cost" in df_prep.columns:
            df_prep["color"] = df_prep["mana_cost"].apply(_resolve_pt_color_group)
        elif "color_identities" in df_prep.columns:
            df_prep["color"] = df_prep["color_identities"].apply(
                lambda c: c[0] if isinstance(c, (list, tuple)) and len(c) > 0 else (c if isinstance(c, str) and c else None)
            )
        else:
            df_prep["color"] = "C"
    df_prep = df_prep.dropna(subset=["color", "power_share"])

    color_stats = df_prep.groupby("color")["power_share"].agg(["mean", "median", "std", "min", "max"])

    def beta_alpha_beta_from_mean_std(m, s, eps=1e-9):
        m = float(np.clip(m, eps, 1 - eps))
        v = float(s) ** 2
        max_v = m * (1 - m) - eps
        v = min(v, max_v)
        k = max((m * (1 - m) / max(v, eps)) - 1.0, 1e-3)
        return m * k, (1 - m) * k

    def scaled_beta_alpha_beta_from_mean_std(mean, std, min_, max_, eps=1e-9):
        min_, max_ = float(min_), float(max_)
        width = max_ - min_
        if width <= 0:
            raise ValueError("max_ must be > min_")
        mu_u = (mean - min_) / width
        std_u = (std if not np.isnan(std) else 0.1 * width) / width
        return beta_alpha_beta_from_mean_std(mu_u, std_u, eps=eps)

    def mean_trunc_exp(lam, width):
        return (1.0 / lam) - (width / (np.exp(lam * width) - 1.0))

    def solve_lambda_from_mean(mean, min_, max_):
        width = float(max_ - min_)
        d_mean = float(max_ - mean)
        if width <= 0 or d_mean <= 0 or d_mean >= width:
            return 1.0
        lo_val = mean_trunc_exp(1e-3, width) - d_mean
        hi_val = mean_trunc_exp(100.0, width) - d_mean
        if lo_val * hi_val > 0:
            return 1.0
        return float(brentq(lambda lam: mean_trunc_exp(lam, width) - d_mean, 1e-3, 100.0))

    def beta_params_from_mode_kappa(mode_u: float, kappa: float):
        a = 1.0 + mode_u * (kappa - 2.0)
        b = 1.0 + (1.0 - mode_u) * (kappa - 2.0)
        return float(a), float(b)

    def build_black_meta(lo, hi, mode_x, peak_lo_x, peak_hi_x, kappa_center=16, kappa_edges=16, w_lo=0.20, w_center=0.65, w_hi=0.15):
        width = float(hi - lo)
        eps = 1e-4
        mode_center_u = float(np.clip((mode_x - lo) / width, eps, 1 - eps))
        mode_lo_u = float(np.clip((peak_lo_x - lo) / width, eps, 1 - eps))
        mode_hi_u = float(np.clip((peak_hi_x - lo) / width, eps, 1 - eps))
        a_c, b_c = beta_params_from_mode_kappa(mode_center_u, kappa_center)
        a_l, b_l = beta_params_from_mode_kappa(mode_lo_u, kappa_edges)
        a_r, b_r = beta_params_from_mode_kappa(mode_hi_u, kappa_edges)
        w = np.array([w_lo, w_center, w_hi], dtype=float)
        w = w / w.sum()
        return {
            "lo": float(lo),
            "hi": float(hi),
            "modes_x": {"left": float(peak_lo_x), "center": float(mode_x), "right": float(peak_hi_x)},
            "kappas": {"left/right": kappa_edges, "center": kappa_center},
            "weights": {"left": float(w[0]), "center": float(w[1]), "right": float(w[2])},
            "shapes": {"left": (a_l, b_l), "center": (a_c, b_c), "right": (a_r, b_r)},
        }

    power_share_config = {}

    for color in ["U", "R"]:
        if color in color_stats.index:
            s = color_stats.loc[color]
            entry = {
                "type": "uniform",
                "min": float(s["min"]),
                "max": float(s["max"]),
                "mean": float(s["mean"]),
                "median": float(s["median"]),
                "std": float(s["std"]) if not np.isnan(s["std"]) else 0.0,
            }
            entry["sampler"] = PowerShareSampler("uniform", dict(entry))
            power_share_config[color] = entry

    if "W" in color_stats.index:
        s = color_stats.loc["W"]
        lam = solve_lambda_from_mean(s["mean"], s["min"], s["max"])
        entry = {
            "type": "inverse_exponential",
            "min": float(s["min"]),
            "max": float(s["max"]),
            "mean": float(s["mean"]),
            "median": float(s["median"]),
            "std": float(s["std"]) if not np.isnan(s["std"]) else 0.0,
            "lambda": float(lam),
        }
        entry["sampler"] = PowerShareSampler("inverse_exponential", dict(entry))
        power_share_config["W"] = entry

    if "B" in color_stats.index:
        s = color_stats.loc["B"]
        lo, hi = float(s["min"]), float(s["max"])
        if hi > lo:
            meta_B = build_black_meta(
                lo=lo,
                hi=hi,
                mode_x=float(s["median"]),
                peak_lo_x=lo + 0.06 * (hi - lo),
                peak_hi_x=hi - 0.06 * (hi - lo),
            )
            entry = {
                "type": "three_peak_beta",
                "min": lo,
                "max": hi,
                "mean": float(s["mean"]),
                "median": float(s["median"]),
                "std": float(s["std"]) if not np.isnan(s["std"]) else 0.0,
                "meta": meta_B,
            }
            entry["sampler"] = PowerShareSampler("three_peak_beta", dict(entry))
        else:
            entry = {
                "type": "uniform",
                "min": lo,
                "max": hi,
                "mean": float(s["mean"]),
                "median": float(s["median"]),
                "std": 0.0,
            }
            entry["sampler"] = PowerShareSampler("uniform", dict(entry))
        power_share_config["B"] = entry

    if "G" in color_stats.index:
        s = color_stats.loc["G"]
        lo, hi = float(s["min"]), float(s["max"])
        if hi > lo:
            alpha_G, beta_G = scaled_beta_alpha_beta_from_mean_std(s["mean"], s["std"], lo, hi)
            entry = {
                "type": "scaled_beta_tight",
                "min": lo,
                "max": hi,
                "mean": float(s["mean"]),
                "median": float(s["median"]),
                "std": float(s["std"]) if not np.isnan(s["std"]) else 0.0,
                "alpha": float(alpha_G),
                "beta": float(beta_G),
            }
            entry["sampler"] = PowerShareSampler("scaled_beta_tight", dict(entry))
        else:
            entry = {
                "type": "uniform",
                "min": lo,
                "max": hi,
                "mean": float(s["mean"]),
                "median": float(s["median"]),
                "std": 0.0,
            }
            entry["sampler"] = PowerShareSampler("uniform", dict(entry))
        power_share_config["G"] = entry

    # Attach size- and color-aware P-T split model when toughness is available
    if "toughness" in df.columns:
        power_share_config["pt_diff_model"] = fit_pt_diff_model(df)

    return power_share_config

