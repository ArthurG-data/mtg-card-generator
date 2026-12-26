"""Empirical colored mana-cost synthesis model trained on historical MTG sets."""

from __future__ import annotations

import re

import numpy as np
import pandas as pd

from models.color_model import extract_color_identity_list, parse_color_key
from utils.constants import WUBRG_ORDER
from utils.feature_extraction_utils import parse_mana_cost_cmc

# Official Magic: The Gathering canonical mana-pip ordering for two-color pairs
# (allied pairs follow WUBRG wheel clockwise; enemy pairs follow shortest-arc clockwise).
CANONICAL_TWO_COLOR_ORDER: dict[frozenset[str], tuple[str, str]] = {
    frozenset({"W", "U"}): ("W", "U"),
    frozenset({"U", "B"}): ("U", "B"),
    frozenset({"B", "R"}): ("B", "R"),
    frozenset({"R", "G"}): ("R", "G"),
    frozenset({"G", "W"}): ("G", "W"),
    frozenset({"W", "B"}): ("W", "B"),
    frozenset({"U", "R"}): ("U", "R"),
    frozenset({"B", "G"}): ("B", "G"),
    frozenset({"R", "W"}): ("R", "W"),
    frozenset({"G", "U"}): ("G", "U"),
}

# Official three-color shard & wedge canonical orderings (Khans / New Capenna / Tarkir)
CANONICAL_THREE_COLOR_ORDER: dict[frozenset[str], tuple[str, str, str]] = {
    # Shards
    frozenset({"G", "W", "U"}): ("G", "W", "U"),
    frozenset({"W", "U", "B"}): ("W", "U", "B"),
    frozenset({"U", "B", "R"}): ("U", "B", "R"),
    frozenset({"B", "R", "G"}): ("B", "R", "G"),
    frozenset({"R", "G", "W"}): ("R", "G", "W"),
    # Wedges
    frozenset({"W", "B", "G"}): ("W", "B", "G"),
    frozenset({"U", "R", "W"}): ("U", "R", "W"),
    frozenset({"B", "G", "U"}): ("B", "G", "U"),
    frozenset({"R", "W", "B"}): ("R", "W", "B"),
    frozenset({"G", "U", "R"}): ("G", "U", "R"),
}

# Official four-color canonical wheel orderings (clockwise starting right after the missing color)
CANONICAL_FOUR_COLOR_ORDER: dict[frozenset[str], tuple[str, str, str, str]] = {
    frozenset({"U", "B", "R", "G"}): ("U", "B", "R", "G"),  # non-W
    frozenset({"B", "R", "G", "W"}): ("B", "R", "G", "W"),  # non-U
    frozenset({"R", "G", "W", "U"}): ("R", "G", "W", "U"),  # non-B
    frozenset({"G", "W", "U", "B"}): ("G", "W", "U", "B"),  # non-R
    frozenset({"W", "U", "B", "R"}): ("W", "U", "B", "R"),  # non-G
}

EXTRA_PIP_BINS: tuple[int, ...] = (0, 1, 2, 3)


def order_colors_for_mana_cost(colors: list[str]) -> list[str]:
    """Return canonical MTG mana-cost ordering for any subset of WUBRG color symbols."""
    unique = [c for c in WUBRG_ORDER if c in set(colors)]
    n = len(unique)
    if n <= 1:
        return unique
    fs = frozenset(unique)
    if n == 2 and fs in CANONICAL_TWO_COLOR_ORDER:
        return list(CANONICAL_TWO_COLOR_ORDER[fs])
    if n == 3 and fs in CANONICAL_THREE_COLOR_ORDER:
        return list(CANONICAL_THREE_COLOR_ORDER[fs])
    if n == 4 and fs in CANONICAL_FOUR_COLOR_ORDER:
        return list(CANONICAL_FOUR_COLOR_ORDER[fs])
    return unique


def _cmc_bucket(cmc: int) -> str:
    c = int(round(float(cmc)))
    if c <= 1:
        return "1"
    if c == 2:
        return "2"
    if c == 3:
        return "3"
    if c == 4:
        return "4"
    if c == 5:
        return "5"
    return "6+"


def _n_color_bucket(n_colors: int) -> str:
    if n_colors <= 1:
        return "1"
    if n_colors == 2:
        return "2"
    return "3+"


def _count_colored_pips(mana_cost: str) -> int:
    """Count colored mana pips in a mana_cost string (hybrid symbols count as 1 pip)."""
    if not isinstance(mana_cost, str) or not mana_cost.strip():
        return 0
    tokens = re.findall(r"\{([^}]+)\}", mana_cost.upper())
    total = 0
    for tok in tokens:
        if any(c in tok for c in ("W", "U", "B", "R", "G")):
            total += 1
    return total


