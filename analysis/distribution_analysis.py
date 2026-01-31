"""
Distribution analysis and plotting functions for MTG card data.
"""

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from scipy import stats
from typing import Optional, Tuple, Dict, Any


def plot_rarity_distribution(card_df: pd.DataFrame, 
                           figsize: Tuple[int, int] = (9, 4),
                           save_path: Optional[str] = None,
                           show: bool = True) -> Tuple[plt.Figure, plt.Axes]:
    """
    Plot the distribution of card rarities.
    
    Args:
        card_df: DataFrame with card data including 'rarity_name' column
        figsize: Figure size tuple (width, height)
        save_path: Optional path to save the plot
        show: Whether to display the plot
        
    Returns:
        Tuple of (figure, axes) objects for further customization
    """
    rarity = card_df['rarity_name'].to_numpy()
    labels, inv = np.unique(rarity, return_inverse=True)
    probs = np.bincount(inv) / inv.size
    
    # Create discrete distribution
    support = np.arange(len(labels))
    rarity_dist = stats.rv_discrete(name='rarity_dist', values=(support, probs))
    pmf = rarity_dist.pmf(support)
    
    # Create plot
    fig, ax = plt.subplots(figsize=figsize)
    bars = ax.bar(labels, pmf, alpha=0.7, edgecolor='black', linewidth=0.5)
    
    # Add value labels on bars
    for bar, prob in zip(bars, pmf):
        height = bar.get_height()
        ax.text(bar.get_x() + bar.get_width()/2., height + 0.005,
                f'{prob:.3f}', ha='center', va='bottom')
    
    ax.set_title("Rarity Distribution (PMF)", fontsize=14, fontweight='bold')
    ax.set_xlabel("Rarity", fontsize=12)
    ax.set_ylabel("Probability", fontsize=12)
    ax.tick_params(axis='x', rotation=30)
    plt.tight_layout()
    
    # Handle output options
    if save_path:
        fig.savefig(save_path, dpi=300, bbox_inches='tight')
    if show:
        plt.show()
    
    return fig, ax

def plot_primary_type_distribution_heatmap(card_df: pd.DataFrame,
                                 figsize: Tuple[int, int] = (10, 6),
                                 save_path: Optional[str] = None,
                                 show: bool = True) -> Tuple[plt.Figure, plt.Axes]:
    """
    Plot card type distribution across sets as a heatmap.
    
    Args:
        card_df: DataFrame with card data
        figsize: Figure size tuple
        save_path: Optional path to save the plot
        show: Whether to display the plot
        
    Returns:
        Tuple of (figure, axes) objects
    """
    # Prepare data
    type_levels = sorted(card_df['primary_type'].unique())
    set_levels = sorted(card_df['set_name'].unique())
    
    # Create count matrix
    counts_matrix = card_df.groupby(['set_name', 'primary_type']).size().unstack(fill_value=0)
    probability_matrix = counts_matrix.div(counts_matrix.sum(axis=1), axis=0)
    
    # Create plot
    fig, ax = plt.subplots(figsize=figsize)
    sns.heatmap(probability_matrix, 
                annot=True, 
                fmt='.2f', 
                cmap='YlGnBu',
                cbar_kws={'label': 'Probability'},
                ax=ax)
    
    ax.set_title("Card Type Distribution Across Sets", fontsize=14, fontweight='bold')
    ax.set_xlabel("Primary Card Type", fontsize=12)
    ax.set_ylabel("Set Name", fontsize=12)
    plt.tight_layout()
    
    if save_path:
        fig.savefig(save_path, dpi=300, bbox_inches='tight')
    if show:
        plt.show()
    
    return fig, ax

