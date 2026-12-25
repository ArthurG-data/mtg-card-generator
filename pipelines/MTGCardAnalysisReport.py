from datetime import datetime
from pathlib import Path
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


class MTGCardAnalysisReport:
    """Complete MTG Card Analysis and Report Generation Pipeline."""

    def __init__(self, sets_to_import=10, random_seed=42, output_dir="mtg_analysis_report"):
        self.sets_to_import = sets_to_import
        self.rng = np.random.default_rng(random_seed)
        self.output_dir = Path(output_dir)
        self.raw_df = None
        self.preprocessed_df = None
        self.training_subset = None
        self.train_df = None
        self.primary_model = None
        self.combo_models = None
        self.cmc_model = None
        self.generated_set = None
        self.validation_result = None
        self.rarity_distribution = None

        self.report_sections = []
        self.figures = []

    def load_and_preprocess_data(self, raw_df: pd.DataFrame | None = None, exclude_basic_lands: bool = True):
        """Step 1: Load and preprocess raw MTG card data (from Postgres or an offline DataFrame)."""
        print("=" * 60)
        print("STEP 1: DATA LOADING AND PREPROCESSING")
        print("=" * 60)

        from utils.constants import ALLOWED_COMBOS_BY_PRIMARY, MAX_TAGS_BY_RARITY, TAGS_ORDER, type_priority
        from utils.data_pipeline import create_training_subset, preprocess_raw_card_data

        if raw_df is not None:
            print(f"Using provided DataFrame ({len(raw_df)} raw rows)...")
            self.raw_df = raw_df.copy()
        else:
            from data.data_loader import get_last_x_sets

            print(f"Loading last {self.sets_to_import} MTG sets from database...")
            self.raw_df = get_last_x_sets(self.sets_to_import)

        print("Preprocessing raw card data (deduplicating to one row per card per set)...")
        self.preprocessed_df = preprocess_raw_card_data(
            self.raw_df,
            type_priority,
            exclude_basic_lands=exclude_basic_lands,
        )

        print("Creating training subset...")
        self.training_subset = create_training_subset(
            self.preprocessed_df,
            allowed_combos_by_primary=ALLOWED_COMBOS_BY_PRIMARY,
            max_tags_by_rarity=MAX_TAGS_BY_RARITY,
            tags_order=TAGS_ORDER,
        )

        self.train_df = self.training_subset.copy()

        def count_tags_from_combo_key(combo_key):
            if pd.isna(combo_key) or combo_key == "none":
                return 0
            return combo_key.count("+") + 1

        self.training_subset["tag_count"] = self.training_subset["combo_key"].apply(count_tags_from_combo_key)

        summary = {
            "Raw rows": len(self.raw_df),
            "Deduplicated cards": len(self.preprocessed_df),
            "Training cards": len(self.training_subset),
            "Primary types": sorted(self.preprocessed_df["primary_type"].unique()),
            "Sets included": sorted(self.raw_df["set_name"].unique()) if "set_name" in self.raw_df.columns else "N/A",
        }
        self.report_sections.append(("Data Summary", summary))

        for key, value in summary.items():
            if key not in {"Primary types", "Sets included"}:
                print(f"{key}: {value}")
            else:
                print(f"{key}: {len(value) if isinstance(value, list) else value}")

        print("\n✓ Data loading and preprocessing completed!")
        return self

    def calculate_rarity_distribution(self):
        rarity_counts = self.training_subset["rarity_name"].value_counts().to_dict()
        total_cards = len(self.training_subset)
        self.rarity_distribution = {rarity: count / total_cards for rarity, count in rarity_counts.items()}
        return self.rarity_distribution

    def analyze_distributions(self, save_plots: bool = True):
        """Step 2: Analyze card distributions."""
        print("\n" + "=" * 60)
        print("STEP 2: DISTRIBUTION ANALYSIS")
        print("=" * 60)

        from analysis.distribution_analysis import (
            plot_cmc_distribution,
            plot_primary_type_distribution_heatmap,
            plot_rarity_distribution,
            plot_type_with_tags_distribution_heatmap,
        )

        plots_dir = self.output_dir / "plots"
        if save_plots:
            plots_dir.mkdir(parents=True, exist_ok=True)

        def _path(name: str):
            return str(plots_dir / name) if save_plots else None

        plot_rarity_distribution(self.training_subset, show=False, save_path=_path("rarity_dist.png"))
        plot_primary_type_distribution_heatmap(
            self.training_subset, show=False, save_path=_path("primary_type_dist.png")
        )
        plot_type_with_tags_distribution_heatmap(
            self.training_subset, show=False, save_path=_path("type_tags_dist.png")
        )
        plot_cmc_distribution(self.preprocessed_df, show=False, save_path=_path("cmc_dist.png"))
        plt.close("all")

        rarity_stats = self.training_subset["rarity_name"].value_counts().to_dict()
        primary_stats = self.training_subset["primary_type"].value_counts().to_dict()

        rarities = ["common", "uncommon", "rare", "mythic"]
        tag_stats = {}
        for rarity in rarities:
            subset = self.training_subset[self.training_subset["rarity_name"] == rarity]
            if len(subset) > 0:
                tag_stats[rarity] = {
                    "max_tags": int(subset["tag_count"].max()),
                    "avg_tags": round(float(subset["tag_count"].mean()), 2),
                }

        self.report_sections.append(
            (
                "Distribution Analysis",
                {
                    "Rarity distribution": rarity_stats,
                    "Primary type distribution": primary_stats,
                    "Tag statistics by rarity": tag_stats,
                },
            )
        )
        print("\n✓ Distribution analysis completed!")
        return self

    def train_models(self):
        """Step 3: Train probabilistic models."""
        print("\n" + "=" * 60)
        print("STEP 3: MODEL TRAINING")
        print("=" * 60)

        from models.cmc_model import fit_cmc_model_by_rarity_primary
        from models.type_model import fit_combo_model, fit_primary_model
        from utils.constants import ALLOWED_COMBOS_BY_PRIMARY, ALPHA_STRENGTH_BY_RARITY, MAX_TAGS_BY_RARITY

        self.primary_model = fit_primary_model(self.train_df)
        self.combo_models = fit_combo_model(
            self.train_df,
            alpha_strength=80.0,
            allowed_combos_by_primary=ALLOWED_COMBOS_BY_PRIMARY,
            max_tags_by_rarity=MAX_TAGS_BY_RARITY,
        )
        self.cmc_model = fit_cmc_model_by_rarity_primary(
            self.train_df,
            alpha_strength_by_rarity=ALPHA_STRENGTH_BY_RARITY,
            last_cmc_bin=6,
        )

        model_summary = {
            "Primary model": {
                "rarities": len(self.primary_model["rarities"]),
                "primary_types": len(self.primary_model["primaries"]),
                "total_parameters": len(self.primary_model["rarities"]) * len(self.primary_model["primaries"]),
            },
            "Combo model": {
                "primaries": len(self.combo_models["primaries"]),
                "total_combos": sum(len(combos) for combos in self.combo_models["combos_by_primary"].values()),
            },
            "CMC model": {
                "cmc_bins": len(self.cmc_model["cmc_labels"]),
                "rarity_primary_combinations": len(self.cmc_model["posterior_mean"]),
            },
        }

        self.report_sections.append(("Model Training Summary", model_summary))
        print("\n✓ Model training completed!")
        return self

    def validate_models(self, save_plots: bool = True):
        """Step 4: Validate trained models."""
        print("\n" + "=" * 60)
        print("STEP 4: MODEL VALIDATION")
        print("=" * 60)

        from analysis.comparison_plot import (
            plot_cmc_model_vs_training,
            plot_primary_sampler,
            plot_validate_combo_sampler,
        )
        from analysis.distribution_analysis import plot_cmc_marginal_distributions

        plots_dir = self.output_dir / "plots"
        if save_plots:
            plots_dir.mkdir(parents=True, exist_ok=True)

        def _path(name: str):
            return str(plots_dir / name) if save_plots else None

        plot_primary_sampler(self.primary_model, self.train_df, show=False, save_path=_path("val_primary.png"))
        plot_validate_combo_sampler(
            self.combo_models, self.train_df, n_samples=5000, show=False, save_path=_path("val_combo.png")
        )
        plot_cmc_marginal_distributions(self.cmc_model, show=False, save_path=_path("val_cmc_marginals.png"))
        plot_cmc_model_vs_training(self.cmc_model, self.train_df, show=False, save_path=_path("val_cmc_vs_train.png"))
        plt.close("all")

        print("\n✓ Model validation completed!")
        return self

    def generate_sample_set(self, n_cards=249, rarity_counts=None):
        """Step 5: Generate sample MTG set (without mythic double-ramping)."""
        print("\n" + "=" * 60)
        print("STEP 5: SET GENERATION")
        print("=" * 60)

        from generation import set_generator as sg
        from generation.validators import validate_generated_set
        from models.rarity_model import calculate_rarity_counts_from_data
        from utils.constants import MAX_TAGS_BY_RARITY

        if rarity_counts is None:
            rarity_counts = calculate_rarity_counts_from_data(self.training_subset, n_cards)

        print(f"Generating {sum(rarity_counts.values())} card set...")
        print(f"Rarity distribution: {rarity_counts}")

        self.generated_set = sg.sample_set_with_cmc(
            rarity_counts=rarity_counts,
            primary_model=self.primary_model,
            combo_models=self.combo_models,
            cmc_model=self.cmc_model,
            mythic_ramp_weight=None,
            set_name="GENERATED_SET",
            rng=self.rng,
        )

        self.validation_result = validate_generated_set(
            self.generated_set,
            expected_rarity_counts=rarity_counts,
            max_tags_by_rarity=MAX_TAGS_BY_RARITY,
        )

        gen_summary = {
            "Total cards generated": len(self.generated_set),
            "Validation passed": self.validation_result.is_valid,
            "Rarity distribution": self.generated_set["rarity_name"].value_counts().to_dict(),
            "Primary type distribution": self.generated_set["primary_type"].value_counts().to_dict(),
            "Average CMC": round(float(self.generated_set["cmc"].mean()), 2),
            "Land percentage": round(float((self.generated_set["primary_type"] == "Land").mean() * 100), 1),
        }

        self.report_sections.append(("Generated Set Summary", gen_summary))
        print("\n✓ Set generation completed!")
        return self

    def compare_sets(self, save_plots: bool = True):
        """Step 6: Compare training vs generated sets."""
        print("\n" + "=" * 60)
        print("STEP 6: SET COMPARISON")
        print("=" * 60)

        from analysis.comparison_plot import (
            plot_cmc_statistics_comparison,
            plot_cmc_type_statistics_comparison,
            plot_comparison_primary_type_distribution_set_generator,
            plot_comparison_tag_type_distribution_set_generator,
            plot_mana_curve_compararison_set_generator,
        )

        plots_dir = self.output_dir / "plots"
        if save_plots:
            plots_dir.mkdir(parents=True, exist_ok=True)

        def _path(name: str):
            return str(plots_dir / name) if save_plots else None

        plot_comparison_primary_type_distribution_set_generator(
            self.train_df, self.generated_set, show=False, save_path=_path("cmp_primary_type.png")
        )
        plot_comparison_tag_type_distribution_set_generator(
            self.train_df, self.generated_set, show=False, save_path=_path("cmp_tags.png")
        )
        plot_mana_curve_compararison_set_generator(
            self.train_df, self.generated_set, show=False, save_path=_path("cmp_mana_curve.png")
        )
        plot_cmc_statistics_comparison(
            self.training_subset, self.generated_set, show=False, save_path=_path("cmp_cmc_stats.png")
        )
        plot_cmc_type_statistics_comparison(
            self.training_subset, self.generated_set, show=False, save_path=_path("cmp_cmc_by_type.png")
        )
        plt.close("all")

        comparison_stats = self._calculate_comparison_statistics()
        self.report_sections.append(("Set Comparison Statistics", comparison_stats))

        print("\n✓ Set comparison completed!")
        return self

    def _calculate_comparison_statistics(self):
        from scipy.stats import ks_2samp, wasserstein_distance
        from utils.card_preprocessing import make_and_ensure_non_land

        train_nonland = make_and_ensure_non_land(self.training_subset)
        gen_nonland = make_and_ensure_non_land(self.generated_set)

        ks_stat, ks_p = ks_2samp(train_nonland["cmc"], gen_nonland["cmc"])
        cmc_wasserstein = wasserstein_distance(train_nonland["cmc"], gen_nonland["cmc"])

        train_primary = self.training_subset["primary_type"].value_counts(normalize=True)
        gen_primary = self.generated_set["primary_type"].value_counts(normalize=True)
        all_types = set(train_primary.index) | set(gen_primary.index)
        tv_distance = 0.5 * sum(abs(train_primary.get(t, 0.0) - gen_primary.get(t, 0.0)) for t in all_types)

        return {
            "CMC Wasserstein distance": round(float(cmc_wasserstein), 4),
            "CMC KS test": {"statistic": round(float(ks_stat), 4), "p_value": round(float(ks_p), 4)},
            "Primary type TV distance": round(float(tv_distance), 4),
            "Training avg CMC": round(float(train_nonland["cmc"].mean()), 2),
            "Generated avg CMC": round(float(gen_nonland["cmc"].mean()), 2),
            "Training mythic avg CMC": round(
                float(train_nonland.loc[train_nonland["rarity_name"] == "mythic", "cmc"].mean()), 2
            ),
            "Generated mythic avg CMC": round(
                float(gen_nonland.loc[gen_nonland["rarity_name"] == "mythic", "cmc"].mean()), 2
            ),
            "Training land %": round(float((self.training_subset["primary_type"] == "Land").mean() * 100), 1),
            "Generated land %": round(float((self.generated_set["primary_type"] == "Land").mean() * 100), 1),
        }

    def generate_report(self, output_dir=None, save_plots=True):
        """Generate comprehensive analysis report."""
        print("\n" + "=" * 60)
        print("GENERATING COMPREHENSIVE REPORT")
        print("=" * 60)

        output_path = Path(output_dir) if output_dir is not None else self.output_dir
        output_path.mkdir(parents=True, exist_ok=True)

        report_text = self._create_text_report()
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_file = output_path / f"MTG_Analysis_Report_{timestamp}.txt"

        with open(report_file, "w") as f:
            f.write(report_text)

        print(f"Report saved to: {report_file}")
        return report_file

    def _create_text_report(self):
        report_lines = [
            "=" * 80,
            "MTG CARD GENERATION ANALYSIS REPORT",
            "=" * 80,
            f"Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            "",
        ]

        for section_name, section_data in self.report_sections:
            report_lines.append("-" * 60)
            report_lines.append(f"{section_name.upper()}")
            report_lines.append("-" * 60)

            if isinstance(section_data, dict):
                for key, value in section_data.items():
                    if isinstance(value, dict):
                        report_lines.append(f"\n{key}:")
                        for subkey, subvalue in value.items():
                            report_lines.append(f"  {subkey}: {subvalue}")
                    elif isinstance(value, list):
                        report_lines.append(f"{key}: {', '.join(map(str, value))}")
                    else:
                        report_lines.append(f"{key}: {value}")
            else:
                report_lines.append(str(section_data))

            report_lines.append("")

        return "\n".join(report_lines)


def run_complete_analysis(
    sets_to_import=10,
    output_dir="mtg_analysis_report",
    raw_df: pd.DataFrame | None = None,
    save_plots: bool = True,
):
    """Run the complete MTG card analysis pipeline (from Postgres or an offline DataFrame)."""
    analyzer = MTGCardAnalysisReport(sets_to_import=sets_to_import, output_dir=output_dir)
    analyzer.load_and_preprocess_data(raw_df=raw_df)
    analyzer.analyze_distributions(save_plots=save_plots)
    analyzer.train_models()
    analyzer.validate_models(save_plots=save_plots)
    analyzer.generate_sample_set()
    analyzer.compare_sets(save_plots=save_plots)
    report_file = analyzer.generate_report(output_dir=output_dir, save_plots=save_plots)
    return analyzer, report_file


def quick_analysis():
    print("Running quick MTG card analysis...")
    return run_complete_analysis(sets_to_import=10)