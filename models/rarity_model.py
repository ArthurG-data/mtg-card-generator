"""
Rarity Model for MTG Card Generation

This module provides dynamic rarity count calculations based on total card count
instead of hard-coded values. It uses typical MTG set distribution ratios.
"""

import numpy as np
from typing import Dict, Optional
import pandas as pd


class RarityModel:
    """
    Dynamic rarity distribution model for MTG card generation.
    
    Calculates rarity counts based on total cards using typical MTG set ratios.
    """
    
    # Standard MTG set rarity ratios (approximate percentages)
    DEFAULT_RARITY_RATIOS = {
        "common": 0.406,     # ~40.6% - Most cards in a set
        "uncommon": 0.321,   # ~32.1% - Secondary rarity
        "rare": 0.213,       # ~21.3% - Premium cards
        "mythic": 0.060,     # ~6.0% - Rarest cards
    }
    
    # Alternative ratios for different set types
    SMALL_SET_RATIOS = {
        "common": 0.45,
        "uncommon": 0.35,
        "rare": 0.15,
        "mythic": 0.05,
    }
    
    MASTERS_SET_RATIOS = {
        "common": 0.35,
        "uncommon": 0.30,
        "rare": 0.25,
        "mythic": 0.10,
    }
    
    def __init__(self, rarity_ratios: Optional[Dict[str, float]] = None):
        """
        Initialize the rarity model with custom or default ratios.

        Args:
            rarity_ratios: Custom rarity ratios. If None, uses DEFAULT_RARITY_RATIOS
        """
        self.rarity_ratios = dict(rarity_ratios) if rarity_ratios is not None else self.DEFAULT_RARITY_RATIOS.copy()
        self._validate_ratios()

    def _validate_ratios(self):
        """Validate that ratios are non-negative and sum to approximately 1.0."""
        if any(v < 0 for v in self.rarity_ratios.values()):
            raise ValueError("Rarity ratios must be non-negative")
        total = sum(self.rarity_ratios.values())
        if not (0.98 <= total <= 1.02):  # Allow small floating point errors
            raise ValueError(f"Rarity ratios must sum to 1.0, got {total}")

    def calculate_rarity_counts(
        self,
        total_cards: int,
        ensure_minimum: bool = True,
        round_method: str = "nearest",
    ) -> Dict[str, int]:
        """
        Calculate non-negative rarity counts that sum exactly to total_cards.

        Args:
            total_cards: Total number of cards to generate
            ensure_minimum: If True and total_cards >= number of rarities, ensures at least 1 card per rarity
            round_method: How to handle rounding ("nearest", "floor", "ceiling")
        """
        if total_cards <= 0:
            raise ValueError("Total cards must be positive")
        if round_method not in {"nearest", "floor", "ceiling"}:
            raise ValueError(f"Unknown round_method: {round_method}")

        rarities = list(self.rarity_ratios.keys())
        ratio_sum = sum(self.rarity_ratios.values())
        norm_ratios = {r: self.rarity_ratios[r] / ratio_sum for r in rarities}

        raw_counts = {r: total_cards * norm_ratios[r] for r in rarities}

        if round_method == "floor":
            counts = {r: int(np.floor(raw_counts[r])) for r in rarities}
        elif round_method == "ceiling":
            counts = {r: int(np.ceil(raw_counts[r])) for r in rarities}
        else:
            counts = {r: int(np.floor(raw_counts[r])) for r in rarities}
            remainder = total_cards - sum(counts.values())
            if remainder > 0:
                order = sorted(rarities, key=lambda r: (raw_counts[r] - counts[r], norm_ratios[r]), reverse=True)
                for r in order[:remainder]:
                    counts[r] += 1

        if ensure_minimum and total_cards >= len(rarities):
            for r in rarities:
                if counts[r] == 0:
                    counts[r] = 1

        # Rebalance to exact total_cards without ever dropping any rarity below 0 (or below 1 if ensure_minimum)
        min_allowed = 1 if (ensure_minimum and total_cards >= len(rarities)) else 0
        diff = total_cards - sum(counts.values())
        while diff != 0:
            if diff > 0:
                target = max(rarities, key=lambda r: (raw_counts[r] - counts[r], norm_ratios[r]))
                counts[target] += 1
                diff -= 1
            else:
                reducible = [r for r in rarities if counts[r] > min_allowed]
                if not reducible:
                    reducible = [r for r in rarities if counts[r] > 0]
                target = max(reducible, key=lambda r: (counts[r] - raw_counts[r], counts[r]))
                counts[target] -= 1
                diff += 1

        return counts
    
    def calculate_rarity_distribution(self, card_df: pd.DataFrame) -> Dict[str, float]:
        """
        Calculate actual rarity distribution from a dataset.
        
        Args:
            card_df: DataFrame with 'rarity_name' column
            
        Returns:
            Dictionary with rarity distribution ratios
        """
        if 'rarity_name' not in card_df.columns:
            raise ValueError("DataFrame must have 'rarity_name' column")
        
        rarity_counts = card_df['rarity_name'].value_counts()
        total_cards = len(card_df)
        
        return {rarity: count / total_cards for rarity, count in rarity_counts.items()}
    
    def fit_from_data(self, card_df: pd.DataFrame, update_ratios: bool = True):
        """
        Fit the model ratios from actual card data.
        
        Args:
            card_df: DataFrame with card data
            update_ratios: If True, updates the model's rarity_ratios
            
        Returns:
            Calculated rarity distribution
        """
        distribution = self.calculate_rarity_distribution(card_df)
        
        if update_ratios:
            # Update ratios, filling missing rarities with small values
            for rarity in ["common", "uncommon", "rare", "mythic"]:
                self.rarity_ratios[rarity] = distribution.get(rarity, 0.01)
            
            # Re-normalize to sum to 1.0
            total = sum(self.rarity_ratios.values())
            self.rarity_ratios = {k: v/total for k, v in self.rarity_ratios.items()}
        
        return distribution
    
    def get_preset_ratios(self, preset_name: str) -> Dict[str, float]:
        """
        Get predefined rarity ratio presets.
        
        Args:
            preset_name: Name of preset ("default", "small_set", "masters")
            
        Returns:
            Dictionary of rarity ratios
        """
        presets = {
            "default": self.DEFAULT_RARITY_RATIOS,
            "small_set": self.SMALL_SET_RATIOS,
            "masters": self.MASTERS_SET_RATIOS,
        }
        
        if preset_name not in presets:
            available = ", ".join(presets.keys())
            raise ValueError(f"Unknown preset '{preset_name}'. Available: {available}")
        
        return presets[preset_name].copy()
    
    def update_ratios(self, new_ratios: Dict[str, float]):
        """
        Update the model's rarity ratios.
        
        Args:
            new_ratios: New rarity ratios
        """
        self.rarity_ratios.update(new_ratios)
        self._validate_ratios()
    
    def __repr__(self):
        """String representation of the model"""
        ratios_str = ", ".join([f"{k}: {v:.3f}" for k, v in self.rarity_ratios.items()])
        return f"RarityModel({ratios_str})"


