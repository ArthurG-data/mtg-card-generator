"""Validation rules for generated MTG cards and sets."""

from dataclasses import dataclass, field
from typing import Dict, List, Optional
import pandas as pd

from utils.feature_extraction_utils import ensure_list_tags


@dataclass
class ValidationResult:
    is_valid: bool
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    summary: Dict[str, object] = field(default_factory=dict)


def validate_generated_set(
    generated_df: pd.DataFrame,
    expected_rarity_counts: Optional[Dict[str, int]] = None,
    max_tags_by_rarity: Optional[Dict[str, int]] = None,
) -> ValidationResult:
    """
    Validate structural and MTG domain invariants for a generated set DataFrame.
    """
    errors: List[str] = []
    warnings: List[str] = []

    required_cols = {"rarity_name", "primary_type", "cmc"}
    missing_cols = required_cols - set(generated_df.columns)
    if missing_cols:
        errors.append(f"Missing required columns: {sorted(missing_cols)}")
        return ValidationResult(is_valid=False, errors=errors)

    if generated_df.empty:
        errors.append("Generated set is empty.")
        return ValidationResult(is_valid=False, errors=errors)

    # 1. Rarity count validation
    actual_rarities = generated_df["rarity_name"].value_counts().to_dict()
    if expected_rarity_counts is not None:
        for rarity, expected_n in expected_rarity_counts.items():
            actual_n = actual_rarities.get(rarity, 0)
            if actual_n != expected_n:
                errors.append(f"Rarity '{rarity}': expected {expected_n}, got {actual_n}")

    # 2. CMC validation: non-negative everywhere, 0 for lands
    if (generated_df["cmc"] < 0).any():
        errors.append(f"Found {int((generated_df['cmc'] < 0).sum())} cards with negative CMC.")

    has_tags = "type_tags" in generated_df.columns
    is_land = generated_df["primary_type"] == "Land"
    if has_tags:
        is_land = is_land | generated_df["type_tags"].apply(lambda t: "Land" in ensure_list_tags(t))

    bad_lands = generated_df[is_land & (generated_df["cmc"] != 0)]
    if len(bad_lands) > 0:
        errors.append(f"Found {len(bad_lands)} Land cards with non-zero CMC.")

    # 3. Tag cap validation
    if max_tags_by_rarity is not None and has_tags:
        tag_violations = 0
        for _, row in generated_df.iterrows():
            cap = max_tags_by_rarity.get(row["rarity_name"], 2)
            if len(ensure_list_tags(row["type_tags"])) > cap:
                tag_violations += 1
        if tag_violations > 0:
            errors.append(f"Found {tag_violations} cards exceeding max_tags_by_rarity.")

    # 4. Creature power/toughness invariants (when stat columns exist)
    has_pt = {"power", "toughness"}.issubset(generated_df.columns)
    creature_count = 0
    if has_pt:
        is_creature = generated_df["primary_type"] == "Creature"
        if has_tags:
            is_creature = is_creature | generated_df["type_tags"].apply(lambda t: "Creature" in ensure_list_tags(t))
        creatures = generated_df[is_creature]
        non_creatures = generated_df[~is_creature]
        creature_count = len(creatures)

        missing_pt = creatures[creatures["power"].isna() | creatures["toughness"].isna()]
        if len(missing_pt) > 0:
            errors.append(f"Found {len(missing_pt)} Creature cards missing power or toughness.")

        valid_creatures = creatures.dropna(subset=["power", "toughness"])
        if len(valid_creatures) > 0:
            bad_power = valid_creatures[valid_creatures["power"] < 0]
            if len(bad_power) > 0:
                errors.append(f"Found {len(bad_power)} Creature cards with negative power.")
            bad_toughness = valid_creatures[valid_creatures["toughness"] < 1]
            if len(bad_toughness) > 0:
                errors.append(f"Found {len(bad_toughness)} Creature cards with toughness < 1.")
            if "stats" in valid_creatures.columns:
                mismatch = valid_creatures[
                    valid_creatures["power"] + valid_creatures["toughness"] != valid_creatures["stats"]
                ]
                if len(mismatch) > 0:
                    errors.append(f"Found {len(mismatch)} Creature cards where power + toughness != stats.")

        non_creature_pt = non_creatures[non_creatures["power"].notna() | non_creatures["toughness"].notna()]
        if len(non_creature_pt) > 0:
            errors.append(f"Found {len(non_creature_pt)} non-Creature cards with power/toughness assigned.")

    # 5. Phase 2 keyword & ability invariants (color pie + compatibility)
    if "keywords" in generated_df.columns or "abilities" in generated_df.columns:
        from utils.constants import COLOR_PIE_ABILITIES, COLOR_PIE_KEYWORDS, INCOMPATIBLE_KEYWORD_PAIRS

        is_creature = generated_df["primary_type"] == "Creature"
        if has_tags:
            is_creature = is_creature | generated_df["type_tags"].apply(lambda t: "Creature" in ensure_list_tags(t))

        off_pie_kw = 0
        incompatible_kw = 0
        off_pie_ab = 0
        non_creature_kit = 0

        for idx, row in generated_df.iterrows():
            kws = row["keywords"] if "keywords" in generated_df.columns and isinstance(row["keywords"], list) else []
            abs_tags = (
                row["abilities"] if "abilities" in generated_df.columns and isinstance(row["abilities"], list) else []
            )

            if not bool(is_creature.loc[idx]):
                if kws or abs_tags:
                    non_creature_kit += 1
                continue

            color = str(row["color"]) if "color" in generated_df.columns and pd.notna(row["color"]) else "C"
            allowed_kws = COLOR_PIE_KEYWORDS.get(color, set())
            if allowed_kws and any(k not in allowed_kws for k in kws):
                off_pie_kw += 1

            for i in range(len(kws)):
                for j in range(i + 1, len(kws)):
                    if frozenset({kws[i], kws[j]}) in INCOMPATIBLE_KEYWORD_PAIRS:
                        incompatible_kw += 1

            allowed_abs = COLOR_PIE_ABILITIES.get(color, set())
            if allowed_abs and any(a not in allowed_abs for a in abs_tags):
                off_pie_ab += 1

        if non_creature_kit > 0:
            errors.append(f"Found {non_creature_kit} non-Creature cards with creature keywords/abilities.")
        if off_pie_kw > 0:
            errors.append(f"Found {off_pie_kw} Creature cards with off-pie keywords.")
        if incompatible_kw > 0:
            errors.append(f"Found {incompatible_kw} Creature cards with incompatible keyword pairs.")
        if off_pie_ab > 0:
            errors.append(f"Found {off_pie_ab} Creature cards with off-pie abilities.")

    summary = {
        "total_cards": len(generated_df),
        "rarities": actual_rarities,
        "land_count": int(is_land.sum()),
        "creature_count": creature_count,
        "avg_nonland_cmc": round(float(generated_df.loc[~is_land, "cmc"].mean()), 2) if (~is_land).any() else 0.0,
    }

    return ValidationResult(
        is_valid=len(errors) == 0,
        errors=errors,
        warnings=warnings,
        summary=summary,
    )
