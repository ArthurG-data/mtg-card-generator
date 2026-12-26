"""
Phase 2.5 Color Identity Model (Mono-color, Multicolor, and Colorless).

Fits a hierarchically smoothed categorical distribution:
    P(color_identity | primary_type, has_artifact_tag, rarity)
from the deduplicated card dataset so generated sets match real MTG shares of
mono-color, multicolor (gold), and colorless cards (including colorless
artifacts and artifact creatures).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from utils.constants import VALID_RARITIES, WUBRG_ORDER
from utils.feature_extraction_utils import ensure_list_tags

_WUBRG_SET = set(WUBRG_ORDER)


def extract_color_identity_list(mana_cost) -> list[str]:
    """Extract canonical WUBRG color list from an MTG mana cost ([] for colorless)."""
    if not isinstance(mana_cost, str) or not mana_cost.strip():
        return []
    return [c for c in WUBRG_ORDER if c in mana_cost]


def format_color_key(colors: list[str]) -> str:
    """Format a WUBRG color list into canonical string form ('C' when empty, e.g. 'WU')."""
    ordered = [c for c in WUBRG_ORDER if c in set(colors)]
    return "".join(ordered) if ordered else "C"


def parse_color_key(color: str) -> list[str]:
    """
    Strictly parse a canonical color string ('C', 'W', 'WU', 'UBR', ...) into
    a WUBRG-ordered list of color symbols ([] for 'C').

    Raises ValueError for unknown symbols, lowercase strings, or malformed keys
    such as 'WC' or 'g'.
    """
    if not isinstance(color, str) or not color:
        raise ValueError(f"Invalid empty color key: {color!r}")
    if color == "C":
        return []
    chars = list(color)
    if any(ch not in _WUBRG_SET for ch in chars):
        raise ValueError(f"Unknown color symbol in color key: {color!r}")
    if len(chars) != len(set(chars)):
        raise ValueError(f"Duplicate color symbol in color key: {color!r}")
    return [c for c in WUBRG_ORDER if c in set(chars)]


def _color_cmc_bucket(cmc: int | float | None) -> str:
    if cmc is None or pd.isna(cmc):
        return "3"
    c = int(round(float(cmc)))
    if c <= 1:
        return "1"
    if c == 2:
        return "2"
    if c == 3:
        return "3"
    return "4+"


def fit_color_model(
    cards_df: pd.DataFrame,
    alpha_cell: float = 12.0,
    alpha_parent: float = 6.0,
    alpha_cmc: float = 4.0,
    eps: float = 1e-6,
) -> dict:
    """
    Fit a hierarchically smoothed color-identity distribution conditioned on
    (primary_type, has_artifact_tag, rarity, cmc_bucket).
    """
    df = cards_df.copy()
    df["rarity_name"] = df["rarity_name"].astype(str).str.lower()
    df = df[df["rarity_name"].isin(VALID_RARITIES)].copy()

    if "type_tags" in df.columns:
        df["_is_land"] = (df["primary_type"] == "Land") | df["type_tags"].apply(
            lambda t: "Land" in ensure_list_tags(t)
        )
        df["_has_art_tag"] = df["type_tags"].apply(lambda t: int("Artifact" in ensure_list_tags(t)))
    else:
        df["_is_land"] = df["primary_type"] == "Land"
        df["_has_art_tag"] = 0

    nonland = df[~df["_is_land"]].copy()
    if "cmc" in nonland.columns:
        nonland["_cmc_bucket"] = pd.to_numeric(nonland["cmc"], errors="coerce").apply(_color_cmc_bucket)
    else:
        nonland["_cmc_bucket"] = "3"

    if "mana_cost" in nonland.columns:
        nonland["_color_key"] = nonland["mana_cost"].apply(
            lambda mc: format_color_key(extract_color_identity_list(mc))
        )
    elif "color" in nonland.columns:
        nonland["_color_key"] = nonland["color"].fillna("C").astype(str)
    else:
        nonland["_color_key"] = "C"

    # Build canonical color key vocabulary (always includes C + WUBRG + observed multicolor)
    observed_keys = set(nonland["_color_key"].unique())
    base_keys = ["C", "W", "U", "B", "R", "G"]
    multi_keys = sorted(
        (k for k in observed_keys if k not in base_keys),
        key=lambda k: (len(k), [WUBRG_ORDER.index(ch) for ch in k if ch in _WUBRG_SET]),
    )
    color_keys = base_keys + multi_keys
    K = len(color_keys)
    key_to_idx = {k: i for i, k in enumerate(color_keys)}

    def _counts_vec(sub: pd.DataFrame) -> np.ndarray:
        vec = np.zeros(K, dtype=float)
        for k, cnt in sub["_color_key"].value_counts().items():
            if k in key_to_idx:
                vec[key_to_idx[k]] = float(cnt)
        return vec

    global_counts = _counts_vec(nonland)
    global_prior = (global_counts + eps) / (global_counts.sum() + eps * K)

    # Level 1: P(color_key | primary_type)
    posterior_by_type: dict[str, np.ndarray] = {}
    for ptype, grp in nonland.groupby("primary_type"):
        cnt = _counts_vec(grp)
        post = (cnt + alpha_parent * global_prior) / (cnt.sum() + alpha_parent)
        posterior_by_type[str(ptype)] = post / post.sum()

    # Level 2: P(color_key | primary_type, has_artifact_tag)
    posterior_by_type_art: dict[tuple[str, int], np.ndarray] = {}
    for (ptype, has_art), grp in nonland.groupby(["primary_type", "_has_art_tag"]):
        ptype_s = str(ptype)
        art_i = int(has_art)
        parent = posterior_by_type.get(ptype_s, global_prior)
        cnt = _counts_vec(grp)
        # Lighter shrinkage when Artifact tag is present so colorless artifact creatures stay sharp
        eff_alpha = alpha_parent * (0.5 if art_i == 1 else 1.0)
        post = (cnt + eff_alpha * parent) / (cnt.sum() + eff_alpha)
        posterior_by_type_art[(ptype_s, art_i)] = post / post.sum()

    # Level 3: P(color_key | primary_type, has_artifact_tag, rarity)
    posterior_by_cell: dict[tuple[str, int, str], np.ndarray] = {}
    for (ptype, has_art, rarity), grp in nonland.groupby(["primary_type", "_has_art_tag", "rarity_name"]):
        ptype_s = str(ptype)
        art_i = int(has_art)
        rar_s = str(rarity)
        parent = posterior_by_type_art.get((ptype_s, art_i), posterior_by_type.get(ptype_s, global_prior))
        cnt = _counts_vec(grp)
        post = (cnt + alpha_cell * parent) / (cnt.sum() + alpha_cell)
        posterior_by_cell[(ptype_s, art_i, rar_s)] = post / post.sum()

    # Level 4: P(color_key | primary_type, has_artifact_tag, rarity, cmc_bucket)
    posterior_by_cell_cmc: dict[tuple[str, int, str, str], np.ndarray] = {}
    for (ptype, has_art, rarity, cmc_b), grp in nonland.groupby(
        ["primary_type", "_has_art_tag", "rarity_name", "_cmc_bucket"]
    ):
        ptype_s = str(ptype)
        art_i = int(has_art)
        rar_s = str(rarity)
        cmc_s = str(cmc_b)
        parent = posterior_by_cell.get(
            (ptype_s, art_i, rar_s),
            posterior_by_type_art.get((ptype_s, art_i), global_prior),
        )
        cnt = _counts_vec(grp)
        post = (cnt + alpha_cmc * parent) / (cnt.sum() + alpha_cmc)
        posterior_by_cell_cmc[(ptype_s, art_i, rar_s, cmc_s)] = post / post.sum()

    # Diagnostics summary for reporting/tests
    def _cat_shares(sub: pd.DataFrame) -> dict[str, float]:
        if len(sub) == 0:
            return {"colorless": 0.0, "mono": 0.0, "multi": 0.0}
        ks = sub["_color_key"]
        return {
            "colorless": round(float((ks == "C").mean()), 4),
            "mono": round(float(((ks != "C") & (ks.str.len() == 1)).mean()), 4),
            "multi": round(float((ks.str.len() > 1).mean()), 4),
        }

    creatures_sub = nonland[nonland["primary_type"] == "Creature"]
    artifacts_sub = nonland[nonland["primary_type"] == "Artifact"]

    return {
        "color_keys": color_keys,
        "global_prior": global_prior,
        "posterior_by_type": posterior_by_type,
        "posterior_by_type_art": posterior_by_type_art,
        "posterior_by_cell": posterior_by_cell,
        "posterior_by_cell_cmc": posterior_by_cell_cmc,
        "n_samples": len(nonland),
        "training_summary": {
            "all_nonland": _cat_shares(nonland),
            "creatures": _cat_shares(creatures_sub),
            "artifacts": _cat_shares(artifacts_sub),
        },
    }


def sample_card_colors(
    color_model: dict,
    primary_type: str,
    type_tags: list[str] | None,
    rarity: str,
    rng: np.random.Generator | None = None,
    max_colors: int | None = None,
    cmc: int | None = None,
) -> tuple[str, list[str]]:
    """
    Sample a card's canonical color identity string and WUBRG list.

    Args:
        max_colors: Optional upper bound on number of colors (e.g. card CMC for non-lands)
            so standard mana costs remain representable without impossible color counts.
        cmc: Optional card CMC used to condition color sampling on `cmc_bucket`
            when available in the fitted color model.

    Returns:
        (color_key, colors_list) e.g. ('W', ['W']), ('UB', ['U', 'B']), or ('C', []).
    """
    tags = ensure_list_tags(type_tags)
    if primary_type == "Land" or "Land" in tags:
        return "C", []

    if max_colors is not None and max_colors <= 0:
        return "C", []

    rng = rng if rng is not None else np.random.default_rng()
    has_art = int("Artifact" in tags)
    rarity_l = str(rarity).lower()

    probs = None
    cmc_eff = cmc if cmc is not None else max_colors
    by_cmc = color_model.get("posterior_by_cell_cmc")
    if by_cmc and cmc_eff is not None:
        probs = by_cmc.get((primary_type, has_art, rarity_l, _color_cmc_bucket(cmc_eff)))
    if probs is None:
        probs = color_model["posterior_by_cell"].get((primary_type, has_art, rarity_l))
    if probs is None:
        probs = color_model["posterior_by_type_art"].get((primary_type, has_art))
    if probs is None:
        probs = color_model["posterior_by_type"].get(primary_type)
    if probs is None:
        probs = color_model["global_prior"]

    keys = color_model["color_keys"]
    probs = np.asarray(probs, dtype=float).copy()
    if max_colors is not None:
        mask = np.array([len(parse_color_key(k)) <= max_colors for k in keys], dtype=bool)
        if mask.any():
            probs = np.where(mask, probs, 0.0)
    total = probs.sum()
    if total <= 0:
        return "C", []
    probs = probs / total
    color_key = str(rng.choice(keys, p=probs))
    return color_key, parse_color_key(color_key)
