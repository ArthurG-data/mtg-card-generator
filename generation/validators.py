"""Validation rules for generated MTG cards and sets."""

from dataclasses import dataclass, field
import re
from typing import Any, Dict, List, Optional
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

PHASE3_SYNTHESIS_COLUMNS = ("card_name", "mana_cost", "type_line", "oracle_text", "loyalty")
_VALID_MANA_COST_RE = re.compile(r"^(?:\{(?:[0-9]|1[0-9]|20|[WUBRGC]|[WUBRG]/[WUBRG])\})+$")
_STRUCTURAL_CARD_TYPES = ("Artifact", "Enchantment", "Land", "Creature")
_STRUCTURAL_SUBTYPES = ("Aura", "Equipment", "Vehicle", "Saga")
_LOYALTY_ABILITY_RE = re.compile(r"^[+−\-]\d+:\s+\S", re.MULTILINE)
_LOYALTY_MINUS_RE = re.compile(r"^[−\-](\d+):", re.MULTILINE)
_SAGA_CHAPTER_I_RE = re.compile(r"^I(?:\s*,\s*II)?\s*—", re.MULTILINE)
_EQUIP_ABILITY_RE = re.compile(r"^equip\b", re.IGNORECASE | re.MULTILINE)
_RECONFIGURE_ABILITY_RE = re.compile(r"^reconfigure\s+\{", re.IGNORECASE | re.MULTILINE)
_AURA_ENCHANT_RE = re.compile(r"^enchant\s+\S", re.IGNORECASE | re.MULTILINE)
_VEHICLE_CREW_RE = re.compile(r"^crew\s+\d+", re.IGNORECASE | re.MULTILINE)
_ENCHANTMENT_PERM_LINE_RE = re.compile(
    r"^(?:when\b|whenever\b|at the beginning\b|creatures you control\b|other creatures\b|"
    r"all creatures\b|noncreature spells\b|colorless spells\b|spells you cast\b|"
    r"players can't\b|opponents can't\b|if\b|as long as\b|\{[^}]+\}[^.\n]*:)",
    re.IGNORECASE | re.MULTILINE,
)


@dataclass
class ValidationResult:
    is_valid: bool
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    summary: Dict[str, object] = field(default_factory=dict)


