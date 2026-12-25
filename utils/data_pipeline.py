"""
Data preprocessing pipeline for MTG card data.
This module contains the main preprocessing functions that transform raw card data
into the format needed for modeling.
"""

import pandas as pd
from .card_preprocessing import create_hierarchy, fix_cmc, make_and_ensure_cmc_bin, make_and_ensure_non_land
from .feature_extraction_utils import ensure_list_tags, make_combo_key, combo_allowed, combo_respects_cap
from .constants import BASIC_LAND_NAMES


def preprocess_raw_card_data(
    card_df: pd.DataFrame,
    type_priority: dict,
    exclude_basic_lands: bool = True,
) -> pd.DataFrame:
    """
    Main preprocessing pipeline for raw card data.

    Takes raw card_df (which may have multiple rows per card from a type join or
    repeated printings/art variants) and transforms it into one row per card per set:
    1. Normalize rarity names to lowercase and optionally exclude basic lands
    2. Fix CMC values using proper MTG mana-cost parsing
    3. Collapse card types into a single (primary_type, type_tags) per card/set
    4. Deduplicate to one row per card (per set if 'set_name' is present)
    """
    card_df_processed = card_df.copy()

    if "rarity_name" in card_df_processed.columns:
        card_df_processed["rarity_name"] = card_df_processed["rarity_name"].astype(str).str.lower()

    if exclude_basic_lands and "card_name" in card_df_processed.columns:
        card_df_processed = card_df_processed[~card_df_processed["card_name"].isin(BASIC_LAND_NAMES)].copy()

    # Step 1: Fix CMC calculation
    card_df_processed["cmc"] = card_df_processed.apply(fix_cmc, axis=1)

    group_keys = ["set_name", "card_name"] if "set_name" in card_df_processed.columns else ["card_name"]

    # Step 2: Create type hierarchy per card (per set)
    already_collapsed = (
        "primary_type" in card_df_processed.columns
        and "type_tags" in card_df_processed.columns
        and not card_df_processed.duplicated(subset=group_keys).any()
    )
    if "type" in card_df_processed.columns and not already_collapsed:
        card_one_row = (
            card_df_processed.groupby(group_keys, sort=False)["type"]
            .apply(lambda s: pd.Series(create_hierarchy(s, type_priority), index=["primary_type", "type_tags"]))
            .unstack()
            .reset_index()
        )
        card_one_row["type_tags"] = card_one_row["type_tags"].apply(
            lambda xs: "|".join(xs) if isinstance(xs, list) and xs else ""
        )

        # Collapse base DataFrame to one row per (set_name, card_name) before merging
        card_df_processed = card_df_processed.drop_duplicates(subset=group_keys, keep="first").copy()
        card_df_processed = card_df_processed.drop(columns=["type", "primary_type", "type_tags"], errors="ignore")
        card_df_processed = card_df_processed.merge(card_one_row, on=group_keys, how="left")
    else:
        card_df_processed = card_df_processed.drop_duplicates(subset=group_keys, keep="first").copy()

    return card_df_processed.reset_index(drop=True)


def create_training_subset(
    card_df: pd.DataFrame,
    allowed_combos_by_primary: dict,
    max_tags_by_rarity: dict,
    tags_order: dict,
) -> pd.DataFrame:
    """
    Create a training subset by filtering cards based on allowed combinations.
    """
    card_df_filtered = card_df.copy()
    if "rarity_name" in card_df_filtered.columns:
        card_df_filtered["rarity_name"] = card_df_filtered["rarity_name"].astype(str).str.lower()

    card_df_filtered["type_tags"] = card_df_filtered["type_tags"].apply(ensure_list_tags)
    card_df_filtered["combo_key"] = card_df_filtered["type_tags"].apply(
        lambda tags: make_combo_key(tags, tags_order)
    )

    mask = card_df_filtered.apply(
        lambda r: combo_allowed(r["primary_type"], r["combo_key"], allowed_combos_by_primary)
        and combo_respects_cap(r["rarity_name"], r["combo_key"], max_tags_by_rarity),
        axis=1,
    )

    return card_df_filtered[mask].reset_index(drop=True)


def prepare_data_for_cmc_analysis(card_df: pd.DataFrame) -> pd.DataFrame:
    """Prepare non-land data specifically for CMC distribution analysis."""
    if "primary_type" in card_df.columns:
        return make_and_ensure_non_land(card_df)
    return card_df[card_df["type"] != "Land"].copy()


def prepare_data_for_power_level_analysis(card_df: pd.DataFrame, last_bin: int = 7) -> pd.DataFrame:
    """
    Prepare creature data specifically for power level / stat distribution analysis.
    """
    df = card_df.copy()
    df[["power", "toughness"]] = df[["power", "toughness"]].apply(pd.to_numeric, errors="coerce")
    df = df.dropna(subset=["power", "toughness"]).copy()
    df[["power", "toughness"]] = df[["power", "toughness"]].astype(int)

    df = df[df["cmc"] > 0].copy()
    df["Stats"] = df["power"] + df["toughness"]

    df["rarity_name"] = df["rarity_name"].astype(str).str.lower()
    allowed_rarities = ["common", "uncommon", "rare", "mythic"]
    df = df[df["rarity_name"].isin(allowed_rarities)].copy()

    df = make_and_ensure_cmc_bin(df, last_bin)
    return df.reset_index(drop=True)