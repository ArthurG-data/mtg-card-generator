import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import generation.card_sampler as card_sampler
from typing import Dict, Tuple
import seaborn as sns

def plot_primary_sampler(primary_model
                         , training_data
                         , save_path=None
                         , show: bool = True
                         , n_samples=10000) -> Tuple[plt.Figure, plt.Axes]:
    """Compare expected vs sampled primary type distributions"""
    rng = np.random.default_rng(42)
    rarities = ["common", "uncommon", "rare", "mythic"]
    
    fig, axs = plt.subplots(2, 2, figsize=(15, 10))
    axs = axs.flatten()
    
    for i, rarity in enumerate(rarities):
        # Get expected probabilities
        primaries = primary_model["primaries"]
        expected_probs = primary_model["posterior_mean"].loc[rarity, primaries].values

        # Get training data probabilities
        training_rarity = training_data[training_data['rarity_name'] == rarity]
        training_counts = training_rarity['primary_type'].value_counts()
        training_probs = training_counts.reindex(primaries, fill_value=0) / len(training_rarity)
        
        # Generate samples
        sampled_primaries = []
        for _ in range(n_samples // len(rarities)):
            primary = card_sampler.sample_primary(primary_model, rarity, rng=rng)
            sampled_primaries.append(primary)
        
        # Calculate sampled probabilities
        sampled_counts = pd.Series(sampled_primaries).value_counts()
        sampled_probs = sampled_counts.reindex(primaries, fill_value=0) / len(sampled_primaries)
        
        # Plot comparison
        x = np.arange(len(primaries))
        width = 0.35

        axs[i].bar(x - width, training_probs.values, width, label='Training Data', alpha=0.8, color='lightblue')
        axs[i].bar(x - width/2, expected_probs, width, label='Expected (Model)', alpha=0.8)
        axs[i].bar(x + width/2, sampled_probs.values, width, label='Sampled', alpha=0.8)
        
        axs[i].set_title(f"Primary Types — {rarity.title()}")
        axs[i].set_xlabel("Primary Type")
        axs[i].set_ylabel("Probability")
        axs[i].set_xticks(x)
        axs[i].set_xticklabels(primaries, rotation=45)
        axs[i].legend()
    
    plt.suptitle("Sampler Validation: Training vs Model vs Sampled Primary Types")
    plt.tight_layout()
    if save_path:
        plt.savefig(save_path)
    if show:
        plt.show()
    return fig, axs

def plot_validate_combo_sampler(combo_models
                           , training_data=pd.DataFrame()
                           , save_path=None
                            , show=True
                           , n_samples=10000) -> Tuple[plt.Figure, plt.Axes]:
    """Compare expected vs sampled combo distributions"""

    from generation.card_sampler import sample_combo_tags

    rng = np.random.default_rng(42)
    primaries_to_test = ["Creature", "Artifact", "Enchantment"]
    rarities = ["common", "uncommon", "rare", "mythic"]
    
    fig, axs = plt.subplots(len(primaries_to_test), len(rarities), figsize=(16, 12))
    
    for row, primary in enumerate(primaries_to_test):
        if primary not in combo_models["combos_by_primary"]:
            continue
            
        combos = combo_models["combos_by_primary"][primary]
        
        for col, rarity in enumerate(rarities):
            ax = axs[row, col] if len(primaries_to_test) > 1 else axs[col]
            
            try:
                # Expected probabilities
                expected_probs = combo_models["combo_post"][primary].loc[rarity, combos].values
                
                # Generate samples
                sampled_combos = []
                for _ in range(n_samples):
                    combo, tags = sample_combo_tags(rarity_name=rarity, primary=primary, combo_models=combo_models, rng=rng)
                    sampled_combos.append(combo)
                
                # Calculate sampled probabilities
                sampled_counts = pd.Series(sampled_combos).value_counts()

                sampled_probs = sampled_counts.reindex(combos, fill_value=0) / len(sampled_combos)
                

                #training data comparison
               
                train_subset = training_data[(training_data["primary_type"] == primary) & (training_data["rarity_name"] == rarity)]
                train_counts = train_subset["combo_key"].value_counts()
                train_probs = train_counts.reindex(combos, fill_value=0) / len(train_subset)
                
        
                   
                # Plot comparison
                x = np.arange(len(combos))
                width = 0.35
                
                ax.bar(x - width, train_probs.values, width, label='Training', alpha=0.8)
                ax.bar(x - width/2, expected_probs, width, label='Expected', alpha=0.8)
                ax.bar(x + width/2, sampled_probs.values, width, label='Sampled', alpha=0.8)
                
                ax.set_title(f"{primary} — {rarity.title()}")
                ax.set_xticks(x)
                ax.set_xticklabels([c for c in combos], rotation=45, ha="right",fontsize=8)
            
                
                if row == 0 and col == 0:
                    ax.legend()
                
            except (KeyError, IndexError):
                ax.text(0.5, 0.5, 'No Data', transform=ax.transAxes, ha='center')
                ax.set_title(f"{primary} — {rarity.title()}")
   
    
    plt.suptitle("Combo Sampler Validation: Expected vs Sampled")
    plt.tight_layout()
    if save_path:
        plt.savefig(save_path)
    if show:
        plt.show()

def plot_comparison_primary_type_distribution_set_generator(card_df
                                                            ,predicted_set
                                                            ,custom_set_name="MY_CUSTOM_SET"
                                                            ,show=True
                                                            ,save_path=None
                                                            ) -> Tuple[plt.Figure, plt.Axes]:

    combined_df = pd.concat(
        [
            card_df[["set_name", "primary_type"]],
            predicted_set[["set_name", "primary_type"]],
        ],
        ignore_index=True
    )
    set_levels = sorted(combined_df["set_name"].unique())
    set_levels = [s for s in set_levels if s != custom_set_name] + [custom_set_name]
    type_levels = sorted(combined_df["primary_type"].unique())

    probability_matrix = (
        combined_df
        .groupby(["set_name", "primary_type"])
        .size()
        .unstack(fill_value=0)
        .reindex(index=set_levels, columns=type_levels, fill_value=0)
    )

    probability_matrix = probability_matrix.div(
        probability_matrix.sum(axis=1),
        axis=0
    )


    fig, axs = plt.subplots(figsize=(10, max(4, 0.35 * len(set_levels))))
    sns.heatmap(
        probability_matrix,
        xticklabels=type_levels,
        yticklabels=set_levels,
        cmap="YlGnBu",
        annot=True,
        fmt=".2f"
    )
    axs.set_title("Primary Card Type Distribution Across Sets (incl. Generated)")
    axs.set_xlabel("Card Primary Type")
    axs.set_ylabel("Set Name")

    plt.tight_layout()
    if save_path:
        plt.savefig(save_path)
    if show:
        plt.show()
    return fig, axs

def plot_comparison_tag_type_distribution_set_generator(
    card_df: pd.DataFrame,
    predicted_set: pd.DataFrame,
    generated_set_name: str = "MY_CUSTOM_SET",
    save_path: str = None,
    show: bool = True
)->Tuple[plt.Figure, plt.Axes]:
    import seaborn as sns
    """Plot comparison of tag/type distribution between real sets and generated set"""
    predicted_set = predicted_set.copy()

    predicted_set["set_name"] = generated_set_name
    KEYS = ["Artifact", "Enchantment", "Land"]  

    combined_df = pd.concat(
        [
            card_df[["set_name", "primary_type", "type_tags"]],
            predicted_set[["set_name", "primary_type", "type_tags"]],
        ],
        ignore_index=True
    )

    for k in KEYS:
        combined_df[f"has_{k}"] = (
            (combined_df["primary_type"] == k) |
            (combined_df["type_tags"].apply(lambda xs: k in xs))
        )

    set_levels = sorted(combined_df["set_name"].unique())
    rate_matrix = (
        combined_df
        .groupby("set_name")[[f"has_{k}" for k in KEYS]]
        .mean()
        .reindex(set_levels)
    )

    # Optional: put generated set last
    if generated_set_name in rate_matrix.index:
        idx = [s for s in rate_matrix.index if s != generated_set_name] + [generated_set_name]
        rate_matrix = rate_matrix.reindex(idx)

    fig, axs = plt.subplots(figsize=(6, max(4, 0.35 * len(rate_matrix))))
    sns.heatmap(rate_matrix, annot=True, fmt=".2f", cmap="YlGnBu", ax=axs)
    plt.title("Fraction of Cards with Type/Tag (Primary OR Tag) per Set")
    plt.xlabel("Type/Tag")
    plt.xticks(rotation=45)
    plt.ylabel("Set Name")
    plt.tight_layout()
    if save_path:
        plt.savefig(save_path)
    if show:
        plt.show()
    return fig, axs


def plot_cmc_model_vs_training(cmc_model
                               , training_data
                               , figsize=(15, 10)
                               , save_path=None
                               , show=True):
    """Compare model predictions with actual training data"""
    
    cmc_labels = cmc_model["cmc_labels"]
    posterior_mean = cmc_model["posterior_mean"]
    
    # Prepare training data - create CMC bins
    train_df = training_data.copy()
    
    # Create bins matching the model
    last_cmc = int(cmc_labels[-1].replace('+', '')) if '+' in cmc_labels[-1] else int(cmc_labels[-1])
    bins = list(range(last_cmc + 1)) + [float('inf')]
    train_df['cmc_bin'] = pd.cut(train_df['cmc'], bins=bins, labels=cmc_labels, right=False, include_lowest=True)
    
    # Calculate observed probabilities
    observed_probs = (
        train_df.groupby(['rarity_name', 'primary_type', 'cmc_bin'])
        .size()
        .unstack(fill_value=0)
        .div(train_df.groupby(['rarity_name', 'primary_type']).size(), axis=0)
        .fillna(0)
    )
    
    # Get common (rarity, primary) pairs
    model_index = set(posterior_mean.index)
    observed_index = set(observed_probs.index)
    common_index = model_index.intersection(observed_index)
    
    if not common_index:
        print("No common (rarity, primary) pairs found between model and training data")
        return
    
    # Select a subset for visualization
    sample_pairs = list(common_index)[:8]  # Show first 8 pairs
    
    fig, axs = plt.subplots(2, 4, figsize=figsize)
    axs = axs.flatten()
    
    for i, (rarity, primary) in enumerate(sample_pairs):
        if i >= len(axs):
            break
            
        ax = axs[i]
        
        # Model probabilities
        model_probs = posterior_mean.loc[(rarity, primary), cmc_labels].values
        
        # Observed probabilities
        obs_probs = observed_probs.loc[(rarity, primary), cmc_labels].values
        
        # Plot comparison
        x = np.arange(len(cmc_labels))
        width = 0.35
        
        ax.bar(x - width/2, obs_probs, width, label='Training Data', alpha=0.7, color='lightblue')
        ax.bar(x + width/2, model_probs, width, label='Model', alpha=0.7, color='orange')
        
        ax.set_title(f'{primary} — {rarity.title()}')
        ax.set_xlabel('CMC Bin')
        ax.set_ylabel('Probability')
        ax.set_xticks(x)
        ax.set_xticklabels(cmc_labels, rotation=45)
        
        if i == 0:
            ax.legend()
    
    # Hide unused subplots
    for j in range(i + 1, len(axs)):
        axs[j].set_visible(False)
    
    plt.suptitle('CMC Model vs Training Data Comparison')
    plt.tight_layout()
    if save_path:
        plt.savefig(save_path)
    if show:
        plt.show()
    return fig, axs

def plot_mana_curve_compararison_set_generator(card_df
                                               , pred
                                               , save_path=None
                                               , show=True):
    
    from utils.card_preprocessing import make_and_ensure_cmc_bin, make_and_ensure_non_land

    last_bin = str(pred['cmc_bin'].str.replace('+','').astype(int).max())
    card_df_bins = make_and_ensure_cmc_bin(card_df, last_bin= int(last_bin))
    card_df_non_land = make_and_ensure_non_land(card_df_bins)



    ref = card_df_non_land.copy()
    ref["set_name"] = "REFERENCE"
    gen = pred.copy()
    gen["set_name"] = "GENERATED"

    both = pd.concat([ref[["set_name","rarity_name","cmc_bin"]], gen[["set_name","rarity_name","cmc_bin"]]])

    grouped = (
        both .groupby(["set_name", "rarity_name", "cmc_bin"])
            .size()
            .reset_index(name="count")
    )

                                                    # total cards per set+rarity
    grouped["pct"] = grouped["count"] / grouped.groupby(["set_name", "rarity_name"])["count"].transform("sum")

    rarities = ["common", "uncommon", "rare", "mythic"]

    fig, axs = plt.subplots(2, 2, figsize=(15, 10), sharex=True, sharey=True)
    axs = axs.flatten()

    for i, rarity in enumerate(rarities):
        data_r = grouped[grouped["rarity_name"] == rarity]
        
        if not data_r.empty:
            sns.barplot(
                data=data_r,
                x="cmc_bin",
                y="pct", 
                hue="set_name",
                ax=axs[i],
                errorbar=None
            )
            
            axs[i].set_title(f"Mana Curve — {rarity.title()}")
            axs[i].set_xlabel("CMC Bin")
            axs[i].set_ylabel("Fraction of Cards")
            axs[i].set_ylim(0, 0.5)  # Adjust based on your data
            
            # Show legend only on first plot
            if i == 0:
                axs[i].legend()
            else:
                axs[i].get_legend().remove()
        else:
            axs[i].text(0.5, 0.5, f'No {rarity} cards', 
                       transform=axs[i].transAxes, ha='center')
            axs[i].set_title(f"Mana Curve — {rarity.title()}")
    
    plt.suptitle("Mana Curve Comparison: Training vs Generated Set")
    plt.tight_layout()
    if save_path:
        plt.savefig(save_path)
    if show:
        plt.show() 
    return fig, axs

def plot_cmc_type_statistics_comparison(training_data
                                        , generated_set
                                        , figsize=(15, 10)
                                        , save_path=None
                                        , show=True):
    """Compare CMC statistics by primary type between training and generated data"""
    from utils.card_preprocessing import make_and_ensure_non_land
    # Filter non-land cards for CMC analysis
    train_nonland = make_and_ensure_non_land(training_data)
    gen_nonland = make_and_ensure_non_land(generated_set)
    
    primary_types = sorted(train_nonland['primary_type'].unique())
    n_types = len(primary_types)
    
    # Calculate grid dimensions
    n_cols = 3
    n_rows = (n_types + n_cols - 1) // n_cols  # Ceiling division
    
    fig, axes = plt.subplots(n_rows, n_cols, figsize=figsize)
    
    # Handle case where we have only one row
    if n_rows == 1:
        axes = axes.reshape(1, -1)
    
    # Flatten axes for easy iteration
    axes_flat = axes.flatten()
    
    for i, primary in enumerate(primary_types):
        ax = axes_flat[i]
        
        train_subset = train_nonland[train_nonland['primary_type'] == primary]['cmc']
        gen_subset = gen_nonland[gen_nonland['primary_type'] == primary]['cmc']
        
        # Plot histograms with better separation
        if len(train_subset) > 0:
            ax.hist(train_subset, bins=range(0, 9), alpha=0.6, 
                   label='Training', density=True, color='blue', 
                   histtype='step', linewidth=2)
        
        if len(gen_subset) > 0:
            ax.hist(gen_subset, bins=range(0, 9), alpha=0.6, 
                   label='Generated', density=True, color='red',
                   histtype='step', linewidth=2, linestyle='--')
        
        ax.set_title(f'CMC Distribution — {primary}')
        ax.set_xlabel('CMC')
        ax.set_ylabel('Density')
        ax.legend()
        ax.grid(True, alpha=0.3)
    
    # Hide unused subplots
    for j in range(n_types, len(axes_flat)):
        axes_flat[j].set_visible(False)
    
    plt.suptitle('CMC Distribution by Primary Type: Training vs Generated')
    plt.tight_layout()
    if save_path:
        plt.savefig(save_path)
    if show:
        plt.show()
    return fig, axes

def plot_cmc_statistics_comparison(training_data, generated_set, figsize=(12, 8), save_path=None, show=True):
    """Compare CMC statistics between training and generated data"""
    #from utils.card_preprocessing import make_and_ensure_non_land
    from utils.card_preprocessing import make_and_ensure_non_land
    # Filter non-land cards for CMC analysis
    train_nonland = make_and_ensure_non_land(training_data)
    gen_nonland = make_and_ensure_non_land(generated_set)
    
    fig, ((ax1, ax2), (ax3, ax4)) = plt.subplots(2, 2, figsize=figsize)
    
    # 1. Overall CMC distribution
    ax1.hist(train_nonland['cmc'], bins=range(0, 11), alpha=0.7, label='Training', density=True)
    ax1.hist(gen_nonland['cmc'], bins=range(0, 11), alpha=0.7, label='Generated', density=True)
    ax1.set_xlabel('CMC')
    ax1.set_ylabel('Density')
    ax1.set_title('Overall CMC Distribution (Non-Land)')
    ax1.legend()
    ax1.grid(True, alpha=0.3)
    
    # 2. Average CMC by rarity
    train_avg = train_nonland.groupby('rarity_name')['cmc'].mean()
    gen_avg = gen_nonland.groupby('rarity_name')['cmc'].mean()
    
    rarities = ['common', 'uncommon', 'rare', 'mythic']
    x = np.arange(len(rarities))
    width = 0.35
    
    ax2.bar(x - width/2, [train_avg.get(r, 0) for r in rarities], width, label='Training', alpha=0.8)
    ax2.bar(x + width/2, [gen_avg.get(r, 0) for r in rarities], width, label='Generated', alpha=0.8)
    ax2.set_xlabel('Rarity')
    ax2.set_ylabel('Average CMC')
    ax2.set_title('Average CMC by Rarity')
    ax2.set_xticks(x)
    ax2.set_xticklabels(rarities)
    ax2.legend()
    ax2.grid(True, alpha=0.3)
    
    
    # 4. Land percentage comparison
    train_land_pct = (training_data['primary_type'] == 'Land').mean()
    gen_land_pct = (generated_set['primary_type'] == 'Land').mean()
    
    land_comparison = pd.DataFrame({
        'Dataset': ['Training', 'Generated'],
        'Land_Percentage': [train_land_pct * 100, gen_land_pct * 100]
    })
    
    sns.barplot(data=land_comparison, x='Dataset', y='Land_Percentage', ax=ax4)
    ax4.set_ylabel('Land Percentage (%)')
    ax4.set_title('Land Cards Percentage')
    ax4.grid(True, alpha=0.3)
    
    plt.suptitle('CMC Analysis: Training vs Generated Set')
    plt.tight_layout()
    if save_path:
        plt.savefig(save_path)
    if show:
        plt.show()
    return fig, ((ax1, ax2), (ax3, ax4))


def plot_stats_model_comparison(stats_model: Dict,
                                training_df: pd.DataFrame,
                                save_path: str = None,
                                show: bool = True):
    """
    Plot comparisons between the stats model and training data.
    
    Args:
        stats_model: Fitted stats model
        training_df: Original training DataFrame
        save_path: Optional path to save plots
        show: Whether to display plots
    """
    import matplotlib.pyplot as plt
    import seaborn as sns
    from generation.stats_sampler import sample_stats_from_model
    
    # Calculate actual baseline stats from training data for comparison
    actual_baselines = []
    rarity_order = ['common', 'uncommon', 'rare', 'mythic']
    rarity_levels = [r for r in rarity_order if r in training_df['rarity_name'].unique()]
    cmc_levels = sorted(training_df['cmc_bin'].unique())
    
    actual_baseline_matrix = np.zeros((len(rarity_levels), len(cmc_levels)))
    
    for r_idx, rarity in enumerate(rarity_levels):
        for c_idx, cmc_bin in enumerate(cmc_levels):
            subset = training_df[(training_df['rarity_name'] == rarity) & 
                               (training_df['cmc_bin'] == cmc_bin)]
            if len(subset) > 0:
                actual_baseline_matrix[r_idx, c_idx] = subset['Stats'].median()
            else:
                actual_baseline_matrix[r_idx, c_idx] = np.nan
    
    # Create comprehensive comparison plot
    fig, axes = plt.subplots(3, 2, figsize=(15, 18))
    
    # 1. Model Expected Cost
    ax1 = axes[0, 0]
    sns.heatmap(stats_model['expected_cost'], 
                xticklabels=stats_model['cmc_levels'],
                yticklabels=stats_model['rarity_levels'],
                annot=True, fmt='.2f', cmap='RdBu_r', center=0, ax=ax1)
    ax1.set_title('Model: Expected Cost\n(Positive = Above Baseline)')
    ax1.set_xlabel('CMC Bin')
    ax1.set_ylabel('Rarity')
    
    # 2. Model Baseline Stats
    ax2 = axes[0, 1]
    sns.heatmap(stats_model['baseline_stats'], 
                xticklabels=stats_model['cmc_levels'],
                yticklabels=stats_model['rarity_levels'],
                annot=True, fmt='.1f', cmap='viridis', ax=ax2)
    ax2.set_title('Model: Baseline Stats (Median)')
    ax2.set_xlabel('CMC Bin')
    ax2.set_ylabel('Rarity')
    
    # 3. Training Data Baseline Stats
    ax3 = axes[1, 0]
    sns.heatmap(actual_baseline_matrix, 
                xticklabels=cmc_levels,
                yticklabels=rarity_levels,
                annot=True, fmt='.1f', cmap='viridis', ax=ax3)
    ax3.set_title('Training Data: Actual Median Stats')
    ax3.set_xlabel('CMC Bin')
    ax3.set_ylabel('Rarity')
    
    # 4. Difference (Model - Training)
    ax4 = axes[1, 1]
    # Align matrices for comparison
    model_baseline_aligned = np.zeros_like(actual_baseline_matrix)
    for r_idx, rarity in enumerate(rarity_levels):
        for c_idx, cmc_bin in enumerate(cmc_levels):
            if (rarity in stats_model['rarity_levels'] and 
                cmc_bin in stats_model['cmc_levels']):
                model_r_idx = stats_model['rarity_levels'].index(rarity)
                model_c_idx = stats_model['cmc_levels'].index(cmc_bin)
                model_baseline_aligned[r_idx, c_idx] = stats_model['baseline_stats'][model_r_idx, model_c_idx]
            else:
                model_baseline_aligned[r_idx, c_idx] = np.nan
    
    difference_matrix = model_baseline_aligned - actual_baseline_matrix
    
    sns.heatmap(difference_matrix, 
                xticklabels=cmc_levels,
                yticklabels=rarity_levels,
                annot=True, fmt='.1f', cmap='RdBu_r', center=0, ax=ax4)
    ax4.set_title('Difference: Model - Training Data\n(Positive = Model Higher)')
    ax4.set_xlabel('CMC Bin')
    ax4.set_ylabel('Rarity')
    
    # 5. Sample Distribution Comparison
    ax5 = axes[2, 0]
    
    # Generate samples from model
    rng = np.random.default_rng(42)
    model_samples = []
    training_stats = training_df['Stats'].values
    
    # Sample same number as training data
    for _, row in training_df.iterrows():
        if (row['rarity_name'] in stats_model['rarity_levels'] and 
            row['cmc_bin'] in stats_model['cmc_levels']):
            sample = sample_stats_from_model(stats_model, 
                                           row['rarity_name'], 
                                           row['cmc_bin'], 
                                           n_samples=1, 
                                           rng=rng)[0]
            model_samples.append(sample)
    
    model_samples = np.array(model_samples)
    
    # Plot distributions
    ax5.hist(training_stats, bins=30, alpha=0.7, label='Training Data', 
             density=True, color='blue', edgecolor='black')
    ax5.hist(model_samples, bins=30, alpha=0.7, label='Model Samples', 
             density=True, color='orange', edgecolor='black')
    ax5.set_xlabel('Power + Toughness')
    ax5.set_ylabel('Density')
    ax5.set_title('Distribution Comparison')
    ax5.legend()
    ax5.grid(True, alpha=0.3)
    
    # Add statistics
    ax5.text(0.02, 0.98, 
             f'Training: μ={np.mean(training_stats):.1f}, σ={np.std(training_stats):.1f}\n' +
             f'Model: μ={np.mean(model_samples):.1f}, σ={np.std(model_samples):.1f}',
             transform=ax5.transAxes, verticalalignment='top',
             bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.8))
    
    # 6. Stats by Rarity Comparison
    ax6 = axes[2, 1]
    
    # Calculate mean stats by rarity for both
    training_by_rarity = training_df.groupby('rarity_name')['Stats'].agg(['mean', 'std']).reset_index()
    
    model_by_rarity = []
    for rarity in rarity_levels:
        rarity_samples = []
        rarity_subset = training_df[training_df['rarity_name'] == rarity]
        for _, row in rarity_subset.iterrows():
            if row['cmc_bin'] in stats_model['cmc_levels']:
                sample = sample_stats_from_model(stats_model, 
                                               rarity, 
                                               row['cmc_bin'], 
                                               n_samples=1, 
                                               rng=rng)[0]
                rarity_samples.append(sample)
        
        if rarity_samples:
            model_by_rarity.append({
                'rarity_name': rarity,
                'mean': np.mean(rarity_samples),
                'std': np.std(rarity_samples)
            })
    
    model_by_rarity_df = pd.DataFrame(model_by_rarity)
    
    # Plot comparison
    x_pos = np.arange(len(rarity_levels))
    width = 0.35
    
    training_means = [training_by_rarity[training_by_rarity['rarity_name'] == r]['mean'].iloc[0] 
                     for r in rarity_levels if r in training_by_rarity['rarity_name'].values]
    model_means = [model_by_rarity_df[model_by_rarity_df['rarity_name'] == r]['mean'].iloc[0] 
                  for r in rarity_levels if r in model_by_rarity_df['rarity_name'].values]
    
    ax6.bar(x_pos - width/2, training_means, width, label='Training Data', 
            alpha=0.7, color='blue')
    ax6.bar(x_pos + width/2, model_means, width, label='Model Samples', 
            alpha=0.7, color='orange')
    
    ax6.set_xlabel('Rarity')
    ax6.set_ylabel('Mean Power + Toughness')
    ax6.set_title('Mean Stats by Rarity: Training vs Model')
    ax6.set_xticks(x_pos)
    ax6.set_xticklabels(rarity_levels)
    ax6.legend()
    ax6.grid(True, alpha=0.3)
    
    plt.tight_layout()
    
    if save_path:
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
    if show:
        plt.show()
    
    # Print comparison statistics
    print("=== MODEL vs TRAINING DATA COMPARISON ===")
    print(f"Training Data - Mean: {np.mean(training_stats):.1f}, Std: {np.std(training_stats):.1f}")
    print(f"Model Samples - Mean: {np.mean(model_samples):.1f}, Std: {np.std(model_samples):.1f}")
    print(f"Mean Absolute Error: {np.mean(np.abs(model_samples - training_stats[:len(model_samples)])):.2f}")
    
    print("\nBy Rarity:")
    for rarity in rarity_levels:
        training_mean = training_by_rarity[training_by_rarity['rarity_name'] == rarity]['mean'].iloc[0] if rarity in training_by_rarity['rarity_name'].values else 0
        model_mean = model_by_rarity_df[model_by_rarity_df['rarity_name'] == rarity]['mean'].iloc[0] if rarity in model_by_rarity_df['rarity_name'].values else 0
        print(f"  {rarity}: Training={training_mean:.1f}, Model={model_mean:.1f}, Diff={model_mean-training_mean:.1f}")

