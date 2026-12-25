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

    # 7. Phase 3 synthesis invariants (mana_cost, card_name, type_line, oracle_text, loyalty)
    if "mana_cost" in generated_df.columns:
        from models.color_model import extract_color_identity_list
        from utils.feature_extraction_utils import parse_mana_cost_cmc

        bad_land_mc = 0
        missing_nonland_mc = 0
        cmc_mismatch = 0
        color_mismatch = 0

        for idx, row in generated_df.iterrows():
            raw_mc = row["mana_cost"]
            mc = "" if (raw_mc is None or (isinstance(raw_mc, float) and pd.isna(raw_mc))) else str(raw_mc).strip()
            if bool(is_land.loc[idx]):
                if mc != "":
                    bad_land_mc += 1
                continue
            if not mc:
                missing_nonland_mc += 1
                continue
            if parse_mana_cost_cmc(mc) != int(row["cmc"]):
                cmc_mismatch += 1
            if has_color:
                mc_colors = extract_color_identity_list(mc)
                if set(mc_colors) != set(parsed_colors.get(idx, [])):
                    color_mismatch += 1

        if bad_land_mc > 0:
            errors.append(f"Found {bad_land_mc} Land cards with non-empty mana_cost.")
        if missing_nonland_mc > 0:
            errors.append(f"Found {missing_nonland_mc} non-Land cards with empty mana_cost.")
        if cmc_mismatch > 0:
            errors.append(f"Found {cmc_mismatch} cards where parse_mana_cost_cmc(mana_cost) != cmc.")
        if color_mismatch > 0:
            errors.append(f"Found {color_mismatch} cards where mana_cost colors do not match card color identity.")

    if "card_name" in generated_df.columns:
        names = [
            "" if (v is None or (isinstance(v, float) and pd.isna(v))) else str(v).strip()
            for v in generated_df["card_name"]
        ]
        empty_names = sum(1 for n in names if not n)
        if empty_names > 0:
            errors.append(f"Found {empty_names} cards with empty card_name.")
        dup_names = len(names) - len(set(names))
        if dup_names > 0:
            errors.append(f"Found {dup_names} duplicate card_name entries in set.")

    if "type_line" in generated_df.columns:
        bad_type_line = 0
        for idx, row in generated_df.iterrows():
            raw_tl = row["type_line"]
            tl = "" if (raw_tl is None or (isinstance(raw_tl, float) and pd.isna(raw_tl))) else str(raw_tl).strip()
            pt = str(row["primary_type"])
            tags = parse_list_field(row["type_tags"]) if has_tags else []
            if not tl or pt not in tl:
                bad_type_line += 1
            elif ("Legendary" in tags or pt == "Planeswalker") and "Legendary" not in tl:
                bad_type_line += 1
        if bad_type_line > 0:
            errors.append(f"Found {bad_type_line} cards with missing or inconsistent type_line.")

    if "oracle_text" in generated_df.columns and ("keywords" in generated_df.columns or "abilities" in generated_df.columns):
        from models.keywords_model import extract_creature_ability_flags
        from utils.feature_extraction_utils import extract_draw_count

        kw_text_mismatch = 0
        ab_text_mismatch = 0
        for idx, row in generated_df.iterrows():
            if not bool(is_creature.loc[idx]):
                continue
            raw_ot = row["oracle_text"]
            ot = "" if (raw_ot is None or (isinstance(raw_ot, float) and pd.isna(raw_ot))) else str(raw_ot)
            ot_low = ot.lower()
            kws = parse_list_field(row["keywords"]) if "keywords" in generated_df.columns else []
            abs_tags = parse_list_field(row["abilities"]) if "abilities" in generated_df.columns else []
            if any(k.lower() not in ot_low for k in kws):
                kw_text_mismatch += 1
            if abs_tags:
                detected = extract_creature_ability_flags(ot)
                for a in abs_tags:
                    if a == "draw" and "loot_rummage" in abs_tags:
                        if extract_draw_count(ot) <= 0:
                            ab_text_mismatch += 1
                            break
                    elif detected.get(a, 0) != 1:
                        ab_text_mismatch += 1
                        break
        if kw_text_mismatch > 0:
            errors.append(f"Found {kw_text_mismatch} Creature cards whose oracle_text is missing sampled keywords.")
        if ab_text_mismatch > 0:
            errors.append(f"Found {ab_text_mismatch} Creature cards whose oracle_text does not match sampled abilities.")

    if "loyalty" in generated_df.columns:
        is_pw = generated_df["primary_type"] == "Planeswalker"
        bad_pw_loyalty = generated_df[is_pw & (generated_df["loyalty"].isna() | (generated_df["loyalty"] < 1))]
        if len(bad_pw_loyalty) > 0:
            errors.append(f"Found {len(bad_pw_loyalty)} Planeswalker cards missing valid loyalty >= 1.")
        non_pw_loyalty = generated_df[(~is_pw) & generated_df["loyalty"].notna()]
        if len(non_pw_loyalty) > 0:
            errors.append(f"Found {len(non_pw_loyalty)} non-Planeswalker cards with loyalty assigned.")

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