def fit_mana_cost_model(
    cards_df: pd.DataFrame,
    alpha_rarity: float = 2.0,
    alpha_cell: float = 2.5,
) -> dict:
    """
    Fit a hierarchical Empirical Bayes model for extra colored mana pips:
        P(extra_pips | rarity, cmc_bucket, n_color_bucket, cmc > n_colors)
    where extra_pips = max(0, colored_pips - n_colors), clipped to EXTRA_PIP_BINS.

    Trained on colored non-land cards with valid mana_cost; posteriors are fit
    strictly on cards with cmc > n_colors (where extra pips are feasible) so
    CMC == n_colors cards do not dilute rare/mythic pip-density priors.
    """
    df = cards_df.copy()
    if "primary_type" in df.columns:
        df = df[df["primary_type"] != "Land"].copy()
    df["cmc_num"] = pd.to_numeric(df["cmc"], errors="coerce")
    df = df.dropna(subset=["cmc_num", "mana_cost"]).copy()
    df["cmc_int"] = df["cmc_num"].round().astype(int)
    df["rarity_l"] = df["rarity_name"].astype(str).str.lower()

    rows = []
    for _, row in df.iterrows():
        mc = str(row["mana_cost"]).strip()
        if not mc or "{X}" in mc.upper():
            continue
        parsed_cmc = parse_mana_cost_cmc(mc)
        if parsed_cmc <= 0:
            continue
        colors = extract_color_identity_list(mc)
        n_col = len(colors)
        if n_col == 0 or n_col > parsed_cmc:
            continue
        pips = _count_colored_pips(mc)
        extra = max(0, min(max(EXTRA_PIP_BINS), pips - n_col))
        rows.append(
            {
                "rarity": row["rarity_l"],
                "cmc_bucket": _cmc_bucket(parsed_cmc),
                "n_color_bucket": _n_color_bucket(n_col),
                "extra_pips": extra,
                "total_pips": pips,
                "cmc": parsed_cmc,
                "n_col": n_col,
            }
        )

    train = pd.DataFrame(rows)
    bins = list(EXTRA_PIP_BINS)

    def _counts(sub: pd.DataFrame) -> np.ndarray:
        vc = sub["extra_pips"].value_counts()
        return np.array([float(vc.get(b, 0)) for b in bins], dtype=float)

    train_elig = train[train["cmc"] > train["n_col"]] if len(train) > 0 else train

    if len(train_elig) == 0:
        global_prior = np.array([0.80, 0.16, 0.035, 0.005], dtype=float)
        return {
            "extra_pip_bins": bins,
            "global_prior": global_prior,
            "posterior_by_rarity": {},
            "posterior_by_cell": {},
            "cell_sample_counts": {},
            "n_samples": 0,
            "training_summary": {},
        }

    g_counts = _counts(train_elig) + 0.5
    global_prior = g_counts / g_counts.sum()

    posterior_by_rarity: dict[str, np.ndarray] = {}
    for rarity, sub_r in train_elig.groupby("rarity"):
        c = _counts(sub_r) + alpha_rarity * global_prior
        posterior_by_rarity[str(rarity)] = c / c.sum()

    posterior_by_cell: dict[tuple[str, str, str], np.ndarray] = {}
    cell_sample_counts: dict[tuple[str, str, str], int] = {}
    for (rarity, cmc_b, ncol_b), sub_c in train_elig.groupby(["rarity", "cmc_bucket", "n_color_bucket"]):
        r_prior = posterior_by_rarity.get(str(rarity), global_prior)
        c = _counts(sub_c) + alpha_cell * r_prior
        key = (str(rarity), str(cmc_b), str(ncol_b))
        posterior_by_cell[key] = c / c.sum()
        cell_sample_counts[key] = int(len(sub_c))

    # Summary statistics across all colored non-land cards for diagnostics and charts
    pip_means_by_rarity = {
        str(r): round(float(sub["total_pips"].mean()), 3) for r, sub in train.groupby("rarity")
    }
    extra_rate_by_rarity = {
        str(r): round(float((sub["extra_pips"] >= 1).mean() * 100.0), 2) for r, sub in train.groupby("rarity")
    }

    return {
        "extra_pip_bins": bins,
        "global_prior": global_prior,
        "posterior_by_rarity": posterior_by_rarity,
        "posterior_by_cell": posterior_by_cell,
        "cell_sample_counts": cell_sample_counts,
        "n_samples": int(len(train)),
        "training_summary": {
            "mean_colored_pips_by_rarity": pip_means_by_rarity,
            "multi_pip_rate_by_rarity_pct": extra_rate_by_rarity,
        },
    }