def validate_stats_model_enhanced(model_results, df):
    """
    Validate the enhanced stats model by comparing training data with predictions.
    
    Args:
        model_results: Dict containing the fitted model and metadata
        df: Training dataframe with features
    
    Returns:
        None (displays plots)
    """
    import matplotlib.pyplot as plt
    import numpy as np
    
    # Extract model from results
    model = model_results['model']

    # Predict directly on df so formula-based models align columns properly
    df_clean = df.copy()
    feature_cols = [c for c in ['cmc', 'colored_pips', 'generic_mana', 'W', 'U', 'B', 'R', 'G'] if c in df_clean.columns]
    df_clean[feature_cols] = df_clean[feature_cols].fillna(0)
    y_pred = model.predict(df_clean)
    y_actual = df_clean['stats']
    
    # Calculate residuals
    residuals = y_actual - y_pred
    
    # Create figure with subplots
    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    
    # 1. Predicted vs Actual scatter
    ax1 = axes[0, 0]
    ax1.scatter(y_pred, y_actual, alpha=0.5, s=20)
    
    # Add perfect prediction line
    min_val = min(y_pred.min(), y_actual.min())
    max_val = max(y_pred.max(), y_actual.max())
    ax1.plot([min_val, max_val], [min_val, max_val], 'r--', lw=2, label='Perfect prediction')
    
    ax1.set_xlabel('Predicted Stats')
    ax1.set_ylabel('Actual Stats')
    ax1.set_title('Predicted vs Actual Stats')
    ax1.legend()
    ax1.grid(True, alpha=0.3)
    
    # Add R² to plot
    r_squared = model.rsquared
    ax1.text(0.05, 0.95, f'R² = {r_squared:.4f}', 
             transform=ax1.transAxes, verticalalignment='top',
             bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.5))
    
    # 2. Residuals vs Predicted
    ax2 = axes[0, 1]
    ax2.scatter(y_pred, residuals, alpha=0.5, s=20)
    ax2.axhline(y=0, color='r', linestyle='--', lw=2)
    ax2.set_xlabel('Predicted Stats')
    ax2.set_ylabel('Residuals (Actual - Predicted)')
    ax2.set_title('Residual Plot')
    ax2.grid(True, alpha=0.3)
    
    # 3. Residuals distribution
    ax3 = axes[1, 0]
    ax3.hist(residuals, bins=30, edgecolor='black', alpha=0.7)
    ax3.axvline(x=0, color='r', linestyle='--', lw=2)
    ax3.set_xlabel('Residuals')
    ax3.set_ylabel('Frequency')
    ax3.set_title(f'Residual Distribution (μ={residuals.mean():.2f}, σ={residuals.std():.2f})')
    ax3.grid(True, alpha=0.3)
    
    # 4. Predicted vs Actual by CMC
    ax4 = axes[1, 1]
    
    # Group by CMC and calculate means
    cmc_groups = df_clean.groupby('cmc').apply(
        lambda g: pd.Series({
            'actual_mean': g['stats'].mean(),
            'predicted_mean': y_pred[g.index].mean(),
            'count': len(g)
        })
    ).reset_index()
    
    cmc_values = cmc_groups['cmc']
    ax4.plot(cmc_values, cmc_groups['actual_mean'], 'o-', label='Actual (mean)', linewidth=2)
    ax4.plot(cmc_values, cmc_groups['predicted_mean'], 's-', label='Predicted (mean)', linewidth=2)
    
    ax4.set_xlabel('CMC')
    ax4.set_ylabel('Mean Stats')
    ax4.set_title('Stats by CMC: Actual vs Predicted')
    ax4.legend()
    ax4.grid(True, alpha=0.3)
    
    plt.tight_layout()
    plt.show()
    
    # Print summary statistics
    print("\n" + "="*60)
    print("MODEL VALIDATION SUMMARY")
    print("="*60)
    print(f"R² Score: {r_squared:.4f}")
    print(f"Adjusted R²: {model.rsquared_adj:.4f}")
    print(f"Mean Absolute Error (MAE): {np.abs(residuals).mean():.4f}")
    print(f"Root Mean Squared Error (RMSE): {np.sqrt((residuals**2).mean()):.4f}")
    print(f"Mean Residual: {residuals.mean():.4f}")
    print(f"Std Residual: {residuals.std():.4f}")
    print(f"\nNumber of observations: {len(df_clean)}")
    print(f"Number of parameters: {len(model.params)}")
    print("="*60)
    
    return {
        'predictions': y_pred,
        'residuals': residuals,
        'r_squared': r_squared,
        'mae': np.abs(residuals).mean(),
        'rmse': np.sqrt((residuals**2).mean())
    }
    