def plot_type_with_tags_distribution_heatmap(card_df: pd.DataFrame,
                                figsize: Tuple[int, int] = (12, 8),
                                save_path: Optional[str] = None,
                                show: bool = True) -> Tuple[plt.Figure, plt.Axes]:
                    
    set_levels = sorted(card_df['set_name'].unique())
    type_levels = sorted(card_df['primary_type'].unique())

    set_to_idx = {set_name: idx for idx, set_name in enumerate(set_levels)}
    type_to_idx = {type_name: idx for idx, type_name in enumerate(type_levels)}

    counts = card_df.groupby(['set_name', 'primary_type']).size().unstack(fill_value=0)

    counts_with_tags =counts.copy()

    for (set_id, type_cat), g in card_df.groupby(['set_name', 'combo_key']):
        type_cats = []
        if type_cat == "none":
            continue
        if "+" in type_cat:
            type_cats = type_cat.split("+")
        else:
            type_cats = [type_cat]
        for t in type_cats:
            counts_with_tags.iloc[set_to_idx[set_id], type_to_idx[t]] += len(g)

    row_totals = counts.sum(axis=1) 
    probability_matrix_tags = counts_with_tags.div(row_totals, axis=0)

    fig, ax = plt.subplots(figsize=figsize)
    sns.heatmap(probability_matrix_tags
                , xticklabels=type_levels
                , yticklabels=set_levels
                , cmap="YlGnBu"
                , annot=True
                , fmt=".2f"
                , ax=ax)
    ax.set_title("Card with Tags Distribution Across Sets")
    ax.set_xlabel("Card With Type")
    ax.set_ylabel("Set Name")
    plt.tight_layout()
    if save_path:
        fig.savefig(save_path, dpi=300, bbox_inches='tight')
    if show:
        plt.show()
    
    return fig, ax



def plot_cmc_distribution(card_df: pd.DataFrame,
                         exclude_lands: bool = True,
                         figsize: Tuple[int, int] = (10, 6),
                         save_path: Optional[str] = None,
                         show: bool = True) -> Tuple[plt.Figure, plt.Axes]:
    """
    Plot CMC (converted mana cost) distribution across sets.
    
    Args:
        card_df: DataFrame with card data
        exclude_lands: Whether to exclude lands from analysis
        figsize: Figure size tuple
        save_path: Optional path to save the plot  
        show: Whether to display the plot
        
    Returns:
        Tuple of (figure, axes) objects
    """
    # Filter data if needed
    if exclude_lands:
        df_filtered = card_df[
            (card_df['primary_type'] != 'Land') & 
            (~card_df['type_tags'].str.contains('Land', na=False))
        ].copy()
    else:
        df_filtered = card_df.copy()
    
    # Bin CMC values
    bin_labels = ["0", "1", "2", "3", "4", "5", "6+"]
    bins = [0, 1, 2, 3, 4, 5, 6, float("inf")]
    
    df_filtered['cmc_bin'] = pd.cut(
        df_filtered['cmc'],
        bins=bins,
        labels=bin_labels,
        right=False,
        include_lowest=True
    )
    
    # Create probability matrix
    cmc_matrix = df_filtered.groupby(['set_name', 'cmc_bin']).size().unstack(fill_value=0)
    prob_matrix = cmc_matrix.div(cmc_matrix.sum(axis=1), axis=0)
    
    # Create plot
    fig, ax = plt.subplots(figsize=figsize)
    sns.heatmap(prob_matrix,
                annot=True,
                fmt='.2f',
                cmap='YlGnBu',
                cbar_kws={'label': 'Probability'},
                ax=ax)
    
    title = "CMC Distribution Across Sets"
    if exclude_lands:
        title += " (Excluding Lands)"
    
    ax.set_title(title, fontsize=14, fontweight='bold')
    ax.set_xlabel("Converted Mana Cost", fontsize=12)
    ax.set_ylabel("Set Name", fontsize=12)
    plt.tight_layout()
    
    if save_path:
        fig.savefig(save_path, dpi=300, bbox_inches='tight')
    if show:
        plt.show()
    
    return fig, ax

