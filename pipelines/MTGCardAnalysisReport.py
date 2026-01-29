import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path
from datetime import datetime
import warnings
warnings.filterwarnings('ignore')

class MTGCardAnalysisReport:
    """Complete MTG Card Analysis and Report Generation Pipeline"""
    
    def __init__(self, sets_to_import=10, random_seed=42):
        self.sets_to_import = sets_to_import
        self.rng = np.random.default_rng(random_seed)
        self.raw_df = None
        self.preprocessed_df = None
        self.training_subset = None
        self.train_df = None
        self.primary_model = None
        self.combo_models = None
        self.cmc_model = None
        self.generated_set = None
        self.rarity_distribution = None
        
        # Report settings
        self.report_sections = []
        self.figures = []
        
    def load_and_preprocess_data(self):
        """Step 1: Load and preprocess raw MTG card data"""
        print("=" * 60)
        print("STEP 1: DATA LOADING AND PREPROCESSING")
        print("=" * 60)
        
        from data.data_loader import get_last_x_sets
        from utils.data_pipeline import preprocess_raw_card_data, create_training_subset
        from utils.constants import type_priority, ALLOWED_COMBOS_BY_PRIMARY, MAX_TAGS_BY_RARITY, TAGS_ORDER
        
        # Load raw data
        print(f"Loading last {self.sets_to_import} MTG sets...")
        self.raw_df = get_last_x_sets(self.sets_to_import)
        
        # Preprocess
        print("Preprocessing raw card data...")
        self.preprocessed_df = preprocess_raw_card_data(self.raw_df, type_priority)
        
        # Create training subset
        print("Creating training subset...")
        self.training_subset = create_training_subset(
            self.preprocessed_df,
            allowed_combos_by_primary=ALLOWED_COMBOS_BY_PRIMARY,
            max_tags_by_rarity=MAX_TAGS_BY_RARITY,
            tags_order=TAGS_ORDER
        )
        
        self.train_df = self.training_subset.copy()
        
        # Add analysis
        def count_tags_from_combo_key(combo_key):
            if pd.isna(combo_key) or combo_key == 'none':
                return 0
            return combo_key.count('+') + 1
        
        self.training_subset['tag_count'] = self.training_subset['combo_key'].apply(count_tags_from_combo_key)
        
        # Report summary
        summary = {
            'Raw cards': len(self.raw_df),
            'Processed cards': len(self.preprocessed_df),
            'Training cards': len(self.training_subset),
            'Primary types': sorted(self.preprocessed_df['primary_type'].unique()),
            'Sets included': sorted(self.raw_df['set_name'].unique()) if 'set_name' in self.raw_df.columns else 'N/A'
        }
        
        self.report_sections.append(("Data Summary", summary))
        
        for key, value in summary.items():
            if key != 'Primary types' and key != 'Sets included':
                print(f"{key}: {value}")
            else:
                print(f"{key}: {len(value) if isinstance(value, list) else value}")
        
        print("\n✓ Data loading and preprocessing completed!")
        return self
    
    def calculate_rarity_distribution(self):
        """Calculate and store rarity distribution"""
        rarity_counts = self.training_subset['rarity_name'].value_counts().to_dict()
        total_cards = len(self.training_subset)
        self.rarity_distribution = {rarity: count / total_cards for rarity, count in rarity_counts.items()}
        return self.rarity_distribution 
    
    def analyze_distributions(self):
        """Step 2: Analyze card distributions"""
        print("\n" + "=" * 60)
        print("STEP 2: DISTRIBUTION ANALYSIS")
        print("=" * 60)
        
        from analysis.distribution_analysis import (
            plot_rarity_distribution,
            plot_primary_type_distribution_heatmap,
            plot_type_with_tags_distribution_heatmap,
            plot_cmc_distribution
        )
        
        print("Generating distribution plots...")
        
        # Rarity distribution
        print("- Rarity distribution")
        plot_rarity_distribution(self.training_subset, show=False, save_path="rarity_dist.png")
        
        # Primary type distribution
        print("- Primary type distribution")
        plot_primary_type_distribution_heatmap(self.training_subset, show=False, save_path="primary_type_dist.png")
        
        # Type with tags distribution
        print("- Type with tags distribution")
        plot_type_with_tags_distribution_heatmap(self.training_subset, show=False, save_path="type_tags_dist.png")
        
        # CMC distribution
        print("- CMC distribution")
        plot_cmc_distribution(self.preprocessed_df, show=False, save_path="cmc_dist.png")
        
        # Generate summary statistics
        rarity_stats = self.training_subset['rarity_name'].value_counts().to_dict()
        primary_stats = self.training_subset['primary_type'].value_counts().to_dict()
        
        # Tag analysis
        rarities = ['common', 'uncommon', 'rare', 'mythic']
        tag_stats = {}
        for rarity in rarities:
            subset = self.training_subset[self.training_subset['rarity_name'] == rarity]
            if len(subset) > 0:
                max_tags = subset['tag_count'].max()
                avg_tags = subset['tag_count'].mean()
                tag_stats[rarity] = {'max_tags': max_tags, 'avg_tags': round(avg_tags, 2)}
        
        distribution_summary = {
            'Rarity distribution': rarity_stats,
            'Primary type distribution': primary_stats,
            'Tag statistics by rarity': tag_stats
        }
        
        self.report_sections.append(("Distribution Analysis", distribution_summary))
        print("\n✓ Distribution analysis completed!")
        return self
    
    def train_models(self):
        """Step 3: Train probabilistic models"""
        print("\n" + "=" * 60)
        print("STEP 3: MODEL TRAINING")
        print("=" * 60)
        
        from models.type_model import fit_primary_model, fit_combo_model
        from models.cmc_model import fit_cmc_model_by_rarity_primary
        from utils.constants import ALLOWED_COMBOS_BY_PRIMARY, ALPHA_STRENGTH_BY_RARITY
        
        print("Training primary type model...")
        self.primary_model = fit_primary_model(self.train_df)
        
        print("Training combo model...")
        self.combo_models = fit_combo_model(
            self.train_df, 
            alpha_strength=80.0, 
            allowed_combos_by_primary=ALLOWED_COMBOS_BY_PRIMARY
        )
        
        print("Training CMC model...")
        self.cmc_model = fit_cmc_model_by_rarity_primary(
            self.train_df, 
            alpha_strength_by_rarity=ALPHA_STRENGTH_BY_RARITY,
            last_cmc_bin=6
        )
        
        # Model summaries
        model_summary = {
            'Primary model': {
                'rarities': len(self.primary_model['rarities']),
                'primary_types': len(self.primary_model['primaries']),
                'total_parameters': len(self.primary_model['rarities']) * len(self.primary_model['primaries'])
            },
            'Combo model': {
                'primaries': len(self.combo_models['primaries']),
                'total_combos': sum(len(combos) for combos in self.combo_models['combos_by_primary'].values())
            },
            'CMC model': {
                'cmc_bins': len(self.cmc_model['cmc_labels']),
                'rarity_primary_combinations': len(self.cmc_model['posterior_mean'])
            }
        }
        
        self.report_sections.append(("Model Training Summary", model_summary))
        print("\n✓ Model training completed!")
        return self
    
    def validate_models(self):
        """Step 4: Validate trained models"""
        print("\n" + "=" * 60)
        print("STEP 4: MODEL VALIDATION")
        print("=" * 60)
        
        from analysis.comparison_plot import (
            plot_primary_sampler,
            plot_validate_combo_sampler,
            plot_cmc_model_vs_training
        )
        from analysis.distribution_analysis import plot_cmc_marginal_distributions
        
        print("Validating primary model...")
        plot_primary_sampler(self.primary_model, self.train_df, show=False)
        
        print("Validating combo model...")
        plot_validate_combo_sampler(self.combo_models, self.train_df, n_samples=5000, show=False)
        
        print("Validating CMC model...")
        plot_cmc_marginal_distributions(self.cmc_model, show=False)
        plot_cmc_model_vs_training(self.cmc_model, self.train_df, show=False)
        
        print("\n✓ Model validation completed!")
        return self
    
    def generate_sample_set(self, n_cards=249, rarity_counts=None):
        """Step 5: Generate sample MTG set"""
        print("\n" + "=" * 60)
        print("STEP 5: SET GENERATION")
        print("=" * 60)
        
        if rarity_counts is None:
            # Use the new rarity model to calculate dynamic counts
            from models.rarity_model import calculate_rarity_counts_from_data
            rarity_counts = calculate_rarity_counts_from_data(
                self.training_subset, n_cards
            )
        
        from utils.constants import MYTHIC_RAMP_WEIGHTS
        import generation.set_generator as sg
        
        print(f"Generating {n_cards} card set...")
        print(f"Rarity distribution: {rarity_counts}")
        
        self.generated_set = sg.sample_set_with_cmc(
            rarity_counts=rarity_counts,
            primary_model=self.primary_model,
            combo_models=self.combo_models,
            cmc_model=self.cmc_model,
            set_name="GENERATED_SET",
            mythic_ramp_weight=MYTHIC_RAMP_WEIGHTS,
            rng=self.rng
        )
        
        # Generation summary
        gen_summary = {
            'Total cards generated': len(self.generated_set),
            'Rarity distribution': self.generated_set['rarity_name'].value_counts().to_dict(),
            'Primary type distribution': self.generated_set['primary_type'].value_counts().to_dict(),
            'Average CMC': round(self.generated_set['cmc'].mean(), 2),
            'Land percentage': round((self.generated_set['primary_type'] == 'Land').mean() * 100, 1)
        }
        
        self.report_sections.append(("Generated Set Summary", gen_summary))
        print("\n✓ Set generation completed!")
        return self
    
    def compare_sets(self):
        """Step 6: Compare training vs generated sets"""
        print("\n" + "=" * 60)
        print("STEP 6: SET COMPARISON")
        print("=" * 60)
        
        from analysis.comparison_plot import (
            plot_comparison_primary_type_distribution_set_generator,
            plot_comparison_tag_type_distribution_set_generator,
            plot_mana_curve_compararison_set_generator,
            plot_cmc_statistics_comparison,
            plot_cmc_type_statistics_comparison
        )
        
        print("Comparing primary type distributions...")
        plot_comparison_primary_type_distribution_set_generator(self.train_df, self.generated_set, show=False)
        
        print("Comparing tag distributions...")
        plot_comparison_tag_type_distribution_set_generator(self.train_df, self.generated_set, show=False)
        
        print("Comparing mana curves...")
        plot_mana_curve_compararison_set_generator(self.train_df, self.generated_set, show=False)
        
        print("Comparing CMC statistics...")
        plot_cmc_statistics_comparison(self.training_subset, self.generated_set, show=False)
        plot_cmc_type_statistics_comparison(self.training_subset, self.generated_set, show=False)
        
        # Statistical comparison
        comparison_stats = self._calculate_comparison_statistics()
        self.report_sections.append(("Set Comparison Statistics", comparison_stats))
        
        print("\n✓ Set comparison completed!")
        return self
    
    def _calculate_comparison_statistics(self):
        """Calculate statistical comparisons between training and generated sets"""
        from scipy.stats import ks_2samp
        
        train_nonland = self.training_subset[self.training_subset['primary_type'] != 'Land']
        gen_nonland = self.generated_set[self.generated_set['primary_type'] != 'Land']
        
        # KS test for CMC distributions
        ks_stat, ks_p = ks_2samp(train_nonland['cmc'], gen_nonland['cmc'])
        
        # Primary type distribution comparison
        train_primary = self.training_subset['primary_type'].value_counts(normalize=True)
        gen_primary = self.generated_set['primary_type'].value_counts(normalize=True)
        
        # Calculate total variation distance
        all_types = set(train_primary.index) | set(gen_primary.index)
        tv_distance = 0.5 * sum(abs(train_primary.get(t, 0) - gen_primary.get(t, 0)) for t in all_types)
        
        return {
            'CMC KS test': {'statistic': round(ks_stat, 4), 'p_value': round(ks_p, 4)},
            'Primary type TV distance': round(tv_distance, 4),
            'Training avg CMC': round(train_nonland['cmc'].mean(), 2),
            'Generated avg CMC': round(gen_nonland['cmc'].mean(), 2),
            'Training land %': round((self.training_subset['primary_type'] == 'Land').mean() * 100, 1),
            'Generated land %': round((self.generated_set['primary_type'] == 'Land').mean() * 100, 1)
        }
    
    def generate_report(self, output_dir="mtg_analysis_report", save_plots=True):
        """Generate comprehensive analysis report"""
        print("\n" + "=" * 60)
        print("GENERATING COMPREHENSIVE REPORT")
        print("=" * 60)
        
        # Create output directory
        output_path = Path(output_dir)
        output_path.mkdir(exist_ok=True)
        
        # Generate text report
        report_text = self._create_text_report()
        
        # Save report
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_file = output_path / f"MTG_Analysis_Report_{timestamp}.txt"
        
        with open(report_file, 'w') as f:
            f.write(report_text)
        
        print(f"Report saved to: {report_file}")
        
        # Print summary to console
        print("\n" + "=" * 60)
        print("ANALYSIS COMPLETE - SUMMARY")
        print("=" * 60)
        print(f"✓ Processed {len(self.preprocessed_df)} cards from {self.sets_to_import} sets")
        print(f"✓ Created training set of {len(self.training_subset)} cards")
        print(f"✓ Trained 3 probabilistic models (primary, combo, CMC)")
        print(f"✓ Generated {len(self.generated_set)} card sample set")
        print(f"✓ Validated models with statistical comparisons")
        print(f"✓ Full report saved to {report_file}")
        
        return report_file
    
    def _create_text_report(self):
        """Create formatted text report"""
        report_lines = []
        report_lines.append("=" * 80)
        report_lines.append("MTG CARD GENERATION ANALYSIS REPORT")
        report_lines.append("=" * 80)
        report_lines.append(f"Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        report_lines.append("")
        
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

# Main execution function
def run_complete_analysis(sets_to_import=10, output_dir="mtg_analysis_report"):
    """Run the complete MTG card analysis pipeline"""
    
    # Initialize and run pipeline
    analyzer = MTGCardAnalysisReport(sets_to_import=sets_to_import)
    
    try:
        analyzer.load_and_preprocess_data()
        analyzer.analyze_distributions()
        analyzer.train_models()
        analyzer.validate_models()
        analyzer.generate_sample_set()
        analyzer.compare_sets()
        
        # Generate final report
        report_file = analyzer.generate_report(output_dir=output_dir)
        
        return analyzer, report_file
    
    except Exception as e:
        print(f"❌ Pipeline failed with error: {str(e)}")
        raise

# Quick execution
def quick_analysis():
    """Quick analysis with default settings"""
    print("Running quick MTG card analysis...")
    return run_complete_analysis(sets_to_import=10)

# Usage examples:
# analyzer, report_file = run_complete_analysis()
# analyzer, report_file = quick_analysis()