def _scalar_str(val: Any) -> str:
    """Normalize None, NaN, and pandas pd.NA scalars to '' without producing '<NA>' (M7)."""
    if val is None:
        return ""
    if isinstance(val, (list, tuple, dict, set)):
        return str(val)
    try:
        na = pd.isna(val)
        if isinstance(na, (bool, pd.BooleanDtype)) or getattr(na, "ndim", 0) == 0:
            if bool(na):
                return ""
    except (TypeError, ValueError):
        pass
    return str(val)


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
    require_synthesis: bool = False,
) -> ValidationResult:
    """
    Validate structural and MTG domain invariants for a generated set DataFrame
    (including CSV round-tripped DataFrames and pandas nullable string dtypes).

    When `require_synthesis=True` or any Phase 3 column is present, enforces the
    complete Phase 3 schema plus semantic rules-text invariants.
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

    starting_delta = {}
    if has_pt:
        is_vehicle = (
            generated_df["type_tags"].apply(lambda t: "Vehicle" in parse_list_field(t))
            if has_tags
            else pd.Series(False, index=generated_df.index)
        )
        creatures = generated_df[is_creature]
        vehicles = generated_df[is_vehicle & (~is_creature)]
        non_pt_cards = generated_df[~(is_creature | is_vehicle)]

        missing_pt = creatures[creatures["power"].isna() | creatures["toughness"].isna()]
        if len(missing_pt) > 0:
            errors.append(f"Found {len(missing_pt)} Creature cards missing power or toughness.")

        valid_creatures = creatures.dropna(subset=["power", "toughness"])
        if len(valid_creatures) > 0:
            bad_power = valid_creatures[valid_creatures["power"] < 0]
            if len(bad_power) > 0:
                errors.append(f"Found {len(bad_power)} Creature cards with negative power.")
            # Only stats present as the creature enters can save a printed 0/0.
            # Later triggers cannot supply missing toughness or combat power.
            if "oracle_text" in valid_creatures:
                from models.starting_size import counters

                for idx, text in valid_creatures["oracle_text"].items():
                    text = _scalar_str(text)
                    if "enters with" in text.lower():
                        starting_delta[idx] = counters(text).at_entry
            delta = valid_creatures.index.to_series().map(starting_delta).fillna(0)
            bad_toughness = valid_creatures[
                (valid_creatures["toughness"] < 0) | (valid_creatures["toughness"] + delta < 1)
            ]
            if len(bad_toughness) > 0:
                errors.append(f"Found {len(bad_toughness)} Creature cards with toughness < 1.")
            if "stats" in valid_creatures.columns:
                mismatch = valid_creatures[
                    valid_creatures["power"] + valid_creatures["toughness"] != valid_creatures["stats"]
                ]
                if len(mismatch) > 0:
                    errors.append(f"Found {len(mismatch)} Creature cards where power + toughness != stats.")

        if len(vehicles) > 0:
            veh_with_pt = vehicles.dropna(subset=["power", "toughness"])
            bad_veh_pt = veh_with_pt[(veh_with_pt["power"] < 1) | (veh_with_pt["toughness"] < 1)]
            if len(bad_veh_pt) > 0:
                errors.append(f"Found {len(bad_veh_pt)} Vehicle cards with invalid power/toughness (< 1).")
            partial_veh_pt = vehicles[vehicles["power"].isna() ^ vehicles["toughness"].isna()]
            if len(partial_veh_pt) > 0:
                errors.append(f"Found {len(partial_veh_pt)} Vehicle cards with only one of power/toughness set.")

        non_creature_pt = non_pt_cards[non_pt_cards["power"].notna() | non_pt_cards["toughness"].notna()]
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

            if has_pt and pd.notna(row["power"]) and int(row["power"]) + starting_delta.get(idx, 0) <= 0:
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

    # 7. Phase 3 synthesis invariants (complete schema, mana symbols, type tokens, semantics, loyalty)
    present_phase3_cols = [c for c in PHASE3_SYNTHESIS_COLUMNS if c in generated_df.columns]
    check_synthesis = require_synthesis or len(present_phase3_cols) > 0
    if check_synthesis:
        missing_phase3_cols = [c for c in PHASE3_SYNTHESIS_COLUMNS if c not in generated_df.columns]
        if missing_phase3_cols:
            errors.append(
                f"Incomplete Phase 3 synthesis schema; missing columns: {missing_phase3_cols}."
            )

    if "mana_cost" in generated_df.columns:
        from models.color_model import extract_color_identity_list
        from utils.feature_extraction_utils import parse_mana_cost_cmc

        bad_land_mc = 0
        missing_nonland_mc = 0
        invalid_mc_syntax = 0
        cmc_mismatch = 0
        color_mismatch = 0

        for idx, row in generated_df.iterrows():
            mc = _scalar_str(row["mana_cost"]).strip()
            if bool(is_land.loc[idx]):
                if mc != "":
                    bad_land_mc += 1
                continue
            if not mc:
                missing_nonland_mc += 1
                continue
            if not _VALID_MANA_COST_RE.match(mc):
                invalid_mc_syntax += 1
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
        if invalid_mc_syntax > 0:
            errors.append(f"Found {invalid_mc_syntax} cards with unsupported or malformed mana_cost symbols.")
        if cmc_mismatch > 0:
            errors.append(f"Found {cmc_mismatch} cards where parse_mana_cost_cmc(mana_cost) != cmc.")
        if color_mismatch > 0:
            errors.append(f"Found {color_mismatch} cards where mana_cost colors do not match card color identity.")

    if "card_name" in generated_df.columns:
        names = [_scalar_str(v).strip() for v in generated_df["card_name"]]
        empty_names = sum(1 for n in names if not n)
        if empty_names > 0:
            errors.append(f"Found {empty_names} cards with empty card_name.")
        dup_names = len(names) - len(set(names))
        if dup_names > 0:
            errors.append(f"Found {dup_names} duplicate card_name entries in set.")

    parsed_type_lines: Dict[Any, tuple[list[str], list[str]]] = {}
    if "type_line" in generated_df.columns:
        bad_type_line = 0
        for idx, row in generated_df.iterrows():
            tl = _scalar_str(row["type_line"]).strip()
            pt = str(row["primary_type"])
            tags = parse_list_field(row["type_tags"]) if has_tags else []
            if not tl:
                bad_type_line += 1
                continue
            if "—" in tl:
                lhs_part, rhs_part = tl.split("—", 1)
                lhs_tokens = lhs_part.strip().split()
                rhs_tokens = rhs_part.strip().split()
            else:
                lhs_tokens = tl.split()
                rhs_tokens = []
            parsed_type_lines[idx] = (lhs_tokens, rhs_tokens)

            lhs_set = set(lhs_tokens)
            rhs_set = set(rhs_tokens)
            # Bi-directional structural card-type, supertype, and subtype consistency (H2, H3)
            expected_lhs = {pt}
            for st in _STRUCTURAL_CARD_TYPES:
                if st in tags:
                    expected_lhs.add(st)
            if "Equipment" in tags or "Vehicle" in tags:
                expected_lhs.add("Artifact")
            if "Aura" in tags or "Saga" in tags:
                expected_lhs.add("Enchantment")
            if "Legendary" in tags or pt == "Planeswalker":
                expected_lhs.add("Legendary")
            if "Snow" in tags:
                expected_lhs.add("Snow")

            expected_struct_subs = {sub for sub in _STRUCTURAL_SUBTYPES if sub in tags}
            actual_struct_subs = rhs_set & set(_STRUCTURAL_SUBTYPES)

            type_ok = (
                len(lhs_tokens) == len(lhs_set)
                and lhs_set == expected_lhs
                and actual_struct_subs == expected_struct_subs
            )
            if pt == "Planeswalker" and not rhs_tokens:
                type_ok = False
            if not type_ok:
                bad_type_line += 1

        if bad_type_line > 0:
            errors.append(f"Found {bad_type_line} cards with missing or inconsistent type_line.")

    if "oracle_text" in generated_df.columns:
        from models.keywords_model import extract_creature_ability_flags
        from utils.feature_extraction_utils import extract_draw_count

        kw_text_mismatch = 0
        ab_text_mismatch = 0
        empty_noncreature_text = 0
        bad_subtype_mechanics = 0
        bad_enchantment_text = 0
        infinite_token_loop = 0
        dead_source_self_mod = 0
        bad_pw_text = 0

        for idx, row in generated_df.iterrows():
            ot = _scalar_str(row["oracle_text"]).strip()
            ot_low = ot.lower()
            pt = str(row["primary_type"])
            tags = parse_list_field(row["type_tags"]) if has_tags else []
            lhs_tokens, rhs_tokens = parsed_type_lines.get(idx, ([], []))
            rhs_set = set(rhs_tokens)
            card_is_creature = bool(is_creature.loc[idx])
            card_is_land = bool(is_land.loc[idx])

            # Semantic gameplay checks (C1: mandatory infinite token loop; H1: dead-source modification)
            for line in ot_low.split("\n"):
                if (
                    "whenever another creature enters" in line
                    and "nontoken" not in line
                    and "once each turn" not in line
                    and "create " in line
                    and "token" in line
                ):
                    infinite_token_loop += 1
                if "when this creature dies" in line and (
                    "on this creature" in line or "this creature fights" in line
                ):
                    dead_source_self_mod += 1

            # Anchored subtype mechanic requirements (H3, M5)
            if ("Aura" in tags or "Aura" in rhs_set) and not _AURA_ENCHANT_RE.search(ot):
                bad_subtype_mechanics += 1
            if "Equipment" in tags or "Equipment" in rhs_set:
                if card_is_creature:
                    # MTG CR 301.5c: Equipment creatures cannot use plain Equip; must use Reconfigure
                    if not _RECONFIGURE_ABILITY_RE.search(ot) or _EQUIP_ABILITY_RE.search(ot):
                        bad_subtype_mechanics += 1
                else:
                    if not _EQUIP_ABILITY_RE.search(ot):
                        bad_subtype_mechanics += 1
            if ("Vehicle" in tags or "Vehicle" in rhs_set) and not _VEHICLE_CREW_RE.search(ot):
                bad_subtype_mechanics += 1
            if ("Saga" in tags or "Saga" in rhs_set) and not _SAGA_CHAPTER_I_RE.search(ot):
                bad_subtype_mechanics += 1

            # Non-creature cards must have non-empty oracle_text (H3)
            if not card_is_creature and not ot:
                empty_noncreature_text += 1
                continue

            # Ordinary non-creature, non-land, non-Aura, non-Saga Enchantments must have permanent phrasing (H3)
            if (
                pt == "Enchantment"
                and not card_is_creature
                and not card_is_land
                and "Aura" not in tags
                and "Aura" not in rhs_set
                and "Saga" not in tags
                and "Saga" not in rhs_set
            ):
                if not _ENCHANTMENT_PERM_LINE_RE.search(ot):
                    bad_enchantment_text += 1

            # Planeswalker loyalty abilities & exact name/subtype word-boundary consistency (H3, L1)
            if pt == "Planeswalker":
                if not _LOYALTY_ABILITY_RE.search(ot):
                    bad_pw_text += 1
                elif "loyalty" in generated_df.columns and not pd.isna(row["loyalty"]):
                    loy_val = int(row["loyalty"])
                    minus_costs = [int(m) for m in _LOYALTY_MINUS_RE.findall(ot)]
                    if len(minus_costs) >= 2 and max(minus_costs) <= loy_val:
                        bad_pw_text += 1
                if "card_name" in generated_df.columns and rhs_tokens:
                    cname = _scalar_str(row["card_name"]).strip()
                    pw_sub = rhs_tokens[0]
                    if not re.match(rf"^{re.escape(pw_sub)}(?:\b|['’])", cname):
                        bad_pw_text += 1

            # Creature keyword & ability round-trip self-consistency
            if card_is_creature and ("keywords" in generated_df.columns or "abilities" in generated_df.columns):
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

        if infinite_token_loop > 0:
            errors.append(
                f"Found {infinite_token_loop} cards with a mandatory infinite token-generation loop."
            )
        if dead_source_self_mod > 0:
            errors.append(
                f"Found {dead_source_self_mod} cards whose death trigger attempts to modify or fight with the dead creature."
            )
        if empty_noncreature_text > 0:
            errors.append(f"Found {empty_noncreature_text} non-Creature cards with empty oracle_text.")
        if bad_subtype_mechanics > 0:
            errors.append(
                f"Found {bad_subtype_mechanics} Aura/Equipment/Vehicle/Saga cards missing required subtype mechanics."
            )
        if bad_enchantment_text > 0:
            errors.append(
                f"Found {bad_enchantment_text} Enchantment cards with non-permanent spell-only oracle_text."
            )
        if bad_pw_text > 0:
            errors.append(
                f"Found {bad_pw_text} Planeswalker cards with invalid loyalty abilities, immediately activatable ultimates, or name/subtype mismatch."
            )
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