def plot_card_type_per_rarity(card_df: pd.DataFrame,
                             figsize: Tuple[int, int] = (6, 4),
                             save_path: Optional[str] = None,
                             show: bool = True) -> Tuple[plt.Figure, plt.Axes]:
    
    from utils.feature_extraction_utils import  make_type_key 

    rarity_levels = sorted(card_df["rarity_name"].unique())
    type_levels = sorted(card_df["primary_type"].unique())

    card_df["type_key"] = [
        make_type_key(p, t) for p, t in zip(card_df["primary_type"], card_df["type_tags"])
    ]

    type_by_rarity = (
        card_df
        .groupby(["rarity_name", "type_key"])
        .size()
        .unstack(fill_value=0)
        .reindex(index=rarity_levels, columns=type_levels, fill_value=0)
    )

    cards_per_rarity = (
        card_df
        .groupby("rarity_name")
        .size()
    )

    type_by_rarity_prob = type_by_rarity.div(cards_per_rarity, axis=0)

    fig, ax = plt.subplots(figsize=figsize)
    sns.heatmap(
        type_by_rarity_prob,
        annot=True,
        fmt=".2f",
        cmap="YlGnBu"
    )
    ax.set_title("Primary Card Type Distribution per Rarity")
    ax.set_xlabel("Primary Type")
    ax.set_ylabel("Rarity")
    plt.tight_layout()
    if save_path:
        fig.savefig(save_path, dpi=300, bbox_inches='tight')
    if show:
        plt.show()

   
def plot_mana_curve_comparison(ref_df: pd.DataFrame, 
                              gen_df: pd.DataFrame,
                              figsize: Tuple[int, int] = (15, 10),
                              save_path: Optional[str] = None,
                              show: bool = True) -> Tuple[plt.Figure, np.ndarray]:
    """
    Compare mana curves between reference and generated sets by rarity.
    
    Args:
        ref_df: Reference dataset (e.g., real cards)
        gen_df: Generated dataset
        figsize: Figure size tuple
        save_path: Optional path to save the plot
        show: Whether to display the plot
        
    Returns:
        Tuple of (figure, axes_array) objects
    """
    # Prepare data
    ref_copy = ref_df.copy()
    ref_copy["set_name"] = "REFERENCE"
    gen_copy = gen_df.copy() 
    gen_copy["set_name"] = "GENERATED"
    
    combined = pd.concat([
        ref_copy[["set_name", "rarity_name", "cmc_bin"]], 
        gen_copy[["set_name", "rarity_name", "cmc_bin"]]
    ])
    
    # Calculate percentages
    grouped = (
        combined.groupby(["set_name", "rarity_name", "cmc_bin"])
        .size()
        .reset_index(name="count")
    )
    grouped["pct"] = grouped["count"] / grouped.groupby(["set_name", "rarity_name"])["count"].transform("sum")
    
    # Create subplots
    rarities = ["common", "uncommon", "rare", "mythic"]
    fig, axs = plt.subplots(2, 2, figsize=figsize, sharex=True, sharey=True)
    axs = axs.flatten()
    
    for i, rarity in enumerate(rarities):
        data_r = grouped[grouped["rarity_name"] == rarity]
        
        sns.barplot(
            data=data_r,
            x="cmc_bin",
            y="pct", 
            hue="set_name",
            ax=axs[i],
            errorbar=None,
            alpha=0.8
        )
        
        axs[i].set_title(f"Mana Curve — {rarity.title()}", fontsize=12, fontweight='bold')
        axs[i].set_xlabel("CMC Bin", fontsize=10)
        axs[i].set_ylabel("Fraction of Cards", fontsize=10)
        axs[i].set_ylim(0, 1)
        axs[i].legend()
    
    plt.suptitle("Mana Curve Comparison by Rarity", fontsize=16, fontweight='bold')
    plt.tight_layout()
    
    if save_path:
        fig.savefig(save_path, dpi=300, bbox_inches='tight')
    if show:
        plt.show()
    
    return fig, axs

