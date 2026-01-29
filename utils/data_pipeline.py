"""
Data preprocessing pipeline for MTG card data.
This module contains the main preprocessing functions that transform raw card data
into the format needed for modeling.
"""

import pandas as pd
from .card_preprocessing import create_hierarchy, fix_cmc
from .feature_extraction_utils import ensure_list_tags, make_combo_key, combo_allowed, combo_respects_cap
from .constants import TAGS_ORDER


def preprocess_raw_card_data(card_df: pd.DataFrame, type_priority: dict) -> pd.DataFrame:
    """
    Main preprocessing pipeline for raw card data.
    
    Takes the raw card_df from the database and applies all necessary transformations:
    1. Fix CMC values
    2. Create card type hierarchy (primary_type, type_tags)
    3. Merge type information back to main dataframe
    
    Args:
        card_df: Raw card DataFrame from database
        type_priority: Dictionary defining type hierarchy priority
        
    Returns:
        Processed DataFrame with additional columns: primary_type, type_tags
    """
    # Step 1: Fix CMC calculation
    card_df_processed = card_df.copy()
    card_df_processed['cmc'] = card_df_processed.apply(fix_cmc, axis=1)
    
    # Step 2: Create type hierarchy
    card_one_row = (
        card_df_processed.groupby("card_name")["type"]
        .apply(lambda s: pd.Series(create_hierarchy(s, type_priority), 
                                 index=["primary_type", "type_tags"]))
        .unstack()
        .reset_index()
    )
    
    # Step 3: Convert type_tags list to string representation
    card_one_row["type_tags"] = card_one_row["type_tags"].apply(
        lambda xs: "|".join(xs) if xs else ""
    )
    
    # Step 4: Merge back to main dataframe - drop duplicates if they exist
    if 'primary_type' in card_df_processed.columns:
        card_df_processed = card_df_processed.drop(columns=['primary_type', 'type_tags'], errors='ignore')
    
    card_df_processed = card_df_processed.merge(card_one_row, on="card_name", how="left")
    
    return card_df_processed


def create_training_subset(card_df: pd.DataFrame, 
                          allowed_combos_by_primary: dict,
                          max_tags_by_rarity: dict,
                          tags_order: dict) -> pd.DataFrame:
    """
    Create a training subset by filtering cards based on allowed combinations.
    
    Args:
        card_df: Processed card DataFrame
        allowed_combos_by_primary: Dict of allowed tag combinations per primary type
        max_tags_by_rarity: Dict of max allowed tags per rarity
        tags_order: Dict defining tag ordering
        
    Returns:
        Filtered DataFrame suitable for training
    """
    
    card_df_filtered = card_df.copy()
    card_df_filtered["type_tags"] = card_df_filtered["type_tags"].apply(ensure_list_tags)
    card_df_filtered["combo_key"] = card_df_filtered["type_tags"].apply(
        lambda tags: make_combo_key(tags, tags_order)
    )
    
    # Apply filtering rules
    mask = card_df_filtered.apply(
        lambda r: combo_allowed(r["primary_type"], r["combo_key"], allowed_combos_by_primary) and
                 combo_respects_cap(r["rarity_name"], r["combo_key"], max_tags_by_rarity),
        axis=1
    )
    
    return card_df_filtered[mask].copy()


def prepare_data_for_cmc_analysis(card_df: pd.DataFrame) -> pd.DataFrame:
    """
    Prepare data specifically for CMC distribution analysis.
    
    Args:
        card_df: Processed card DataFrame
    Returns:
        DataFrame with necessary columns for CMC analysis

    """
    card_df_non_land = card_df[(card_df['type'] != 'Land')&('Land' not in card_df["type_tags"])].copy()
    return card_df_non_land

def prepare_data_for_power_level_analysis(card_df: pd.DataFrame, last_bin : int = 7) -> pd.DataFrame:
    """
    Prepare data specifically for power level distribution analysis.
    
    Args:
        card_df: Processed card DataFrame
        last_bin: The last bin number for grouping CMC values
    """
    from utils.card_preprocessing import make_and_ensure_cmc_bin

    card_df[["power", "toughness"]] = card_df[["power", "toughness"]].apply(pd.to_numeric, errors='coerce')
    card_df = card_df.dropna(subset=["power", "toughness"])
    card_df[["power", "toughness"]] = card_df[["power", "toughness"]].astype(int)
    card_df_over_0 = card_df[card_df["cmc"] > 0]
    card_df_over_0["Stats"] = card_df_over_0["power"] + card_df_over_0["toughness"]
    #remove rarity not in common, uncommon, rare, mythic
    allowed_rarities = ['Common', 'Uncommon', 'Rare', 'Mythic']
    card_df_over_0 = card_df_over_0[card_df_over_0['rarity_name'].isin(allowed_rarities)]
    #add the bins
    card_df_over_0 = make_and_ensure_cmc_bin(card_df_over_0, last_bin)
    return card_df_over_0