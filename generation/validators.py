"""Validation rules for generated MTG cards and sets."""

from dataclasses import dataclass, field
from typing import Dict, List, Optional
import pandas as pd

from models.color_model import parse_color_key
from utils.constants import (
    COLOR_PIE_ABILITIES,
    COLOR_PIE_KEYWORDS,
    COMBAT_ABILITIES_REQUIRE_POWER,
    COMBAT_KEYWORDS_REQUIRE_POWER,
    INCOMPATIBLE_KEYWORD_ABILITY_PAIRS,
    INCOMPATIBLE_KEYWORD_PAIRS,
    VALID_RARITIES,
)
from utils.feature_extraction_utils import parse_list_field


@dataclass
class ValidationResult:
    is_valid: bool
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    summary: Dict[str, object] = field(default_factory=dict)


def _allowed_pie_set(colors_list: List[str], pie_map: Dict[str, set]) -> set:
    """Return the union of color-pie allowlists for a card's colors (or 'C' when colorless)."""
    if not colors_list:
        return set(pie_map.get("C", set()))
    allowed: set = set()
    for c in colors_list:
        allowed |= set(pie_map.get(c, set()))
    return allowed


def validate_generated_set(
    generated_df: pd.DataFrame,
    expected_rarity_counts: Optional[Dict[str, int]] = None,
    max_tags_by_rarity: Optional[Dict[str, int]] = None,
) -> ValidationResult:
    """
    Validate structural and MTG domain invariants for a generated set DataFrame
    (including CSV round-tripped DataFrames where list columns are serialized strings).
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

    # 1. Rarity validation (known rarities + optional expected counts)
    valid_rarity_set = set(VALID_RARITIES)
    unknown_rarities = [
        r for r in generated_df["rarity_name"].dropna().unique() if str(r).lower() not in valid_rarity_set
    ]
    if unknown_rarities or generated_df["rarity_name"].isna().any():
        errors.append(f"Found unknown or missing rarities: {sorted(map(str, unknown_rarities))}")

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
        is_land = is_land | generated_df["type_tags"].apply(lambda t: "Land" in parse_list_field(t))

    bad_lands = generated_df[is_land & (generated_df["cmc"] != 0)]
    if len(bad_lands) > 0:
        errors.append(f"Found {len(bad_lands)} Land cards with non-zero CMC.")

    # 3. Tag cap validation
    if max_tags_by_rarity is not None and has_tags:
        tag_violations = 0
        for _, row in generated_df.iterrows():
            cap = max_tags_by_rarity.get(row["rarity_name"], 2)
            if len(parse_list_field(row["type_tags"])) > cap:
                tag_violations += 1
        if tag_violations > 0:
            errors.append(f"Found {tag_violations} cards exceeding max_tags_by_rarity.")

    # 4. Strict color identity validation when color column exists
    has_color = "color" in generated_df.columns
    parsed_colors: Dict[object, List[str]] = {}
    if has_color:
        invalid_colors = 0
        for idx, row in generated_df.iterrows():
            raw_c = row["color"]
            if pd.isna(raw_c):
                invalid_colors += 1
                parsed_colors[idx] = []
                continue
            try:
                parsed_colors[idx] = parse_color_key(str(raw_c))
            except ValueError:
                invalid_colors += 1
                parsed_colors[idx] = []
        if invalid_colors > 0:
            errors.append(f"Found {invalid_colors} cards with invalid or unknown color keys.")

    # 5. Creature power/toughness invariants (when stat columns exist)
    has_pt = {"power", "toughness"}.issubset(generated_df.columns)
    is_creature = generated_df["primary_type"] == "Creature"
    if has_tags:
        is_creature = is_creature | generated_df["type_tags"].apply(lambda t: "Creature" in parse_list_field(t))
    creature_count = int(is_creature.sum())

    if has_pt:
        creatures = generated_df[is_creature]
        non_creatures = generated_df[~is_creature]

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

    # 6. Phase 2/2.5 keyword & ability invariants (color pie, duplicates, compatibility, zero-power combat)
    if "keywords" in generated_df.columns or "abilities" in generated_df.columns:
        off_pie_kw = 0
        dup_kw = 0
        incompatible_kw = 0
        incompatible_kw_ab = 0
        off_pie_ab = 0
        dup_ab = 0
        zero_power_combat = 0
        non_creature_kit = 0

        for idx, row in generated_df.iterrows():
            kws = parse_list_field(row["keywords"]) if "keywords" in generated_df.columns else []
            abs_tags = parse_list_field(row["abilities"]) if "abilities" in generated_df.columns else []

            if not bool(is_creature.loc[idx]):
                if kws or abs_tags:
                    non_creature_kit += 1
                continue

            if len(kws) != len(set(kws)):
                dup_kw += 1
            if len(abs_tags) != len(set(abs_tags)):
                dup_ab += 1

            c_list = parsed_colors.get(idx, []) if has_color else []
            allowed_kws = _allowed_pie_set(c_list, COLOR_PIE_KEYWORDS)
            if any(k not in allowed_kws for k in kws):
                off_pie_kw += 1

            for i in range(len(kws)):
                for j in range(i + 1, len(kws)):
                    if frozenset({kws[i], kws[j]}) in INCOMPATIBLE_KEYWORD_PAIRS:
                        incompatible_kw += 1

            for k in kws:
                for a in abs_tags:
                    if (k, a) in INCOMPATIBLE_KEYWORD_ABILITY_PAIRS:
                        incompatible_kw_ab += 1

            allowed_abs = _allowed_pie_set(c_list, COLOR_PIE_ABILITIES)
            if any(a not in allowed_abs for a in abs_tags):
                off_pie_ab += 1

            if has_pt and pd.notna(row["power"]) and int(row["power"]) == 0:
                if any(k in COMBAT_KEYWORDS_REQUIRE_POWER for k in kws) or any(
                    a in COMBAT_ABILITIES_REQUIRE_POWER for a in abs_tags
                ):
                    zero_power_combat += 1

        if non_creature_kit > 0:
            errors.append(f"Found {non_creature_kit} non-Creature cards with creature keywords/abilities.")
        if dup_kw > 0:
            errors.append(f"Found {dup_kw} Creature cards with duplicate keywords.")
        if dup_ab > 0:
            errors.append(f"Found {dup_ab} Creature cards with duplicate abilities.")
        if off_pie_kw > 0:
            errors.append(f"Found {off_pie_kw} Creature cards with off-pie keywords.")
        if incompatible_kw > 0:
            errors.append(f"Found {incompatible_kw} Creature cards with incompatible keyword pairs.")
        if incompatible_kw_ab > 0:
            errors.append(f"Found {incompatible_kw_ab} Creature cards with incompatible keyword-ability pairs.")
        if off_pie_ab > 0:
            errors.append(f"Found {off_pie_ab} Creature cards with off-pie abilities.")
        if zero_power_combat > 0:
            errors.append(f"Found {zero_power_combat} zero-power Creature cards with combat keywords or attack triggers.")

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
