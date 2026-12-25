from pathlib import Path
from typing import Iterable, Optional
import pickle
import pandas as pd

from data.database import get_connection, get_conn_string
from utils.feature_extraction_utils import (
    extract_cycling_cost,
    extract_draw_count,
    extract_mill_cost,
    extract_numbered_mechanic,
    extract_structure_features,
    extract_token_count,
    extract_ward_cost,
    parse_keywords,
)


def get_last_x_sets(x: int) -> pd.DataFrame:
    from data.card_select_queries import first_query_select_top_N_sets

    conn_string = get_conn_string()

    with get_connection(conn_string) as conn:
        with conn.cursor() as cur:
            cur.execute(first_query_select_top_N_sets, (x,))
            rows = cur.fetchall()
            columns = [desc[0] for desc in cur.description]

    return pd.DataFrame(rows, columns=columns)


def get_last_sets_creatures_stats_keywords_raw(
    x: int,
    remove_duplicates: bool = False,
    last_bin: int = 7,
) -> pd.DataFrame:
    from data.card_select_queries import query_select_last_N_sets_creatures_stats_keywords
    from utils.constants import IRRELEVANT_KEYWORDS

    conn_string = get_conn_string()

    with get_connection(conn_string) as conn:
        with conn.cursor() as cur:
            cur.execute(query_select_last_N_sets_creatures_stats_keywords, (x,))
            rows = cur.fetchall()
            columns = [desc[0] for desc in cur.description]

    card_df = pd.DataFrame(rows, columns=columns)
    return clean_creature_stats_df(
        card_df,
        remove_duplicates=remove_duplicates,
        last_bin=last_bin,
        irrelevant_keywords=IRRELEVANT_KEYWORDS,
    )


def clean_creature_stats_df(
    card_df: pd.DataFrame,
    remove_duplicates: bool = False,
    last_bin: int = 7,
    irrelevant_keywords: Optional[Iterable[str]] = None,
) -> pd.DataFrame:
    """Clean raw creature rows into a modeling-ready DataFrame (works offline or from DB)."""
    from utils.card_preprocessing import make_and_ensure_cmc_bin

    df = card_df.copy()
    if remove_duplicates:
        if "released_at" in df.columns:
            df = df.sort_values("released_at", ascending=False)
        df = df.drop_duplicates(subset=["card_name"], keep="first")

    df["rarity_name"] = df["rarity_name"].astype(str).str.lower()
    allowed_rarities = ["common", "uncommon", "rare", "mythic"]
    df = df[df["rarity_name"].isin(allowed_rarities)].copy()
    df = df[df["cmc"] > 0].copy()

    df = make_and_ensure_cmc_bin(df, last_bin)

    df[["power", "toughness"]] = df[["power", "toughness"]].apply(pd.to_numeric, errors="coerce")
    df = df.dropna(subset=["power", "toughness"]).copy()
    df[["power", "toughness"]] = df[["power", "toughness"]].astype(int)

    if "mana_cost" in df.columns:
        df = df[~df["mana_cost"].fillna("").astype(str).str.contains("X", na=False)].copy()

    if "kw_list" not in df.columns and "keywords" in df.columns:
        df["kw_list"] = df["keywords"].apply(parse_keywords)
    elif "kw_list" in df.columns:
        df["kw_list"] = df["kw_list"].apply(parse_keywords)
    else:
        df["kw_list"] = [[] for _ in range(len(df))]

    if irrelevant_keywords:
        irrel = set(irrelevant_keywords)
        df["kw_list"] = df["kw_list"].apply(lambda kws: [k for k in kws if k not in irrel])

    drop_cols = [c for c in ["keywords", "loyalty", "defense", "released_at", "set_type"] if c in df.columns]
    if drop_cols:
        df = df.drop(columns=drop_cols)

    df["Stats"] = df["power"] + df["toughness"]
    return df.reset_index(drop=True)


