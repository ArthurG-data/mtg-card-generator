#!/usr/bin/env python3
"""
Phase 1 Proof-of-Concept runner for mtg-card-generator.

Runs completely offline using the datasets bundled in ``models/saved/`` (or
refits all models cleanly with ``--refit``), generates a validated MTG set with
rarity, type hierarchy, tags, CMC, color, and integer creature Power/Toughness,
and prints distribution health checks plus sample cards.

Usage:
    python scripts/run_poc.py --seed 42 --size 249
    python scripts/run_poc.py --refit --seed 42 --size 249 --output poc_set.csv
    python scripts/run_poc.py --run-report --report-dir poc_report
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import numpy as np
import pandas as pd

from data.data_loader import clean_creature_stats_df, load_offline_datasets
from generation.set_generator import sample_set_with_stats
from generation.validators import validate_generated_set
from models.cmc_model import fit_cmc_model_by_rarity_primary
from models.keywords_model import (
    export_cost_tables_csv,
    fit_keyword_model,
    fit_power_level_cost_model,
)
from models.model_utils import load_model_from_disk, save_model_to_disk
from models.rarity_model import RarityModel
from models.stats_model import fit_power_share_models, fit_stats_model
from models.type_model import fit_combo_model, fit_primary_model
from utils.constants import (
    ALLOWED_COMBOS_BY_PRIMARY,
    ALPHA_STRENGTH_BY_RARITY,
    MAX_TAGS_BY_RARITY,
    TAGS_ORDER,
    type_priority,
)
from utils.data_pipeline import create_training_subset, preprocess_raw_card_data


def refit_offline_models(models_dir: str = "models/saved", version: str = "1") -> dict:
    """
    Extract embedded offline datasets, deduplicate and clean them, refit all
    Phase 1 & Phase 2 models (primary, combo, CMC, stats, power-share,
    color-pie keywords/abilities, and RidgeCV stat-cost model), and save them
    with schema validation.
    """
    print("=" * 70)
    print("REFITTING PHASE 1 & PHASE 2 MODELS FROM OFFLINE DATASETS")
    print("=" * 70)

    datasets = load_offline_datasets(models_dir)
    if "cards" not in datasets or "creatures" not in datasets:
        raise RuntimeError(
            f"Could not load offline datasets from '{models_dir}'. "
            "Expected primary_model_v1.pkl and stat_model_v1.pkl with embedded _training_data."
        )

    raw_cards = datasets["cards"]
    raw_creatures = datasets["creatures"]
    vanilla_creatures = datasets.get("vanilla_creatures")

    print(f"Raw card rows loaded:      {len(raw_cards)}")
    preprocessed_cards = preprocess_raw_card_data(raw_cards, type_priority, exclude_basic_lands=True)
    training_cards = create_training_subset(
        preprocessed_cards,
        allowed_combos_by_primary=ALLOWED_COMBOS_BY_PRIMARY,
        max_tags_by_rarity=MAX_TAGS_BY_RARITY,
        tags_order=TAGS_ORDER,
    )
    print(f"Deduplicated card rows:    {len(preprocessed_cards)}")
    print(f"Filtered training cards:   {len(training_cards)}")

    cleaned_creatures = clean_creature_stats_df(raw_creatures, remove_duplicates=True, last_bin=7)
    print(f"Raw creature rows loaded:  {len(raw_creatures)}")
    print(f"Cleaned creature rows:     {len(cleaned_creatures)}")

    primary_model = fit_primary_model(training_cards)
    combo_model = fit_combo_model(
        training_cards,
        allowed_combos_by_primary=ALLOWED_COMBOS_BY_PRIMARY,
        alpha_strength=80.0,
        max_tags_by_rarity=MAX_TAGS_BY_RARITY,
    )
    cmc_model = fit_cmc_model_by_rarity_primary(
        training_cards,
        last_cmc_bin=6,
        alpha_strength_by_rarity=ALPHA_STRENGTH_BY_RARITY,
    )
    stat_model = fit_stats_model(cleaned_creatures, alpha_strength=10.0)

    power_share_source = (
        vanilla_creatures if vanilla_creatures is not None and "color" in vanilla_creatures.columns else None
    )
    power_share_model = fit_power_share_models(power_share_source) if power_share_source is not None else None

    keyword_model = fit_keyword_model(cleaned_creatures)
    cost_model = fit_power_level_cost_model(cleaned_creatures)
    print(
        f"Cost model (RidgeCV):      alpha={cost_model['alpha']}, "
        f"5-fold CV R2={cost_model['cv_r2']:.3f}, MAE={cost_model['cv_mae']:.3f}"
    )

    out_dir = Path(models_dir)
    save_model_to_disk(
        primary_model,
        model_type="primary_model",
        version=version,
        training_df=training_cards,
        file_path=str(out_dir / f"primary_model_v{version}.pkl"),
        include_training_data=True,
    )
    save_model_to_disk(
        combo_model,
        model_type="combo_model",
        version=version,
        training_df=training_cards,
        file_path=str(out_dir / f"combo_model_v{version}.pkl"),
        include_training_data=False,
    )
    save_model_to_disk(
        cmc_model,
        model_type="cmc_model",
        version=version,
        training_df=training_cards,
        file_path=str(out_dir / f"cmc_model_v{version}.pkl"),
        include_training_data=False,
    )
    save_model_to_disk(
        stat_model,
        model_type="stat_model",
        version=version,
        training_df=cleaned_creatures,
        file_path=str(out_dir / f"stat_model_v{version}.pkl"),
        include_training_data=True,
    )
    if power_share_model is not None:
        save_model_to_disk(
            power_share_model,
            model_type="power_share_model",
            version=version,
            training_df=power_share_source,
            file_path=str(out_dir / f"power_share_model_v{version}.pkl"),
            include_training_data=False,
        )
    save_model_to_disk(
        keyword_model,
        model_type="keyword_model",
        version=version,
        training_df=cleaned_creatures,
        file_path=str(out_dir / f"keyword_model_v{version}.pkl"),
        include_training_data=False,
    )
    save_model_to_disk(
        cost_model,
        model_type="power_level_cost_model",
        version=version,
        training_df=cleaned_creatures,
        file_path=str(out_dir / f"power_level_cost_model_v{version}.pkl"),
        include_training_data=False,
    )
    export_cost_tables_csv(cost_model, models_dir=models_dir)

    print("✓ All Phase 1 & Phase 2 models refitted and saved.\n")
    return {
        "primary_model": primary_model,
        "combo_model": combo_model,
        "cmc_model": cmc_model,
        "stat_model": stat_model,
        "power_share_model": power_share_model,
        "keyword_model": keyword_model,
        "cost_model": cost_model,
        "training_cards": training_cards,
        "cleaned_creatures": cleaned_creatures,
    }


def load_poc_models(models_dir: str = "models/saved", version: str = "1") -> dict:
    """Load all saved Phase 1 & Phase 2 models from disk with schema validation."""
    primary_model = load_model_from_disk("primary_model", version, folder_path=models_dir)
    combo_model = load_model_from_disk("combo_model", version, folder_path=models_dir)
    cmc_model = load_model_from_disk("cmc_model", version, folder_path=models_dir)
    stat_model = load_model_from_disk("stat_model", version, folder_path=models_dir)

    power_share_path = Path(models_dir) / f"power_share_model_v{version}.pkl"
    power_share_model = (
        load_model_from_disk("power_share_model", version, folder_path=models_dir, validate=False)
        if power_share_path.exists()
        else None
    )

    kw_path = Path(models_dir) / f"keyword_model_v{version}.pkl"
    keyword_model = (
        load_model_from_disk("keyword_model", version, folder_path=models_dir)
        if kw_path.exists()
        else None
    )

    cost_path = Path(models_dir) / f"power_level_cost_model_v{version}.pkl"
    cost_model = (
        load_model_from_disk("power_level_cost_model", version, folder_path=models_dir)
        if cost_path.exists()
        else None
    )

    return {
        "primary_model": primary_model,
        "combo_model": combo_model,
        "cmc_model": cmc_model,
        "stat_model": stat_model,
        "power_share_model": power_share_model,
        "keyword_model": keyword_model,
        "cost_model": cost_model,
    }


def print_poc_summary(
    generated_df: pd.DataFrame,
    validation,
    training_cards: pd.DataFrame | None = None,
    cost_model: dict | None = None,
) -> None:
    """Print concise quality metrics and sample generated cards."""
    print("\n" + "=" * 70)
    print("MTG CARD GENERATOR POC SUMMARY (PHASE 1 + PHASE 2)")
    print("=" * 70)
    print(f"Validation passed: {validation.is_valid}")
    if validation.errors:
        for err in validation.errors:
            print(f"  ERROR: {err}")
    if validation.warnings:
        for warn in validation.warnings:
            print(f"  WARN:  {warn}")

    is_land = generated_df["primary_type"] == "Land"
    non_lands = generated_df[~is_land]
    mythic_non_lands = non_lands[non_lands["rarity_name"] == "mythic"]
    creatures = generated_df[generated_df["power"].notna()]

    print(f"\nTotal cards:       {len(generated_df)}")
    print(f"Rarities:          {generated_df['rarity_name'].value_counts().to_dict()}")
    print(f"Primary types:     {generated_df['primary_type'].value_counts().to_dict()}")
    print(f"Avg non-land CMC:  {non_lands['cmc'].mean():.2f}")
    if len(mythic_non_lands) > 0:
        print(f"Avg mythic CMC:    {mythic_non_lands['cmc'].mean():.2f}")
    if len(creatures) > 0:
        msg = (
            f"Creatures:         {len(creatures)} "
            f"(avg P/T total={creatures['stats'].mean():.2f}, "
            f"1-drop avg={creatures.loc[creatures['cmc'] == 1, 'stats'].mean():.2f})"
            if (creatures["cmc"] == 1).any()
            else f"Creatures:         {len(creatures)} (avg P/T total={creatures['stats'].mean():.2f})"
        )
        print(msg)
        if "keywords" in creatures.columns:
            pct_kw = 100.0 * creatures["keywords"].apply(lambda xs: len(xs) > 0).mean()
            pct_ab = 100.0 * creatures["abilities"].apply(lambda xs: len(xs) > 0).mean()
            print(f"Creature kits:     {pct_kw:.1f}% with keywords, {pct_ab:.1f}% with abilities")

    if cost_model is not None:
        print(
            f"Cost model fit:    5-fold CV R2={cost_model['cv_r2']:.3f}, "
            f"MAE={cost_model['cv_mae']:.3f} (n={cost_model['n_samples']})"
        )

    if training_cards is not None and not training_cards.empty:
        tr_non_land = training_cards[training_cards["primary_type"] != "Land"]
        tr_mythic = tr_non_land[tr_non_land["rarity_name"] == "mythic"]
        print("\nTraining baseline comparison (deduplicated, non-basic):")
        print(f"  Training avg non-land CMC: {tr_non_land['cmc'].mean():.2f}")
        if len(tr_mythic) > 0:
            print(f"  Training avg mythic CMC:   {tr_mythic['cmc'].mean():.2f}")
        tr_land_pct = 100.0 * (training_cards["primary_type"] == "Land").mean()
        gen_land_pct = 100.0 * is_land.mean()
        print(f"  Land share: training={tr_land_pct:.1f}% vs generated={gen_land_pct:.1f}%")

    print("\nSample generated creatures (first 12):")
    sample_cols = ["rarity_name", "color", "cmc", "power", "toughness"]
    if "keywords" in generated_df.columns:
        sample_cols += ["keywords", "abilities", "kit_stat_cost"]
    sample_src = creatures if len(creatures) > 0 else generated_df
    print(sample_src[sample_cols].head(12).to_string(index=False))


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the MTG Card Generator POC (Phase 1 + Phase 2).")
    parser.add_argument("--size", type=int, default=249, help="Number of cards to generate (default: 249)")
    parser.add_argument("--seed", type=int, default=42, help="Random seed (default: 42)")
    parser.add_argument("--set-name", type=str, default="POC_SET", help="Generated set name")
    parser.add_argument("--models-dir", type=str, default="models/saved", help="Directory containing saved models")
    parser.add_argument("--refit", action="store_true", help="Refit and overwrite models from offline data first")
    parser.add_argument("--output", type=str, default=None, help="Optional CSV output path for the generated set")
    parser.add_argument("--run-report", action="store_true", help="Also run the full offline MTGCardAnalysisReport")
    parser.add_argument("--report-dir", type=str, default="poc_report", help="Output directory when --run-report is set")
    args = parser.parse_args()

    if args.refit:
        bundle = refit_offline_models(models_dir=args.models_dir)
        training_cards = bundle["training_cards"]
    else:
        bundle = load_poc_models(models_dir=args.models_dir)
        training_cards = bundle["primary_model"].get("_training_data")

    rarity_model = RarityModel()
    rarity_counts = rarity_model.calculate_rarity_counts(args.size)
    rng = np.random.default_rng(args.seed)

    generated_df = sample_set_with_stats(
        rarity_counts=rarity_counts,
        primary_model=bundle["primary_model"],
        combo_models=bundle["combo_model"],
        cmc_model=bundle["cmc_model"],
        stats_model=bundle["stat_model"],
        power_share_config=bundle["power_share_model"],
        keyword_model=bundle["keyword_model"],
        cost_model=bundle["cost_model"],
        set_name=args.set_name,
        rng=rng,
    )

    validation = validate_generated_set(
        generated_df,
        expected_rarity_counts=rarity_counts,
        max_tags_by_rarity=MAX_TAGS_BY_RARITY,
    )
    print_poc_summary(
        generated_df,
        validation,
        training_cards=training_cards,
        cost_model=bundle["cost_model"],
    )

    if args.output:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        generated_df.to_csv(out_path, index=False)
        print(f"\n✓ Saved generated set to {out_path}")

    if args.run_report:
        from pipelines.MTGCardAnalysisReport import MTGCardAnalysisReport

        if training_cards is None:
            datasets = load_offline_datasets(args.models_dir)
            training_cards = datasets["cards"]
        report = MTGCardAnalysisReport(random_seed=args.seed, output_dir=args.report_dir)
        report.load_and_preprocess_data(raw_df=training_cards)
        report.analyze_distributions(save_plots=True)
        report.train_models()
        report.validate_models(save_plots=True)
        report.generate_sample_set(n_cards=args.size)
        report.compare_sets(save_plots=True)
        report.generate_report(output_dir=args.report_dir, save_plots=True)

    return 0 if validation.is_valid else 1


if __name__ == "__main__":
    raise SystemExit(main())