def synthesize_mana_cost(
    cmc: int,
    colors: list[str] | str,
    rarity: str = "common",
    mana_cost_model: dict | None = None,
    is_land: bool = False,
    rng: np.random.Generator | None = None,
) -> str:
    """
    Synthesize a canonical MTG mana cost string satisfying:
        - Lands -> ""
        - Non-lands -> parse_mana_cost_cmc(mana_cost) == cmc
        - Colored non-lands -> set(extract_mana_colors(mana_cost)) == set(colors)

    Supports colorless ({0}, {3}), mono-color ({2}{W}, {1}{W}{W}), multicolor
    ({1}{W}{U}, {2}{B}{B}{G}), and hybrid fallback when cmc < len(colors) <= 2 * cmc.
    Raises ValueError if the requested (cmc, colors) pair cannot preserve every color
    (colored cmc == 0 or len(colors) > 2 * cmc).
    """
    if is_land:
        return ""

    cmc_int = max(0, int(round(float(cmc))))
    color_list = parse_color_key(colors) if isinstance(colors, str) else [c for c in colors if c in WUBRG_ORDER]
    ordered = order_colors_for_mana_cost(color_list)
    n_col = len(ordered)

    if cmc_int == 0:
        if n_col > 0:
            raise ValueError(
                f"Cannot synthesize a colored mana cost with cmc=0 for colors={ordered} without losing colors."
            )
        return "{0}"
    if n_col == 0:
        return f"{{{cmc_int}}}"

    rng = rng if rng is not None else np.random.default_rng()

    # Edge case: more colors than CMC -> use hybrid pairs when representable (n_col <= 2 * cmc)
    if n_col > cmc_int:
        if n_col > 2 * cmc_int:
            raise ValueError(
                f"Cannot represent {n_col} colors ({ordered}) in cmc={cmc_int} with 2-color hybrid pips "
                f"(maximum representable colors is {2 * cmc_int})."
            )
        symbols: list[str] = []
        idx = 0
        rem_slots = cmc_int
        while idx < n_col and rem_slots > 0:
            rem_colors = n_col - idx
            if rem_colors > rem_slots and idx + 1 < n_col:
                symbols.append(f"{{{ordered[idx]}/{ordered[idx + 1]}}}")
                idx += 2
            else:
                symbols.append(f"{{{ordered[idx]}}}")
                idx += 1
            rem_slots -= 1
        return "".join(symbols)

    max_extra = cmc_int - n_col
    if max_extra == 0:
        extra_pips = 0
    else:
        rarity_l = str(rarity).lower()
        cmc_b = _cmc_bucket(cmc_int)
        ncol_b = _n_color_bucket(n_col)

        if mana_cost_model is not None:
            bins = list(mana_cost_model["extra_pip_bins"])
            probs = mana_cost_model["posterior_by_cell"].get((rarity_l, cmc_b, ncol_b))
            if probs is None:
                probs = mana_cost_model["posterior_by_rarity"].get(rarity_l, mana_cost_model["global_prior"])
            probs = np.asarray(probs, dtype=float)
            valid_mask = np.array([b <= max_extra for b in bins], dtype=bool)
            valid_bins = [b for b, ok in zip(bins, valid_mask) if ok]
            valid_probs = probs[valid_mask]
            if valid_probs.sum() > 0:
                valid_probs = valid_probs / valid_probs.sum()
                extra_pips = int(rng.choice(valid_bins, p=valid_probs))
            else:
                extra_pips = 0
        else:
            # Sensible rarity-aware fallback if called without a fitted model
            p_extra = {"common": 0.08, "uncommon": 0.22, "rare": 0.45, "mythic": 0.65}.get(rarity_l, 0.20)
            extra_pips = 1 if (max_extra >= 1 and rng.random() < p_extra) else 0

    total_colored = n_col + extra_pips
    generic = cmc_int - total_colored

    # Allocate 1 pip per color + distribute extra pips across the card's colors
    pip_counts = {c: 1 for c in ordered}
    if extra_pips > 0:
        if n_col == 1:
            pip_counts[ordered[0]] += extra_pips
        else:
            for _ in range(extra_pips):
                chosen = ordered[int(rng.integers(0, n_col))]
                pip_counts[chosen] += 1

    parts: list[str] = []
    if generic > 0:
        parts.append(f"{{{generic}}}")
    for c in ordered:
        parts.extend([f"{{{c}}}"] * pip_counts[c])
    return "".join(parts)