def extract_creature_text_features(df: pd.DataFrame) -> pd.DataFrame:
    """Attach structured oracle-text features to a creature DataFrame."""
    out = df.copy()
    oracle = out["oracle_text"].fillna("").astype(str)

    cols = ["has_triggered", "triggered_ct", "has_etb", "etb_ct", "has_activated", "activated_ct"]
    out[cols] = oracle.apply(extract_structure_features).apply(pd.Series)
    out["cycling_n"] = oracle.apply(extract_cycling_cost)
    out["scry_n"] = oracle.apply(extract_numbered_mechanic, name="Scry")
    out["surveil_n"] = oracle.apply(extract_numbered_mechanic, name="Surveil")
    out["draw_n"] = oracle.apply(extract_draw_count)
    out["token_n"] = oracle.apply(extract_token_count)
    ward_parsed = oracle.apply(extract_ward_cost)
    out["ward_mana"] = [w[0] for w in ward_parsed]
    out["ward_other"] = [w[1] for w in ward_parsed]
    mill_parsed = oracle.apply(extract_mill_cost)
    out["mill_n"] = [m[0] for m in mill_parsed]
    out["mill_conditional"] = [m[1] for m in mill_parsed]
    out["has_tapped_ability"] = oracle.apply(lambda x: int("{t}" in x.lower()))
    return out


def get_last_sets_creatures_stats_keywords_training(
    x: int,
    rarities: Optional[list[str]] = None,
    last_bin: int = 7,
    remove_duplicates: bool = False,
) -> pd.DataFrame:
    if rarities is None:
        rarities = ["common"]
    rarities_lower = [r.lower() for r in rarities]

    keywords_df = get_last_sets_creatures_stats_keywords_raw(
        x=x,
        remove_duplicates=remove_duplicates,
        last_bin=last_bin,
    )
    keywords_df = keywords_df[keywords_df["rarity_name"].isin(rarities_lower)].reset_index(drop=True)
    return extract_creature_text_features(keywords_df)


def get_last_sets_creatures_stats_cleaned_keywords_training(
    x: int,
    stat_model_version: str = "1",
    last_bin: int = 7,
    rarities: Optional[list[str]] = None,
    categorical_selection: Optional[list[str]] = None,
    exclude_multykeyword: bool = True,
    models_dir: str = "models/saved",
) -> pd.DataFrame:
    from generation.stats_sampler import get_baseline_stats
    from models.model_utils import load_model_from_disk

    keywords_df_cleaned = get_last_sets_creatures_stats_keywords_training(
        x=x,
        rarities=rarities,
        last_bin=last_bin,
    )

    if exclude_multykeyword:
        keywords_df_cleaned = keywords_df_cleaned[
            keywords_df_cleaned["kw_list"].apply(len) <= 1
        ].reset_index(drop=True)

    if categorical_selection is not None:
        for kw in categorical_selection:
            keywords_df_cleaned[f"kw_{kw}"] = keywords_df_cleaned["kw_list"].apply(lambda kws: int(kw in kws))

    stat_model = load_model_from_disk(
        model_type="stat_model",
        model_version=stat_model_version,
        folder_path=models_dir,
    )

    # Use deterministic baseline instead of noisy random sampling
    keywords_df_cleaned["baseline_cost"] = keywords_df_cleaned.apply(
        lambda row: get_baseline_stats(stat_model, row["rarity_name"], row["cmc_bin"]),
        axis=1,
    )

    drop_cols = [
        c
        for c in [
            "set_name",
            "card_name",
            "mana_cost",
            "rarity_name",
            "type",
            "oracle_text",
            "power",
            "toughness",
            "kw_list",
            "cmc_bin",
        ]
        if c in keywords_df_cleaned.columns
    ]
    return keywords_df_cleaned.drop(columns=drop_cols)


def load_offline_datasets(models_dir: str = "models/saved") -> dict[str, pd.DataFrame]:
    """
    Load offline training datasets so the POC, refit, and tests run without PostgreSQL.
    Prefers an immutable ``raw_offline_snapshot.pkl`` when present so repeated ``--refit``
    runs never destructively overwrite their own source data.
    """
    base = Path(models_dir)
    datasets: dict[str, pd.DataFrame] = {}

    snapshot_path = base / "raw_offline_snapshot.pkl"
    if snapshot_path.exists():
        with open(snapshot_path, "rb") as f:
            snap = pickle.load(f)
        if isinstance(snap, dict):
            for key in ("cards", "creatures", "vanilla_creatures"):
                if key in snap and isinstance(snap[key], pd.DataFrame):
                    datasets[key] = snap[key].copy()

    sources = {
        "cards": base / "primary_model_v1.pkl",
        "creatures": base / "stat_model_v1.pkl",
        "vanilla_creatures": base / "stat_model_enhanced.pkl",
    }
    for name, path in sources.items():
        if name not in datasets and path.exists():
            with open(path, "rb") as f:
                obj = pickle.load(f)
            if isinstance(obj, dict) and "_training_data" in obj and obj["_training_data"] is not None:
                datasets[name] = obj["_training_data"].copy()

    return datasets