def plot_cmc_marginal_distributions(cmc_model
                                    , figsize=(12, 8)
                                    , save_path: str | None = None
                                    , show=True
                                    ):
    """Plot marginal distributions by rarity and primary type"""
    
    cmc_labels = cmc_model["cmc_labels"]
    posterior_mean = cmc_model["posterior_mean"]
    
    # Marginal by rarity (averaging over primary types)
    rarity_marginal = posterior_mean.groupby(level=0).mean()
    
    # Marginal by primary type (averaging over rarities)  
    primary_marginal = posterior_mean.groupby(level=1).mean()
    
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=figsize)
    
    # Plot rarity marginals
    for rarity in rarity_marginal.index:
        probs = rarity_marginal.loc[rarity, cmc_labels].values
        ax1.plot(cmc_labels, probs, marker='o', label=rarity, linewidth=2)
    
    ax1.set_title('CMC Distribution by Rarity (Marginal)')
    ax1.set_xlabel('CMC Bin')
    ax1.set_ylabel('Average Probability')
    ax1.legend()
    ax1.grid(True, alpha=0.3)
    
    # Plot primary type marginals
    for primary in primary_marginal.index:
        probs = primary_marginal.loc[primary, cmc_labels].values
        ax2.plot(cmc_labels, probs, marker='s', label=primary, linewidth=2)
    
    ax2.set_title('CMC Distribution by Primary Type (Marginal)')
    ax2.set_xlabel('CMC Bin')
    ax2.set_ylabel('Average Probability')
    ax2.legend()
    ax2.grid(True, alpha=0.3)
    
    plt.tight_layout()
    if save_path is not None:
        plt.savefig(save_path)
    if show:
        plt.show()
    return fig, (ax1, ax2)

def create_analysis_report(card_df: pd.DataFrame, 
                          output_dir: str = "plots/") -> Dict[str, Any]:
    """
    Generate a comprehensive analysis report with all plots.
    
    Args:
        card_df: DataFrame with card data
        output_dir: Directory to save plots
        
    Returns:
        Dictionary with plot information and statistics
    """
    import os
    os.makedirs(output_dir, exist_ok=True)
    
    report = {}
    
    # Generate all plots
    fig1, ax1 = plot_rarity_distribution(
        card_df, 
        save_path=f"{output_dir}/rarity_distribution.png",
        show=False
    )
    report['rarity_plot'] = (fig1, ax1)
    
    fig2, ax2 = plot_type_distribution_heatmap(
        card_df,
        save_path=f"{output_dir}/type_distribution.png", 
        show=False
    )
    report['type_plot'] = (fig2, ax2)
    
    fig3, ax3 = plot_cmc_distribution(
        card_df,
        save_path=f"{output_dir}/cmc_distribution.png",
        show=False
    )
    report['cmc_plot'] = (fig3, ax3)
    
    # Add summary statistics
    report['stats'] = {
        'total_cards': len(card_df),
        'unique_sets': card_df['set_name'].nunique(),
        'rarity_counts': card_df['rarity_name'].value_counts().to_dict(),
        'type_counts': card_df['primary_type'].value_counts().to_dict()
    }
    
    return report


def plot_stat_distribution_cmc_rarity(df_with_kw: pd.DataFrame,
                                      save_path: str = None,
                                      show: bool = True) -> None:
    
    rarity_order = ['common', 'uncommon', 'rare', 'mythic']
    rarity_levels = [r for r in rarity_order if r in df_with_kw["rarity_name"].unique()]
    cmc_levels = sorted(df_with_kw["cmc_bin"].unique())
    stats_levels = sorted(df_with_kw["Stats"].unique())

    K = len(cmc_levels)
    R = len(rarity_levels)
    Z = len(stats_levels)
    counts_stat = np.zeros((R, K, Z), dtype=int)
    
    for (rarity_id, cmc), g in df_with_kw.groupby(['rarity_name', 'cmc_bin']):
        rarity_idx = rarity_levels.index(rarity_id)
        cmc_idx = cmc_levels.index(cmc)
        vc = g["Stats"].value_counts()
        for stat_val, c in vc.items():
            z = stats_levels.index(stat_val)
            counts_stat[rarity_idx, cmc_idx, z] += int(c)

    # Create vertical layout: 4 rows, 1 column
    fig, axs = plt.subplots(4, 1, figsize=(12, 16))
    
    # Plot heatmap for each rarity (stacked vertically)
    for r_idx, rarity in enumerate(rarity_levels):
        ax = axs[r_idx]
        
        prob = counts_stat[r_idx]
        # Avoid division by zero
        row_sums = prob.sum(axis=1, keepdims=True)
        row_sums[row_sums == 0] = 1
        prob = prob / row_sums
        
        # Create heatmap
        im = sns.heatmap(
            prob,
            xticklabels=stats_levels,
            yticklabels=cmc_levels[:prob.shape[0]],
            cmap="mako",
            ax=ax,
            cbar=False,  # Single colorbar at the end
            vmin=0,
            vmax=1,
            annot=False
        )
        
        # Set title for each rarity
        ax.set_title(f"{rarity.title()}", fontsize=14, fontweight='bold', pad=10)
        
        # Only show x-axis labels on the bottom plot
        if r_idx == len(rarity_levels) - 1:  # Last plot (bottom)
            ax.set_xlabel("Power + Toughness", fontsize=12, fontweight='bold')
            ax.tick_params(axis='x', rotation=45)
        else:
            ax.set_xlabel("")
            ax.set_xticklabels([])
            
        # Show y-axis labels on all plots
        ax.set_ylabel("CMC", fontsize=12, fontweight='bold')
    
    # Add a single colorbar at the bottom
    # Create space for colorbar
    plt.subplots_adjust(bottom=0.1)
    
    # Create colorbar axes at the bottom
    cbar_ax = fig.add_axes([0.15, 0.02, 0.7, 0.02])  # [left, bottom, width, height]
    
    # Create a dummy mappable for the colorbar
    sm = plt.cm.ScalarMappable(cmap="mako", norm=plt.Normalize(vmin=0, vmax=1))
    sm.set_array([])
    
    # Add horizontal colorbar
    cbar = fig.colorbar(sm, cax=cbar_ax, orientation='horizontal')
    cbar.set_label('Probability', fontsize=12, fontweight='bold')
    
    # Add overall title
    plt.suptitle('Stat Budget Distribution by Rarity and CMC', 
                 fontsize=16, fontweight='bold', y=0.98)
    
    # Adjust layout
    plt.tight_layout(rect=[0, 0.08, 1, 0.96])
    
    if save_path:
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
    if show:
        plt.show()

