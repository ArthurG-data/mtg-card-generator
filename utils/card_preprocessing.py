import pandas as pd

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
    if row['cmc'] == 0:
        mana_cost = row.get('mana_cost', '')
        if mana_cost == '':
            return 0
        #count the number of mana symbols in the mana cost, If X is present, count it as 0
        count = 0
        temp = ''
        for char in mana_cost:
            if char.isalpha() or (char in ['{', '}'] and char == 'X'):
                temp += char
            else:
                if temp != '':
                    count += 1
                    temp = ''
        if temp != '':
            count += 1
        return count
    else:
        return row['cmc']
    
def make_and_ensure_cmc_bin(card_df: pd.DataFrame
                            , last_bin: int) -> pd.DataFrame:
    """
    Ensure that the card DataFrame has a 'cmc_bin' column based on 'cmc' values.
    
    Args:
        card_df: DataFrame containing card data with 'cmc' column
        last_bin: The last bin edge for categorizing cmc values
    """
    bin_edges = list(range(0, last_bin+1)) + [float('inf')]
    bin_labels = [str(i) for i in range(0, last_bin)] + [f"{last_bin}+"]

    if 'cmc_bin' not in card_df.columns:
        card_df['cmc_bin'] = pd.cut(
            card_df['cmc'],
            bins=bin_edges,
            labels=bin_labels,
            right=False
        ).astype(str)
    return card_df

def make_and_ensure_non_land(
    card_df: pd.DataFrame
) -> pd.DataFrame:
    """
    Ensure that the card DataFrame only contains non-land cards.
    
    Args:
        card_df: DataFrame containing card data with 'primary_type' and 'type_tags' columns
    """
    return card_df[
        (card_df['primary_type'] != 'Land') & 
        ('Land' not in card_df["type_tags"])
    ].copy( 
)