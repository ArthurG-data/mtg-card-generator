from data.database import get_connection, get_conn_string
import pandas as pd

from utils.feature_extraction_utils import parse_keywords



def get_last_x_sets(x: int) -> list:
    from data.card_select_queries import first_query_select_top_N_sets

    conn_string = get_conn_string()
   
    with get_connection(conn_string) as conn:
        with conn.cursor() as cur:    
            cur.execute(first_query_select_top_N_sets, (x,))
            rows = cur.fetchall()

    card_df = pd.DataFrame(rows, columns=[desc[0] for desc in cur.description])

    return card_df 

def get_last_sets_creatures_stats_keywords_raw(x:int) -> pd.DataFrame:
    from data.card_select_queries import query_select_last_N_sets_creatures_stats_keywords
    from utils.constants import IRRELEVANT_KEYWORDS
    from utils.feature_extraction_utils import (parse_keywords)
    from data.database import get_connection, get_conn_string

    conn_string = get_conn_string()
   
    with get_connection(conn_string) as conn:
        with conn.cursor() as cur:    
            cur.execute(query_select_last_N_sets_creatures_stats_keywords, (x,))
            rows = cur.fetchall()

    card_df = pd.DataFrame(rows, columns=[desc[0] for desc in cur.description])
    #remove rows with * in power or toughness
    card_df = card_df[~card_df['power'].str.contains('\*')]
    card_df = card_df[~card_df['toughness'].str.contains('\*')]
    #remove rows with mana cost containing 'X'
    card_df = card_df[~card_df['mana_cost'].str.contains('X')]
    keywords_df_cleaned = card_df[~card_df['keywords'].isin(IRRELEVANT_KEYWORDS)].reset_index(drop=True)
    keywords_df_cleaned["kw_list"] = keywords_df_cleaned["keywords"].apply(parse_keywords)
    keywords_df_cleaned.drop(columns=['keywords', 'loyalty', 'defense'], inplace=True)
    keywords_df_cleaned["stats"] = keywords_df_cleaned["power"].astype(int) + keywords_df_cleaned["toughness"].astype(int)
    return keywords_df_cleaned


def get_last_sets_creatures_stats_keywords_raw(x:int
                                               , remove_duplicates: bool = False
                                            , last_bin:int=7) -> pd.DataFrame:
    from data.card_select_queries import query_select_last_N_sets_creatures_stats_keywords
    from utils.constants import IRRELEVANT_KEYWORDS
    from utils.feature_extraction_utils import (parse_keywords)
    from data.database import get_connection, get_conn_string
    from utils.card_preprocessing import make_and_ensure_cmc_bin
    

    conn_string = get_conn_string()
   
    with get_connection(conn_string) as conn:
        with conn.cursor() as cur:    
            cur.execute(query_select_last_N_sets_creatures_stats_keywords, (x,))
            rows = cur.fetchall()

    card_df = pd.DataFrame(rows, columns=[desc[0] for desc in cur.description])
    if remove_duplicates:
            card_df = card_df.sort_values('released_at', ascending=False).drop_duplicates(subset=['card_name'])
    allowed_rarities = ['common', 'uncommon', 'rare', 'mythic']
    card_df = card_df[card_df['rarity_name'].isin(allowed_rarities)]
    card_df= card_df[card_df["cmc"] > 0]
    #add the bins
    card_df = make_and_ensure_cmc_bin(card_df, last_bin)
    
    #remove rows with * in power or toughness
    card_df[["power", "toughness"]] = card_df[["power", "toughness"]].apply(pd.to_numeric, errors='coerce')
    card_df = card_df.dropna(subset=["power", "toughness"])
    card_df[["power", "toughness"]] = card_df[["power", "toughness"]].astype(int)
    #remove rows with mana cost containing 'X'
    card_df = card_df[~card_df['mana_cost'].str.contains('X')]
    card_df["kw_list"] = card_df["keywords"].apply(parse_keywords)
    card_df.drop(columns=['keywords', 'loyalty', 'defense', 'released_at', 'set_type'], inplace=True)
    card_df["Stats"] = card_df["power"]+ card_df["toughness"]
    
    return card_df


def get_last_sets_creatures_stats_keywords_training(x: int, rarities = ["common"], last_bin:int=7) -> pd.DataFrame:
    from utils.feature_extraction_utils import (
                                                extract_structure_features,
                                                extract_cycling_cost,
                                                extract_numbered_mechanic,
                                                extract_ward_cost,
                                                extract_mill_cost)

    keywords_df = get_last_sets_creatures_stats_keywords_raw(x, last_bin)
    #select common rarity only for training keyword features
    keywords_df = keywords_df[keywords_df['rarity_name'].isin(rarities)].reset_index(drop=True)

    cols = ["has_triggered", "triggered_ct", "has_etb", "etb_ct", "has_activated", "activated_ct"]

    keywords_df[cols] = (
        keywords_df["oracle_text"]
        .apply(extract_structure_features)
        .apply(pd.Series)
    )
    keywords_df["cycling_n"]= keywords_df["oracle_text"].apply(extract_cycling_cost)
    keywords_df["scry_n"]= keywords_df["oracle_text"].apply(extract_numbered_mechanic, name="Scry")
    keywords_df["surveil_n"]= keywords_df["oracle_text"].apply(extract_numbered_mechanic, name="Surveil")
    keywords_df["ward_mana"], keywords_df["ward_other"]= zip(*keywords_df["oracle_text"].apply(extract_ward_cost))
    keywords_df["mill_n"], keywords_df["mill_conditional"] = zip(*keywords_df["oracle_text"].apply(extract_mill_cost))
    keywords_df['has_tapped_ability'] = keywords_df['oracle_text'].apply(lambda x : int("{t}" in x.lower()))
    return keywords_df


def get_last_sets_creatures_stats_cleaned_keywords_training(x: int
                                                            , stat_model_version: str = "1"
                                                            , last_bin:int=7
                                                            , categorical_selection: list = None
                                                            , exclude_multykeyword: bool = True) -> pd.DataFrame:
    from models.model_utils import load_model_from_disk
    from generation.stats_sampler import sample_stats_from_model

    keywords_df_cleaned = get_last_sets_creatures_stats_keywords_training(x, last_bin)

    if exclude_multykeyword:
        #for the first analysis we only want cards with 0 or 1 keyword
        keywords_df_cleaned = keywords_df_cleaned[keywords_df_cleaned['kw_list'].apply(len) <=1].reset_index(drop=True)
    
    #one hot encode the keywords
    if categorical_selection is not None:
        for kw in categorical_selection:
            keywords_df_cleaned[f'kw_{kw}'] = keywords_df_cleaned['kw_list'].apply(lambda x: int(kw in x))

    #load the stats model
    stat_model = load_model_from_disk(model_type="stat_model", model_version=stat_model_version, folder_path="models/saved")

    keywords_df_cleaned["baseline_cost"] = keywords_df_cleaned.apply(
        lambda row: sample_stats_from_model(stat_model , row['rarity_name'],row['cmc_bin'])[0],
        axis=1
    )
    #drop unneeded columns
    keywords_df_cleaned.drop(columns=['set_name',   'card_name', 'mana_cost',
       'rarity_name', 'type', 'oracle_text',  'power', 'toughness', 'kw_list', 'cmc_bin'], inplace=True)
    
    return keywords_df_cleaned
 

 















    