def plot_training_data_distributions(training_df: pd.DataFrame,
                                    save_path: str = None,
                                    show: bool = True):
    """
    Plot distributions from the training data only.
    
    Args:
        training_df: Training DataFrame with 'Stats', 'rarity_name', 'cmc_bin'
        save_path: Optional path to save plots
        show: Whether to display plots
    """
    import matplotlib.pyplot as plt
    import seaborn as sns
    
    # Setup data
    rarity_order = ['common', 'uncommon', 'rare', 'mythic']
    rarity_levels = [r for r in rarity_order if r in training_df['rarity_name'].unique()]
    cmc_levels = sorted(training_df['cmc_bin'].unique())
    
    # Calculate actual statistics from training data
    actual_baseline_matrix = np.zeros((len(rarity_levels), len(cmc_levels)))
    actual_mean_matrix = np.zeros((len(rarity_levels), len(cmc_levels)))
    actual_std_matrix = np.zeros((len(rarity_levels), len(cmc_levels)))
    actual_count_matrix = np.zeros((len(rarity_levels), len(cmc_levels)))
    
    for r_idx, rarity in enumerate(rarity_levels):
        for c_idx, cmc_bin in enumerate(cmc_levels):
            subset = training_df[(training_df['rarity_name'] == rarity) & 
                               (training_df['cmc_bin'] == cmc_bin)]
            if len(subset) > 0:
                actual_baseline_matrix[r_idx, c_idx] = subset['Stats'].median()
                actual_mean_matrix[r_idx, c_idx] = subset['Stats'].mean()
                actual_std_matrix[r_idx, c_idx] = subset['Stats'].std()
                actual_count_matrix[r_idx, c_idx] = len(subset)
            else:
                actual_baseline_matrix[r_idx, c_idx] = np.nan
                actual_mean_matrix[r_idx, c_idx] = np.nan
                actual_std_matrix[r_idx, c_idx] = np.nan
                actual_count_matrix[r_idx, c_idx] = 0
    
    # Create 2x2 plot
    fig, axes = plt.subplots(2, 2, figsize=(15, 12))
    
    # 1. Median Stats by Rarity & CMC
    ax1 = axes[0, 0]
    sns.heatmap(actual_baseline_matrix, 
                xticklabels=cmc_levels,
                yticklabels=rarity_levels,
                annot=True, fmt='.1f', cmap='viridis', ax=ax1,
                cbar_kws={'label': 'Median P+T'})
    ax1.set_title('Training Data: Median Stats by Rarity & CMC')
    ax1.set_xlabel('CMC Bin')
    ax1.set_ylabel('Rarity')
    
    # 2. Mean Stats by Rarity & CMC
    ax2 = axes[0, 1]
    sns.heatmap(actual_mean_matrix, 
                xticklabels=cmc_levels,
                yticklabels=rarity_levels,
                annot=True, fmt='.1f', cmap='plasma', ax=ax2,
                cbar_kws={'label': 'Mean P+T'})
    ax2.set_title('Training Data: Mean Stats by Rarity & CMC')
    ax2.set_xlabel('CMC Bin')
    ax2.set_ylabel('Rarity')
    
    # 3. Standard Deviation by Rarity & CMC
    ax3 = axes[1, 0]
    sns.heatmap(actual_std_matrix, 
                xticklabels=cmc_levels,
                yticklabels=rarity_levels,
                annot=True, fmt='.1f', cmap='Oranges', ax=ax3,
                cbar_kws={'label': 'Std Dev P+T'})
    ax3.set_title('Training Data: Standard Deviation by Rarity & CMC')
    ax3.set_xlabel('CMC Bin')
    ax3.set_ylabel('Rarity')
    
    # 4. Sample Count by Rarity & CMC
    ax4 = axes[1, 1]
    sns.heatmap(actual_count_matrix, 
                xticklabels=cmc_levels,
                yticklabels=rarity_levels,
                annot=True, fmt='.0f', cmap='Blues', ax=ax4,
                cbar_kws={'label': 'Count'})
    ax4.set_title('Training Data: Sample Count by Rarity & CMC')
    ax4.set_xlabel('CMC Bin')
    ax4.set_ylabel('Rarity')
    
    plt.tight_layout()
    
    if save_path:
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
    if show:
        plt.show()
    
    # Print summary statistics
    print("=== TRAINING DATA SUMMARY ===")
    print(f"Total creatures: {len(training_df)}")
    print(f"Overall stats - Mean: {training_df['Stats'].mean():.1f}, Median: {training_df['Stats'].median():.1f}, Std: {training_df['Stats'].std():.1f}")
    
    print(f"\nStats range: {training_df['Stats'].min()} - {training_df['Stats'].max()}")
    
    print(f"\nBy rarity:")
    for rarity in rarity_levels:
        subset = training_df[training_df['rarity_name'] == rarity]
        if len(subset) > 0:
            print(f"  {rarity}: Count={len(subset)}, Mean={subset['Stats'].mean():.1f}, Median={subset['Stats'].median():.1f}, Std={subset['Stats'].std():.1f}")
    
    print(f"\nBy CMC:")
    for cmc_bin in cmc_levels:
        subset = training_df[training_df['cmc_bin'] == cmc_bin]
        if len(subset) > 0:
            print(f"  CMC {cmc_bin}: Count={len(subset)}, Mean={subset['Stats'].mean():.1f}, Median={subset['Stats'].median():.1f}")
    
    return {
        'median_matrix': actual_baseline_matrix,
        'mean_matrix': actual_mean_matrix,
        'std_matrix': actual_std_matrix,
        'count_matrix': actual_count_matrix,
        'rarity_levels': rarity_levels,
        'cmc_levels': cmc_levels
    }

def plot_power_share_distribution(df
                                  , save_path: str = None
                                  , show_plot: bool = True  ):
    df["power_share"] = df["power"] / df["stats"]
    colors = ["W", "U", "B", "R", "G"]
    colors_graph = ["white", "blue", "black", "red", "green"]
    fig, axs = plt.subplots(2, 3, figsize=(12, 5))
    for color in colors:
        subset = df[df[color] == 1]
        axs_flat = axs.flatten()
        ax = axs_flat[colors.index(color)]
        ax.hist(subset["power_share"], bins=30, color=colors_graph[colors.index(color)], edgecolor='black')
        ax.set_title(f"Distribution of Power Share - {color}")
    plt.title("Distribution of Power Share")
    plt.tight_layout()
    if save_path:
        plt.savefig(save_path)
    if show_plot:
        plt.show()
    return fig, axs