def plot_comparison_histograms_ratio_color(power_share_config
                                           , df_train
                                           , n_samples=10000
                                           , bins=12
                                           , save_path=None
                                           , show_plot=True) -> pd.DataFrame:
    """
    Compare fitted power share distributions with training data.
    
    Args:
        power_share_config: Fitted configuration from fit_power_share_models()
        df_train: Training dataframe with 'color' and 'power_share' columns
        n_samples: Number of samples to generate per color (default: 10000)
        bins: Number of histogram bins (default: 12)
        save_path: Optional path to save the plot image
        show_plot: Whether to display the plot (default: True)
    """
    import matplotlib.pyplot as plt
    import numpy as np
    import pandas as pd
    from generation.power_share_sampler import sample_power_share
    
    # Prepare training data if needed
    df_train = df_train.copy()
    if "color" not in df_train.columns and "color_identities" in df_train.columns:
        df_train["color"] = df_train["color_identities"].str[0]
    
    if "power_share" not in df_train.columns and "power" in df_train.columns and "stats" in df_train.columns:
        df_train = df_train[df_train["stats"] > 0].copy()
        df_train["power_share"] = df_train["power"] / df_train["stats"]
    
    # Generate synthetic samples
    sampled_rows = []
    for color in power_share_config.keys():
        samples = sample_power_share(color, power_share_config, n=n_samples)
        sampled_rows.extend([{"color": color, "power_share": x} for x in samples])
    
    df_synth = pd.DataFrame(sampled_rows)
    
    # Print summary statistics
    def summarize(df):
        return df.groupby("color")["power_share"].agg(["count", "mean", "median", "std", "min", "max"])
    
    train_summary = summarize(df_train)
    synth_summary = summarize(df_synth)
    
    print("TRAINING DATA:")
    print(train_summary)
    print("\nSYNTHETIC SAMPLES:")
    print(synth_summary)
    print("\nDIFFERENCE (Synth - Train):")
    print(synth_summary[["mean", "median", "std", "min", "max"]] - train_summary[["mean", "median", "std", "min", "max"]])
    print()
    
    # Create visualization
    colors = ["W", "U", "B", "R", "G"]
    available_colors = [c for c in colors if c in power_share_config]
    
    n_colors = len(available_colors)
    n_cols = 3
    n_rows = (n_colors + n_cols - 1) // n_cols  # Ceiling division
    
    fig, axes = plt.subplots(n_rows, n_cols, figsize=(5 * n_cols, 3.5 * n_rows))
    axes = axes.flatten() if n_colors > 1 else [axes]
    
    for idx, color in enumerate(available_colors):
        ax = axes[idx]
        
        # Get data for this color
        t = df_train.loc[df_train["color"] == color, "power_share"].dropna().values
        s = df_synth.loc[df_synth["color"] == color, "power_share"].dropna().values
        
        if len(t) == 0 or len(s) == 0:
            ax.text(0.5, 0.5, f"No data for {color}", 
                   ha='center', va='center', transform=ax.transAxes)
            ax.set_title(f"Color: {color}")
            continue
        
        # Use the SAME bin edges for both (important for comparison)
        lo = min(t.min(), s.min())
        hi = max(t.max(), s.max())
        edges = np.linspace(lo, hi, bins + 1)
        
        # Plot histograms
        ax.hist(t, bins=edges, density=True, alpha=0.6, label="Training", color='blue', edgecolor='black')
        ax.hist(s, bins=edges, density=True, alpha=0.6, label="Sampled", color='orange', edgecolor='black')
        
        # Add statistics
        ax.axvline(t.mean(), color='blue', linestyle='--', linewidth=2, alpha=0.8, label=f'Train μ={t.mean():.3f}')
        ax.axvline(s.mean(), color='orange', linestyle='--', linewidth=2, alpha=0.8, label=f'Synth μ={s.mean():.3f}')
        
        # Labels and formatting
        ax.set_title(f"Power Share: {color} ({power_share_config[color]['type']})", fontweight='bold')
        ax.set_xlabel("Power Share (P/Stats)")
        ax.set_ylabel("Density")
        ax.legend(fontsize=8, loc='best')
        ax.grid(True, alpha=0.3)
        
        # Add sample count
        ax.text(0.02, 0.98, f"n_train={len(t)}\nn_synth={len(s)}", 
               transform=ax.transAxes, fontsize=8, verticalalignment='top',
               bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.3))
    
    # Hide unused subplots
    for idx in range(n_colors, len(axes)):
        axes[idx].axis('off')
    
    plt.tight_layout()
    if save_path:
        plt.savefig(save_path, dpi=300)
    if show_plot:
        plt.show()
    
    return fig, axes