# Convenience functions for common use cases
def calculate_standard_rarity_counts(total_cards: int) -> Dict[str, int]:
    """
    Calculate rarity counts using standard MTG ratios.
    
    Args:
        total_cards: Total number of cards
        
    Returns:
        Dictionary mapping rarity names to counts
    """
    model = RarityModel()
    return model.calculate_rarity_counts(total_cards)


def calculate_rarity_counts_from_data(card_df: pd.DataFrame, 
                                    total_cards: int) -> Dict[str, int]:
    """
    Calculate rarity counts based on the distribution in provided data.
    
    Args:
        card_df: Training data with rarity information
        total_cards: Target number of cards to generate
        
    Returns:
        Dictionary mapping rarity names to counts
    """
    model = RarityModel()
    model.fit_from_data(card_df)
    return model.calculate_rarity_counts(total_cards)


def get_rarity_model_for_set_size(total_cards: int) -> RarityModel:
    """
    Get an appropriate rarity model based on set size.
    
    Args:
        total_cards: Total cards in the set
        
    Returns:
        RarityModel with appropriate ratios
    """
    if total_cards < 200:
        return RarityModel(RarityModel.SMALL_SET_RATIOS)
    elif total_cards > 300:
        return RarityModel(RarityModel.MASTERS_SET_RATIOS) 
    else:
        return RarityModel()  # Default ratios


# Example usage and testing
if __name__ == "__main__":
    # Example 1: Standard usage
    print("=== Example 1: Standard Rarity Model ===")
    model = RarityModel()
    print(f"Model: {model}")
    
    counts_249 = model.calculate_rarity_counts(249)
    print(f"249 cards: {counts_249}")
    print(f"Total: {sum(counts_249.values())}")
    
    # Example 2: Different set sizes
    print("\n=== Example 2: Different Set Sizes ===")
    for size in [100, 180, 249, 300, 400]:
        counts = calculate_standard_rarity_counts(size)
        print(f"{size:3d} cards: {counts}")
    
    # Example 3: Custom ratios
    print("\n=== Example 3: Custom Ratios ===")
    custom_model = RarityModel({
        "common": 0.50,
        "uncommon": 0.30,
        "rare": 0.15,
        "mythic": 0.05
    })
    custom_counts = custom_model.calculate_rarity_counts(200)
    print(f"Custom model (200 cards): {custom_counts}")