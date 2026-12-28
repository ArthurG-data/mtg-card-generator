#!/usr/bin/env python3
"""
MTG Card Generator Offline Proof-of-Concept runner (Phase 1 + Phase 2 + Phase 2.5 + Phase 3 + Phase 4).

Runs completely offline using the datasets bundled in ``models/saved/`` (or
refits all models cleanly with ``--refit``), generates a validated MTG set with
rarity, type hierarchy, tags, CMC, mono/multicolor/colorless identity,
CMC-conditioned color-pie-legal creature keywords & abilities, unbiased
stochastic stat budgeting, size-aware integer Power/Toughness splits,
names/mana costs/rules text, and Phase 4 Limited archetypes, structural subtypes
(Aura/Saga/Equipment/Vehicle), flavor/art prompts, printable card PNGs, and
Magic Set Editor (`.mse-set`) / Scryfall JSON export.

Usage:
    python scripts/run_poc.py --seed 42 --size 249
    python scripts/run_poc.py --seed 42 --theme artifacts_matter --render-gallery docs/distributions/phase4_card_showcase.png
    python scripts/run_poc.py --seed 42 --export-mse out/set.mse-set --export-json out/set.json
    python scripts/run_poc.py --refit --seed 42 --size 249 --output poc_set.csv
"""

from __future__ import annotations

import argparse
import json
import pickle
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

DEFAULT_MODELS_DIR = str(REPO_ROOT / "models" / "saved")

import numpy as np
import pandas as pd

from data.data_loader import clean_creature_stats_df, load_offline_datasets
from generation import arrakis, arrakis_balance, draft_feedback
from generation.archetype_planner import (
    GUILD_PAIRS,
    SET_THEMES,
    apply_phase4_enrichment,
    compute_limited_set_report,
)
from generation.draft_refinement import (
    benchmarks,
    color_evidence,
    corrected_pool,
    load_plan,
    refine,
    update_review,
)
from generation.exporters import (
    export_mse_set,
    export_scryfall_json,
    render_contact_sheet_png,
)
from generation.set_generator import sample_set_with_stats
from generation.validators import validate_generated_set
from models.cmc_model import fit_cmc_model_by_rarity_primary
from models.color_model import fit_color_model
from models.keywords_model import (
    export_cost_tables_csv,
    fit_keyword_model,
    fit_power_level_cost_model,
)
from models.limited_atlas import (
    REFERENCE_SHARE,
    condition_models,
    draw_profile,
    load_atlas,
    sample_roles,
)
from models.mana_cost_model import fit_mana_cost_model
from models.model_utils import (
    _atomic_write_bytes,
    load_model_from_disk,
    save_model_to_disk,
)
from models.rarity_model import RarityModel
from models.stats_model import fit_power_share_models, fit_stats_model
from models.subtype_model import fit_subtype_model
from models.synergy import color_weights, describe_graph, generated_graph, load_graph
from models.type_model import fit_combo_model, fit_primary_model
from mtg_dataclasses.card_models import GeneratedCard
from utils.constants import (
    ALLOWED_COMBOS_BY_PRIMARY,
    ALPHA_STRENGTH_BY_RARITY,
    MAX_TAGS_BY_RARITY,
    TAGS_ORDER,
    type_priority,
)
from utils.data_pipeline import create_training_subset, preprocess_raw_card_data
from utils.feature_extraction_utils import parse_list_field, serialize_list_field


