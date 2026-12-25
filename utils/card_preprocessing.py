import pandas as pd

from utils.feature_extraction_utils import ensure_list_tags, parse_mana_cost_cmc


def create_hierarchy(type_series: pd.Series, type_priority: dict) -> tuple:
    primary_role = None
    tags = []
    types = pd.unique(type_series.dropna())
    if len(types) == 1:
        primary_role = types[0]
    else:
        ordered_types = sorted(types, key=lambda t: type_priority.get(t, 100))
        primary_role = ordered_types[0]
        tags = ordered_types[1:]
    return primary_role, tags


def fix_cmc(row):
    cmc = row.get("cmc", 0)
    if pd.isna(cmc) or cmc == 0:
        mana_cost = row.get("mana_cost", "")
        if not isinstance(mana_cost, str) or not mana_cost.strip():
            return 0
        return parse_mana_cost_cmc(mana_cost)
    return cmc


def make_and_ensure_cmc_bin(card_df: pd.DataFrame, last_bin: int) -> pd.DataFrame:
    """
    Ensure that the card DataFrame has a 'cmc_bin' column based on 'cmc' values.

    Args:
        card_df: DataFrame containing card data with 'cmc' column
        last_bin: The last bin edge for categorizing cmc values
    """
    card_df = card_df.copy()
    bin_edges = list(range(0, last_bin + 1)) + [float("inf")]
    bin_labels = [str(i) for i in range(0, last_bin)] + [f"{last_bin}+"]

    if "cmc_bin" not in card_df.columns:
        card_df["cmc_bin"] = pd.cut(
            card_df["cmc"],
            bins=bin_edges,
            labels=bin_labels,
            right=False,
            include_lowest=True,
        ).astype(str)
    return card_df


def _has_land_tag(tags) -> bool:
    return "Land" in ensure_list_tags(tags)


def make_and_ensure_non_land(card_df: pd.DataFrame) -> pd.DataFrame:
    """
    Ensure that the card DataFrame only contains non-land cards.

    Args:
        card_df: DataFrame containing card data with 'primary_type' and 'type_tags' columns
    """
    primary_mask = card_df["primary_type"] != "Land"
    if "type_tags" in card_df.columns:
        tag_mask = ~card_df["type_tags"].apply(_has_land_tag)
    else:
        tag_mask = pd.Series(True, index=card_df.index)
    return card_df[primary_mask & tag_mask].copy()