def refit_offline_models(models_dir: str = DEFAULT_MODELS_DIR, version: str = "1") -> dict:
    """
    Load offline datasets (preserving an immutable raw snapshot before writing),
    deduplicate and clean them, refit all models (primary, combo, CMC, color
    identity, colored mana cost, stats, size-aware power/toughness split,
    CMC-conditioned color-pie keywords/abilities, and RidgeCV stat-association
    model), and save them atomically with schema validation.
    """
    print("=" * 70)
    print("REFITTING MTG CARD GENERATOR MODELS FROM OFFLINE DATASETS")
    print("=" * 70)

    datasets = load_offline_datasets(models_dir)
    if "cards" not in datasets or "creatures" not in datasets:
        raise RuntimeError(
            f"Could not load offline datasets from '{models_dir}'. "
            "Expected raw_offline_snapshot.pkl or primary_model_v1.pkl + stat_model_v1.pkl."
        )

    out_dir = Path(models_dir)
    snapshot_path = out_dir / "raw_offline_snapshot.pkl"
    if not snapshot_path.exists():
        _atomic_write_bytes(snapshot_path, pickle.dumps(datasets, protocol=pickle.HIGHEST_PROTOCOL))
        print(f"✓ Preserved immutable raw snapshot at {snapshot_path}")

    raw_cards = datasets["cards"]
    raw_creatures = datasets["creatures"]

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
    color_model = fit_color_model(training_cards)
    mana_cost_model = fit_mana_cost_model(training_cards)
    subtype_model = fit_subtype_model(training_cards)
    stat_model = fit_stats_model(cleaned_creatures, alpha_strength=10.0)
    # Fit P/T split on ALL cleaned creatures (not only 107 near-vanilla cards)
    power_share_model = fit_power_share_models(cleaned_creatures)
    keyword_model = fit_keyword_model(cleaned_creatures)
    cost_model = fit_power_level_cost_model(cleaned_creatures)

    grouped_str = (
        f", grouped-set R2={cost_model['cv_r2_grouped_set']:.3f}"
        if cost_model.get("cv_r2_grouped_set") is not None
        else ""
    )
    print(
        f"Cost model (RidgeCV):      alpha={cost_model['alpha']}, "
        f"5-fold CV R2={cost_model['cv_r2']:.3f} "
        f"(CMC-only={cost_model['cv_r2_cmc_only']:.3f}, +rarity={cost_model['cv_r2_cmc_rarity']:.3f}"
        f"{grouped_str}), MAE={cost_model['cv_mae']:.3f}"
    )
    print(f"Mana cost model:           n={mana_cost_model['n_samples']}, {mana_cost_model['training_summary']}")
    print(f"Subtype model:             n={subtype_model['n_samples']}, counts={subtype_model['counts_summary']}")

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
        color_model,
        model_type="color_model",
        version=version,
        training_df=training_cards,
        file_path=str(out_dir / f"color_model_v{version}.pkl"),
        include_training_data=False,
    )
    save_model_to_disk(
        mana_cost_model,
        model_type="mana_cost_model",
        version=version,
        training_df=training_cards,
        file_path=str(out_dir / f"mana_cost_model_v{version}.pkl"),
        include_training_data=False,
    )
    save_model_to_disk(
        subtype_model,
        model_type="subtype_model",
        version=version,
        training_df=training_cards,
        file_path=str(out_dir / f"subtype_model_v{version}.pkl"),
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
    save_model_to_disk(
        power_share_model,
        model_type="power_share_model",
        version=version,
        training_df=cleaned_creatures,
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

    print("✓ All models refitted and saved atomically.\n")
    return {
        "primary_model": primary_model,
        "combo_model": combo_model,
        "cmc_model": cmc_model,
        "color_model": color_model,
        "mana_cost_model": mana_cost_model,
        "subtype_model": subtype_model,
        "stat_model": stat_model,
        "power_share_model": power_share_model,
        "keyword_model": keyword_model,
        "cost_model": cost_model,
        "training_cards": training_cards,
        "cleaned_creatures": cleaned_creatures,
    }


def load_poc_models(models_dir: str = DEFAULT_MODELS_DIR, version: str = "1") -> dict:
    """Load all saved models from disk with schema validation."""
    primary_model = load_model_from_disk("primary_model", version, folder_path=models_dir)
    combo_model = load_model_from_disk("combo_model", version, folder_path=models_dir)
    cmc_model = load_model_from_disk("cmc_model", version, folder_path=models_dir)
    stat_model = load_model_from_disk("stat_model", version, folder_path=models_dir)

    color_path = Path(models_dir) / f"color_model_v{version}.pkl"
    color_model = (
        load_model_from_disk("color_model", version, folder_path=models_dir)
        if color_path.exists()
        else None
    )

    mana_cost_path = Path(models_dir) / f"mana_cost_model_v{version}.pkl"
    mana_cost_model = (
        load_model_from_disk("mana_cost_model", version, folder_path=models_dir)
        if mana_cost_path.exists()
        else None
    )

    subtype_path = Path(models_dir) / f"subtype_model_v{version}.pkl"
    subtype_model = (
        load_model_from_disk("subtype_model", version, folder_path=models_dir)
        if subtype_path.exists()
        else None
    )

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
        "color_model": color_model,
        "mana_cost_model": mana_cost_model,
        "subtype_model": subtype_model,
        "stat_model": stat_model,
        "power_share_model": power_share_model,
        "keyword_model": keyword_model,
        "cost_model": cost_model,
    }


def write_generated_set_csv(generated_df: pd.DataFrame, out_path: Path) -> None:
    """Write a generated set DataFrame to CSV with lossless JSON serialization for list columns."""
    out_df = generated_df.copy()
    for col in ("type_tags", "colors", "keywords", "abilities"):
        if col in out_df.columns:
            out_df[col] = out_df[col].apply(serialize_list_field)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_df.to_csv(out_path, index=False)


def print_poc_summary(
    generated_df: pd.DataFrame,
    validation,
    training_cards: pd.DataFrame | None = None,
    cost_model: dict | None = None,
    show_cards: int = 4,
    limited_report: dict | None = None,
) -> None:
    """Print concise quality metrics, sample creatures, Limited report, and rendered card previews."""
    print("\n" + "=" * 70)
    print("MTG CARD GENERATOR SUMMARY (PHASE 1 + 2 + 2.5 + 3 + 4)")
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
    is_creature = generated_df["primary_type"] == "Creature"
    if "type_tags" in generated_df.columns:
        is_creature = is_creature | generated_df["type_tags"].apply(lambda t: "Creature" in parse_list_field(t))
    creatures = generated_df[is_creature & generated_df["power"].notna()]

    print(f"\nTotal cards:       {len(generated_df)}")
    print(f"Rarities:          {generated_df['rarity_name'].value_counts().to_dict()}")
    print(f"Primary types:     {generated_df['primary_type'].value_counts().to_dict()}")
    print(f"Avg non-land CMC:  {non_lands['cmc'].mean():.2f}")
    if len(mythic_non_lands) > 0:
        print(f"Avg mythic CMC:    {mythic_non_lands['cmc'].mean():.2f}")
    if len(creatures) > 0:
        abs_diff = (creatures["power"] - creatures["toughness"]).abs()
        pct_ge4 = 100.0 * (abs_diff >= 4).mean()
        msg = (
            f"Creatures:         {len(creatures)} "
            f"(avg P+T={creatures['stats'].mean():.2f}, "
            f"1-drop avg={creatures.loc[creatures['cmc'] == 1, 'stats'].mean():.2f}, "
            f"|P-T|>=4: {pct_ge4:.1f}%)"
            if (creatures["cmc"] == 1).any()
            else f"Creatures:         {len(creatures)} (avg P+T={creatures['stats'].mean():.2f}, |P-T|>=4: {pct_ge4:.1f}%)"
        )
        print(msg)
        if "color" in creatures.columns:
            c_col = creatures["color"].astype(str)
            mono_p = 100.0 * ((c_col != "C") & (c_col.str.len() == 1)).mean()
            multi_p = 100.0 * (c_col.str.len() > 1).mean()
            cless_p = 100.0 * (c_col == "C").mean()
            print(f"Creature colors:   {mono_p:.1f}% mono, {multi_p:.1f}% multicolor, {cless_p:.1f}% colorless")
        if "keywords" in creatures.columns:
            pct_kw = 100.0 * creatures["keywords"].apply(lambda xs: len(xs) > 0).mean()
            pct_ab = 100.0 * creatures["abilities"].apply(lambda xs: len(xs) > 0).mean()
            print(f"Creature kits:     {pct_kw:.1f}% with keywords, {pct_ab:.1f}% with abilities")

    if cost_model is not None:
        ablation = ""
        if "cv_r2_cmc_only" in cost_model:
            ablation = (
                f" [CMC={cost_model['cv_r2_cmc_only']:.3f} -> "
                f"+rarity={cost_model['cv_r2_cmc_rarity']:.3f} -> "
                f"full={cost_model['cv_r2']:.3f}]"
            )
        print(
            f"Cost model fit:    5-fold CV R2={cost_model['cv_r2']:.3f}{ablation}, "
            f"MAE={cost_model['cv_mae']:.3f} (n={cost_model['n_samples']})"
        )

    if limited_report is not None:
        print(f"\nPhase 4 Limited Set Report (Theme: {limited_report['theme']} — Plane of {limited_report['plane_name']}):")
        print(f"  Subtypes:        {limited_report['subtype_counts']}")
        print(
            f"  Signposts:       {limited_report['signpost_count']} "
            f"(guilds: {', '.join(limited_report['signpost_guilds_covered']) or 'none'})"
        )
        print(f"  Creature curve:  {limited_report['creature_curve']}")
        print(
            f"  Format health:   removal={limited_report['removal_count']}, "
            f"fixing_lands={limited_report['fixing_land_count']}, "
            f"flavor_coverage={100.0 * limited_report['flavor_text_coverage']:.1f}%"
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

    print("\nSample generated creatures (first 10):")
    sample_cols = (
        ["card_name", "mana_cost", "rarity_name", "power", "toughness"]
        if "card_name" in generated_df.columns
        else ["rarity_name", "color", "cmc", "power", "toughness"]
    )
    if "keywords" in generated_df.columns:
        sample_cols += ["keywords", "abilities"]
    sample_src = creatures if len(creatures) > 0 else generated_df
    print(sample_src[sample_cols].head(10).to_string(index=False))

    if show_cards > 0 and "card_name" in generated_df.columns:
        print(f"\nRendered Card Previews (sample {show_cards}):")
        picks = []
        selectors = [
            generated_df[(generated_df["primary_type"] == "Creature") & (generated_df["rarity_name"].isin(["rare", "mythic"]))],
            generated_df[generated_df["color"].astype(str).str.len() >= 2],
            generated_df[generated_df["primary_type"].isin(["Instant", "Sorcery"])],
            generated_df[generated_df["primary_type"].isin(["Planeswalker", "Enchantment", "Artifact", "Land"])],
        ]
        seen_idx: set = set()
        for sel in selectors:
            for idx in sel.index:
                if idx not in seen_idx:
                    seen_idx.add(idx)
                    picks.append(generated_df.loc[idx])
                    break
        for idx in generated_df.index:
            if len(picks) >= show_cards:
                break
            if idx not in seen_idx:
                seen_idx.add(idx)
                picks.append(generated_df.loc[idx])
        for row in picks[:show_cards]:
            print(GeneratedCard.from_row(row).render_text_card())


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the MTG Card Generator (Phase 1 + 2 + 2.5 + 3 + 4).")
    parser.add_argument("--size", type=int, default=249, help="Number of cards to generate (default: 249)")
    parser.add_argument("--seed", type=int, default=42, help="Random seed (default: 42)")
    parser.add_argument("--set-name", type=str, default=None, help="Generated set name")
    parser.add_argument("--set-code", type=str, default=None, help="3-letter set code for exports & frames")
    parser.add_argument(
        "--theme",
        type=str,
        default="classic_core",
        choices=sorted([*SET_THEMES, "arrakis"]),
        help="Phase 4 Limited set theme (default: classic_core)",
    )
    parser.add_argument("--three-color", nargs="+", metavar="WBG",
                        help="Limit three-color nonland draws to these combinations, e.g. WBG WUR")
    parser.add_argument("--auto-balance", action="store_true", help="Test Arrakis support swaps in simulated drafts")
    parser.add_argument("--balance-pods", type=int, help="Search pods per trial (default 1024, validation uses 4x)")
    parser.add_argument("--balance-rounds", type=int, help="Maximum support swaps (default 5)")
    parser.add_argument("--balance-target", type=float, help="Minimum desired independent plan rate (default 0.70)")
    parser.add_argument("--draft-plan", choices=["arrakis"], help="Use contemporary draft calibration and revise weak slots")
    parser.add_argument("--references", nargs="+", metavar="CODE",
                        help="Condition type and mana sampling on historical draft/play products")
    parser.add_argument("--reference-share", type=float, help="Fraction assigned directly to references (0–1, default 0.60)")
    parser.add_argument("--profile-seed", type=int, help="Historical profile seed (defaults to --seed)")
    parser.add_argument("--profile-out", type=Path, help="Save sampled historical weights, features and model probabilities")
    parser.add_argument("--role-analogue", metavar="CODE:LINK",
                        help="Include an advisory two-role budget in --profile-out, e.g. MKM:Clues")
    parser.add_argument("--no-phase4", action="store_true", help="Skip Phase 4 enrichment (archetypes/subtypes/flavor)")
    parser.add_argument(
        "--models-dir",
        type=str,
        default=DEFAULT_MODELS_DIR,
        help="Directory containing saved models (defaults to <repo>/models/saved)",
    )
    parser.add_argument("--refit", action="store_true", help="Refit and overwrite models from offline data first")
    parser.add_argument("--output", type=str, default=None, help="Optional CSV output path for the generated set")
    parser.add_argument("--export-mse", type=str, default=None, help="Optional path to export a Magic Set Editor (.mse-set) archive")
    parser.add_argument("--budget-out", type=Path, help="Write a separate per-slot design history and creature stat audit")
    parser.add_argument("--color-budget", action="store_true",
                        help="Sample common and uncommon bodies by color and mana price, discounting power above four")
    parser.add_argument("--creature-budget", action="store_true",
                        help="Build common and uncommon creature bodies from one year-aware P+T budget")
    parser.add_argument("--rules-budget", action="store_true",
                        help="Enable creature budgets with experimental rules, quantity and flying color prices")
    parser.add_argument("--effect-budget", action="store_true",
                        help="Choose affordable draw, token and counter effects for unpaired creature abilities")
    parser.add_argument("--budget-premium", nargs="+", metavar="RARITY=POINTS",
                        help="Also build rare or mythic creatures, from a common budget plus these points, e.g. rare=1")
    parser.add_argument("--export-json", type=str, default=None, help="Optional path to export a Scryfall-compatible JSON file")
    parser.add_argument("--render-gallery", type=str, default=None, help="Optional path to render a printable PNG card showcase gallery")
    parser.add_argument("--show-cards", type=int, default=4, help="Number of rendered card previews to display")
    parser.add_argument("--run-report", action="store_true", help="Also run the full offline MTGCardAnalysisReport")
    parser.add_argument("--report-dir", type=str, default="poc_report", help="Output directory when --run-report is set")
    args = parser.parse_args()

    builder = None
    if args.effect_budget:
        args.rules_budget = True
    if args.rules_budget:
        args.creature_budget = True
    if args.color_budget:
        if args.creature_budget or args.budget_premium:
            parser.error("--color-budget replaces the other creature budget modes and does not use premiums")
        from generation.color_budget import ColorBudget

        builder = ColorBudget()
    if args.budget_premium and not args.creature_budget:
        parser.error("--budget-premium requires --creature-budget")
    if args.creature_budget:
        from generation.budget_builder import BudgetBuilder
        from models.creature_size import CURRENT
        from models.rules_budget import RULES

        try:
            premiums = {k: float(v) for k, v in (p.split("=") for p in args.budget_premium or [])}
            if args.effect_budget:
                from generation.effect_budget import EffectBudget
                builder = EffectBudget(premiums=premiums)
            else:
                builder = BudgetBuilder(premiums=premiums, setting=RULES if args.rules_budget else CURRENT)
        except ValueError as exc:
            parser.error(f"Budget: {exc}")

    audit = None
    if args.budget_out:
        from generation.budget_trace import BudgetTrace

        if any(args.budget_out.resolve() == Path(path).resolve() for path in
               (args.export_json, args.output, args.profile_out, args.export_mse, args.render_gallery) if path):
            parser.error("--budget-out needs a separate output file")
        audit = BudgetTrace()

    tuning = {k: v for k, v in (("pods", args.balance_pods), ("rounds", args.balance_rounds),
                                ("target", args.balance_target)) if v is not None}
    if tuning and not args.auto_balance:
        parser.error("Balance settings require --auto-balance")
    if args.auto_balance and (args.theme != "arrakis" or args.no_phase4):
        parser.error("--auto-balance requires --theme arrakis with Phase 4 signposts")
    if tuning.get("pods", 1) < 1 or tuning.get("rounds", 1) < 1 or not 0 < tuning.get("target", 1) <= 1:
        parser.error("Choose positive pods and rounds and a target in (0, 1]")

    template = None
    theme = args.theme
    if theme == "arrakis":
        args.draft_plan = "arrakis"
        try:
            template = arrakis.load_template(RarityModel().calculate_rarity_counts(args.size), args.three_color)
        except ValueError as exc:
            parser.error(str(exc))
        theme = arrakis.theme_config(template)
    args.set_name = args.set_name or ("Arrakis" if template else "POC_SET")
    args.set_code = args.set_code or ("ARX" if template else "POC")
    if args.three_color and not (args.references or args.draft_plan):
        parser.error("--three-color requires --references or --draft-plan")
    if args.draft_plan:
        plan, quality = load_plan(args.draft_plan)
        args.references = args.references or plan["references"]
    if not args.references and any(
        opt is not None for opt in (args.profile_out, args.profile_seed, args.reference_share, args.role_analogue)
    ):
        parser.error("Profile options require --references")
    if args.role_analogue and not args.profile_out:
        parser.error("--role-analogue requires --profile-out")
    rarity_counts = RarityModel().calculate_rarity_counts(args.size)
    profile = None
    triple_weights = None
    if args.references:
        atlas = load_atlas()
        seed = args.profile_seed if args.profile_seed is not None else args.seed
        try:
            share = REFERENCE_SHARE if args.reference_share is None else args.reference_share
            profile = draw_profile(atlas, args.references, seed, share)
            if args.profile_out or args.three_color:
                graph = load_graph()
                if args.profile_out:
                    profile["synergy"] = describe_graph(graph, profile["references"], GUILD_PAIRS)
                if args.three_color and not template:
                    triple_weights = color_weights(graph, profile, args.three_color)
                    profile["three_color_probabilities"] = triple_weights
            if args.role_analogue:
                profile["roles"] = sample_roles(atlas, args.role_analogue, rarity_counts, seed)
        except ValueError as e:
            parser.error(str(e))

    if args.refit:
        bundle = refit_offline_models(models_dir=args.models_dir)
        training_cards = bundle["training_cards"]
    else:
        bundle = load_poc_models(models_dir=args.models_dir)
        training_cards = bundle["primary_model"].get("_training_data")

    if args.draft_plan:
        report = {"plan": plan, "benchmarks": benchmarks(atlas, plan, quality),
                  "historical_evidence": quality["metrics"]}
        report["color_evidence"] = color_evidence(profile["references"])
        profile["draft_quality"] = report
        atlas = corrected_pool(atlas, plan, quality)
    if profile is not None:
        bundle["primary_model"], bundle["cmc_model"] = condition_models(
            atlas, profile, bundle["primary_model"], bundle["cmc_model"]
        )
        print(f"Historical references {', '.join(profile['references'])} · profile seed {profile['profile_seed']}")
        if args.role_analogue:
            print(f"Advisory role budget {args.role_analogue} (does not change card text)")
    rng = np.random.default_rng(args.seed)

    sampling = {
        "rarity_counts": rarity_counts,
        "primary_model": bundle["primary_model"],
        "combo_models": bundle["combo_model"],
        "cmc_model": bundle["cmc_model"],
        "stats_model": bundle["stat_model"],
        "power_share_config": bundle["power_share_model"],
        "keyword_model": bundle["keyword_model"],
        "cost_model": bundle["cost_model"],
        "color_model": bundle["color_model"],
        "mana_cost_model": bundle["mana_cost_model"],
        "set_name": args.set_name,
    }
    if template:
        profile["arrakis"] = arrakis.describe(template)
        sampling["color_caps"] = {"common": 1, "uncommon": 1, "rare": 2, "mythic": 2}
    if audit:
        sampling["trace_budget"] = True
    if builder:
        sampling["budget_builder"] = builder
    generated_df = sample_set_with_stats(**sampling, rng=rng, triple_weights=triple_weights)
    budgeted = generated_df.attrs.pop("creature_budget", {})
    if audit:
        audit.capture("sample", generated_df)
    refinement = None
    if args.draft_plan or audit:
        def refinement(cards):
            if audit and not args.no_phase4:
                audit.capture("subtypes", cards)
            if not args.draft_plan:
                return cards
            if template:
                cards = arrakis.reserve(cards, template)
                if audit:
                    audit.capture("reserve", cards)
            cards = refine(cards, plan, quality, report, args.seed, sampling)
            if audit:
                audit.capture("refine", cards)
            if template:
                cards = arrakis_balance.balance(cards, template, profile["arrakis"], args.seed, report["review"])
                if audit:
                    audit.capture("support", cards)
                if args.auto_balance:
                    cards = draft_feedback.balance(cards, template, profile["arrakis"], args.seed, **tuning)
                    if audit:
                        audit.capture("feedback", cards)
                update_review(cards, plan, quality, report)
            return cards
        if args.no_phase4:
            generated_df = refinement(generated_df)

    limited_report = None
    if not args.no_phase4:
        subtype_model = bundle.get("subtype_model")
        if subtype_model is None and training_cards is not None and not training_cards.empty:
            subtype_model = fit_subtype_model(training_cards)
        generated_df = apply_phase4_enrichment(
            generated_df,
            theme=theme,
            refine_cards=refinement,
            subtype_model=subtype_model,
            rng=rng,
            max_tags_by_rarity=MAX_TAGS_BY_RARITY,
        )
        if template:
            generated_df = arrakis.finish(generated_df, template)
        limited_report = compute_limited_set_report(generated_df, theme=theme)

    if audit:
        budget_settings = {}
        if args.color_budget:
            budget_settings = {"year": builder.year, "setting": "color", "outcomes": budgeted}
        elif builder:
            budget_settings = {"year": builder.year, "premiums": builder.premiums,
                               "setting": builder.sizes.setting}
            if args.effect_budget:
                budget_settings["effect_selection"] = True
        budget_report = audit.finish(generated_df, {
            "card_seed": args.seed, "profile_seed": seed if args.references else None,
            "theme": args.theme, "model_version": "1", "references": args.references,
            "auto_balance": args.auto_balance, "tuning": tuning,
            "reference_share": profile["reference_share"] if args.references else None,
            "draft_plan": args.draft_plan, "three_color": args.three_color,
            "phase4": not args.no_phase4, "set_code": args.set_code, "size": args.size,
            **({"creature_budget": budget_settings} if builder else {}),
        })
        generated_df = generated_df.drop(columns="_stat_trace")

    validation = validate_generated_set(
        generated_df,
        expected_rarity_counts=rarity_counts,
        max_tags_by_rarity=MAX_TAGS_BY_RARITY,
        require_synthesis=True,
    )
    print_poc_summary(
        generated_df,
        validation,
        training_cards=training_cards,
        cost_model=bundle["cost_model"],
        show_cards=args.show_cards,
        limited_report=limited_report,
    )

    if builder:
        kept = ", ".join(f"{n} {k.replace('_', ' ')}" for k, n in sorted(budgeted.items()) if k != "built")
        print(f"Creature budgets built {budgeted.get('built', 0)} first-draft bodies. Kept the usual body for {kept or 'none'}.")
    if args.draft_plan:
        print(f"Draft refinement changed {len(report['changes'])} slots. Review flags on {len(report['review'])} cards.")
    if template:
        summary = profile["arrakis"]["balance"]
        final = summary["after"]
        print(f"Arrakis added {len(summary['changes'])} support designs. "
              f"Spice deviations {final['spice_deviation']}. Pair shortages {final['shortages']}.")
    if args.auto_balance:
        feedback = profile["arrakis"]["feedback"]
        print(f"Draft search stopped at {feedback['stop']}. Applied {len(feedback['changes'])} swaps.")
        if "validation" in feedback:
            check = feedback["validation"]
            if check["rejected"]:
                print(f"Reverted proposed swaps due to {check['rejected']}.")
            else:
                for pair in sorted({c["pair"] for c in feedback["changes"]}):
                    print(f"{pair} independent plans in {check['pods']} fresh pods "
                          f"{check['before'][pair]['independent_plan']:.1%} → "
                          f"{check['proposed'][pair]['independent_plan']:.1%}")
            below = check["final_below_target"]
            if below is not None:
                print(f"Final pairs below {feedback['target']:.1%} in fresh drafts "
                      f"({', '.join(below) or 'none'}).")
    if profile is not None and args.profile_out:
        profile["generated_synergy"] = generated_graph(generated_df, GUILD_PAIRS)
        profile["card_seed"] = args.seed
        profile["rarities"] = rarity_counts
        profile["type_probabilities"] = bundle["primary_model"]["posterior_mean"].to_dict("index")
        profile["mana_probabilities"] = {
            f"{rarity}/{primary}": row.to_dict()
            for (rarity, primary), row in bundle["cmc_model"]["posterior_mean"].iterrows()
        }
        profile["generated_type_counts"] = pd.crosstab(
            generated_df["rarity_name"], generated_df["primary_type"]
        ).to_dict("index")
        profile["valid"] = bool(validation.is_valid)
        _atomic_write_bytes(args.profile_out, (json.dumps(profile, indent=2, allow_nan=False) + "\n").encode())

    if audit:
        _atomic_write_bytes(args.budget_out, (json.dumps(budget_report, indent=2, allow_nan=False) + "\n").encode())
    if args.output:
        out_path = Path(args.output)
        write_generated_set_csv(generated_df, out_path)
        print(f"\n✓ Saved generated set CSV to {out_path}")

    if args.export_mse:
        mse_path = export_mse_set(
            generated_df,
            output_path=args.export_mse,
            set_name=args.set_name,
            set_code=args.set_code,
        )
        print(f"✓ Exported Magic Set Editor archive to {mse_path}")

    if args.export_json:
        json_path = export_scryfall_json(
            generated_df,
            output_path=args.export_json,
            set_name=args.set_name,
            set_code=args.set_code,
        )
        print(f"✓ Exported Scryfall-compatible JSON to {json_path}")

    if args.render_gallery:
        gallery_path = render_contact_sheet_png(
            generated_df,
            output_path=args.render_gallery,
            set_code=args.set_code,
        )
        print(f"✓ Rendered printable card showcase PNG to {gallery_path}")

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
