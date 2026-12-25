"""Tests for Phase 3 card synthesis: mana costs, type lines, rules text, naming, and validation."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from data.data_loader import load_offline_datasets
from generation.name_generator import synthesize_card_name
from generation.set_generator import sample_set_with_stats
from generation.text_synthesizer import synthesize_card_rules, synthesize_type_line
from generation.validators import validate_generated_set
from models.color_model import extract_color_identity_list
from models.keywords_model import extract_creature_ability_flags
from models.mana_cost_model import (
    CANONICAL_THREE_COLOR_ORDER,
    CANONICAL_TWO_COLOR_ORDER,
    fit_mana_cost_model,
    order_colors_for_mana_cost,
    synthesize_mana_cost,
)
from models.model_utils import load_model_from_disk
from models.rarity_model import RarityModel
from mtg_dataclasses.card_models import GeneratedCard
from scripts.run_poc import load_poc_models, write_generated_set_csv
from utils.constants import (
    ABILITY_FEATURES,
    EVERGREEN_KEYWORDS,
    MAX_TAGS_BY_RARITY,
    type_priority,
)
from utils.data_pipeline import preprocess_raw_card_data
from utils.feature_extraction_utils import extract_draw_count, parse_mana_cost_cmc

REPO_ROOT = Path(__file__).resolve().parent.parent
MODELS_DIR = REPO_ROOT / "models" / "saved"


class TestManaCostModelAndSynthesis:
    def test_canonical_two_and_three_color_ordering(self):
        # All 10 two-color pairs match canonical MTG wheel ordering regardless of input order
        for color_set, expected in CANONICAL_TWO_COLOR_ORDER.items():
            assert tuple(order_colors_for_mana_cost(sorted(color_set))) == expected
            assert tuple(order_colors_for_mana_cost(sorted(color_set, reverse=True))) == expected

        # All 10 three-color shards and wedges match canonical MTG ordering
        for color_set, expected in CANONICAL_THREE_COLOR_ORDER.items():
            assert tuple(order_colors_for_mana_cost(sorted(color_set))) == expected
            assert tuple(order_colors_for_mana_cost(sorted(color_set, reverse=True))) == expected

        # Spot-check iconic enemy/wedge pairs
        assert order_colors_for_mana_cost(["W", "R"]) == ["R", "W"]
        assert order_colors_for_mana_cost(["U", "G"]) == ["G", "U"]
        assert order_colors_for_mana_cost(["G", "W", "U"]) == ["G", "W", "U"]
        assert order_colors_for_mana_cost(["W", "B", "R"]) == ["R", "W", "B"]

    def test_fit_and_synthesize_mana_cost_invariants(self):
        ds = load_offline_datasets(models_dir=MODELS_DIR)
        cards = preprocess_raw_card_data(ds["cards"], type_priority, exclude_basic_lands=True)
        model = fit_mana_cost_model(cards)

        assert model["n_samples"] > 2000
        assert "mythic" in model["posterior_by_rarity"]
        # Rarity progression: mythics should have higher mean colored pips than commons
        means = model["training_summary"]["mean_colored_pips_by_rarity"]
        assert means["mythic"] > means["rare"] > means["uncommon"] > means["common"]

        rng = np.random.default_rng(123)

        # Lands -> empty mana cost
        assert synthesize_mana_cost(0, ["W", "U"], "rare", model, is_land=True, rng=rng) == ""
        # 0-CMC non-land -> {0}
        assert synthesize_mana_cost(0, [], "common", model, is_land=False, rng=rng) == "{0}"
        # Colorless non-land -> {N}
        assert synthesize_mana_cost(4, [], "uncommon", model, is_land=False, rng=rng) == "{4}"

        # Colored mono/multi non-lands always preserve exact CMC and exact color set
        test_cases = [
            (1, ["W"], "common"),
            (2, ["U"], "uncommon"),
            (3, ["R", "W"], "rare"),
            (4, ["G", "W", "U"], "mythic"),
            (5, ["B"], "mythic"),
            (6, ["U", "B"], "rare"),
            (7, ["B", "G"], "mythic"),
        ]
        for cmc, colors, rarity in test_cases:
            for _ in range(15):
                mc = synthesize_mana_cost(cmc, colors, rarity, model, is_land=False, rng=rng)
                assert parse_mana_cost_cmc(mc) == cmc, f"CMC mismatch: {mc} != {cmc}"
                assert set(extract_color_identity_list(mc)) == set(colors), f"Color mismatch: {mc} vs {colors}"

    def test_hybrid_fallback_when_colors_exceed_cmc(self):
        rng = np.random.default_rng(7)
        mc = synthesize_mana_cost(1, ["W", "U"], "uncommon", None, is_land=False, rng=rng)
        assert mc == "{W/U}"
        assert parse_mana_cost_cmc(mc) == 1
        assert set(extract_color_identity_list(mc)) == {"W", "U"}

        mc3 = synthesize_mana_cost(2, ["G", "W", "U"], "rare", None, is_land=False, rng=rng)
        assert parse_mana_cost_cmc(mc3) == 2
        assert set(extract_color_identity_list(mc3)) == {"G", "W", "U"}


class TestTypeLineRulesAndNaming:
    def test_synthesize_type_lines_for_all_primary_types_and_tags(self):
        rng = np.random.default_rng(99)
        tl_inst, sub_inst = synthesize_type_line("Instant", [], ["U"], rng=rng)
        assert tl_inst == "Instant" and sub_inst == ""

        tl_sorc, _ = synthesize_type_line("Sorcery", ["Legendary"], ["R"], rng=rng)
        assert tl_sorc == "Legendary Sorcery"

        tl_cr, sub_cr = synthesize_type_line("Creature", ["Legendary", "Artifact"], ["W"], rng=rng)
        assert tl_cr.startswith("Legendary Artifact Creature — ")
        assert sub_cr != ""

        tl_aura, _ = synthesize_type_line("Enchantment", ["Aura"], ["W"], rng=rng)
        assert tl_aura == "Enchantment — Aura"

        tl_eq, _ = synthesize_type_line("Artifact", ["Equipment"], [], rng=rng)
        assert tl_eq == "Artifact — Equipment"

        tl_veh, _ = synthesize_type_line("Artifact", ["Vehicle"], [], rng=rng)
        assert tl_veh == "Artifact — Vehicle"

        tl_pw, sub_pw = synthesize_type_line("Planeswalker", ["Legendary"], ["U"], rng=rng)
        assert tl_pw.startswith("Legendary Planeswalker — ")
        assert sub_pw in {"Jace", "Teferi", "Tamiyo", "Narset"}

    @pytest.mark.parametrize("kw", list(EVERGREEN_KEYWORDS))
    def test_creature_rules_emit_every_keyword(self, kw: str):
        rng = np.random.default_rng(42)
        out = synthesize_card_rules(
            primary_type="Creature",
            type_tags=[],
            colors=["W", "U", "B", "R", "G"],
            cmc=4,
            rarity="rare",
            keywords=[kw],
            abilities=[],
            rng=rng,
        )
        assert out["loyalty"] is None
        first_line = out["oracle_text"].splitlines()[0].lower()
        assert kw.lower() in first_line
        if kw == "Ward":
            assert "ward {" in first_line

    @pytest.mark.parametrize("ability", list(ABILITY_FEATURES))
    def test_creature_rules_roundtrip_every_single_ability(self, ability: str):
        rng = np.random.default_rng(17)
        for color in (["W"], ["U"], ["B"], ["R"], ["G"], []):
            out = synthesize_card_rules(
                primary_type="Creature",
                type_tags=[],
                colors=color,
                cmc=4,
                rarity="uncommon",
                keywords=["Flying"],
                abilities=[ability],
                rng=rng,
            )
            assert out["loyalty"] is None
            text = out["oracle_text"]
            detected = extract_creature_ability_flags(text)
            assert detected.get(ability, 0) == 1, (
                f"Ability '{ability}' not round-tripped for colors={color}: oracle_text={text!r}"
            )

    def test_creature_rules_roundtrip_multi_ability_pairs(self):
        rng = np.random.default_rng(55)
        pairs = [
            ["draw", "loot_rummage"],
            ["self_etb", "tokens"],
            ["other_etb", "counters"],
            ["activated", "ramp"],
            ["dies", "creature_removal"],
            ["attack", "lifegain"],
            ["scry_surveil", "lifegain"],
            ["artifact_enchantment_removal", "graveyard_hate"],
        ]
        for pair in pairs:
            out = synthesize_card_rules(
                primary_type="Creature",
                type_tags=[],
                colors=["U", "R"],
                cmc=4,
                rarity="rare",
                keywords=["Haste"],
                abilities=pair,
                rng=rng,
            )
            text = out["oracle_text"]
            detected = extract_creature_ability_flags(text)
            for ab in pair:
                if ab == "draw" and "loot_rummage" in pair:
                    assert extract_draw_count(text) > 0
                else:
                    assert detected.get(ab, 0) == 1, f"Pair {pair} failed for '{ab}': {text!r}"

    def test_non_creature_rules_and_planeswalker_loyalty(self):
        rng = np.random.default_rng(31)
        for ptype, tags in [
            ("Instant", []),
            ("Sorcery", []),
            ("Enchantment", []),
            ("Enchantment", ["Aura"]),
            ("Artifact", []),
            ("Artifact", ["Equipment"]),
            ("Artifact", ["Vehicle"]),
            ("Land", []),
        ]:
            out = synthesize_card_rules(
                primary_type=ptype,
                type_tags=tags,
                colors=["W", "G"],
                cmc=0 if ptype == "Land" else 3,
                rarity="uncommon",
                rng=rng,
            )
            assert isinstance(out["oracle_text"], str) and len(out["oracle_text"].strip()) > 0
            assert out["loyalty"] is None

        pw_out = synthesize_card_rules(
            primary_type="Planeswalker",
            type_tags=["Legendary"],
            colors=["U"],
            cmc=4,
            rarity="mythic",
            rng=rng,
        )
        assert pw_out["loyalty"] is not None and pw_out["loyalty"] >= 3
        assert "+1:" in pw_out["oracle_text"]
        assert "−" in pw_out["oracle_text"]

    def test_name_generator_guarantees_set_uniqueness(self):
        rng = np.random.default_rng(2026)
        used: set[str] = set()
        for i in range(320):
            ptype = ["Creature", "Instant", "Sorcery", "Enchantment", "Artifact", "Land", "Planeswalker"][i % 7]
            colors = [["W"], ["U"], ["B"], ["R"], ["G"], ["W", "U"], []][i % 7]
            name = synthesize_card_name(
                primary_type=ptype,
                type_tags=["Legendary"] if i % 11 == 0 else [],
                colors=colors,
                rarity="mythic" if ptype == "Planeswalker" else "common",
                used_names=used,
                rng=rng,
            )
            assert name.strip() != ""
        assert len(used) == 320


class TestPhase3EndToEndAndValidation:
    def test_saved_mana_cost_model_passes_schema_validation(self):
        model = load_model_from_disk("mana_cost_model", "1", folder_path=str(MODELS_DIR))
        assert "posterior_by_cell" in model
        assert "extra_pip_bins" in model
        assert model["n_samples"] > 2000

    def test_end_to_end_generation_render_and_csv_roundtrip(self, tmp_path: Path):
        bundle = load_poc_models(models_dir=str(MODELS_DIR))
        rarity_counts = RarityModel().calculate_rarity_counts(249)
        df = sample_set_with_stats(
            rarity_counts=rarity_counts,
            primary_model=bundle["primary_model"],
            combo_models=bundle["combo_model"],
            cmc_model=bundle["cmc_model"],
            stats_model=bundle["stat_model"],
            power_share_config=bundle["power_share_model"],
            keyword_model=bundle["keyword_model"],
            cost_model=bundle["cost_model"],
            color_model=bundle["color_model"],
            mana_cost_model=bundle["mana_cost_model"],
            set_name="Phase3TestSet",
            rng=np.random.default_rng(42),
        )

        # Validate live DataFrame
        res = validate_generated_set(df, expected_rarity_counts=rarity_counts, max_tags_by_rarity=MAX_TAGS_BY_RARITY)
        assert res.is_valid, f"Validation errors: {res.errors}"
        assert df["card_name"].nunique() == len(df)

        # Render ASCII cards for every primary type present
        for ptype in df["primary_type"].unique():
            row = df[df["primary_type"] == ptype].iloc[0]
            card = GeneratedCard.from_row(row)
            rendered = card.render_text_card()
            assert card.card_name in rendered
            assert card.type_line in rendered
            if ptype == "Creature":
                assert f"{card.power}/{card.toughness}" in rendered
            elif ptype == "Planeswalker":
                assert f"Loyalty: {card.loyalty}" in rendered

        # CSV round-trip must also pass full validation
        csv_path = tmp_path / "phase3_set.csv"
        write_generated_set_csv(df, csv_path)
        reloaded = pd.read_csv(csv_path)
        res_csv = validate_generated_set(
            reloaded,
            expected_rarity_counts=rarity_counts,
            max_tags_by_rarity=MAX_TAGS_BY_RARITY,
        )
        assert res_csv.is_valid, f"CSV roundtrip validation errors: {res_csv.errors}"

    def test_validator_catches_phase3_violations(self):
        bundle = load_poc_models(models_dir=str(MODELS_DIR))
        rarity_counts = RarityModel().calculate_rarity_counts(60)
        base_df = sample_set_with_stats(
            rarity_counts=rarity_counts,
            primary_model=bundle["primary_model"],
            combo_models=bundle["combo_model"],
            cmc_model=bundle["cmc_model"],
            stats_model=bundle["stat_model"],
            power_share_config=bundle["power_share_model"],
            keyword_model=bundle["keyword_model"],
            cost_model=bundle["cost_model"],
            color_model=bundle["color_model"],
            mana_cost_model=bundle["mana_cost_model"],
            set_name="NegTest",
            rng=np.random.default_rng(7),
        )
        assert validate_generated_set(base_df).is_valid

        # 1. Bad mana_cost CMC mismatch
        bad_cmc = base_df.copy()
        nl_idx = bad_cmc[bad_cmc["primary_type"] != "Land"].index[0]
        bad_cmc.at[nl_idx, "mana_cost"] = "{9}{W}"
        bad_cmc.at[nl_idx, "cmc"] = 2
        res1 = validate_generated_set(bad_cmc)
        assert not res1.is_valid
        assert any("parse_mana_cost_cmc(mana_cost) != cmc" in e for e in res1.errors)

        # 2. Bad mana_cost color identity mismatch
        bad_col = base_df.copy()
        bad_col.at[nl_idx, "colors"] = ["W"]
        bad_col.at[nl_idx, "cmc"] = 2
        bad_col.at[nl_idx, "mana_cost"] = "{1}{U}"
        res2 = validate_generated_set(bad_col)
        assert not res2.is_valid
        assert any("mana_cost colors" in e for e in res2.errors)

        # 3. Duplicate card_name
        bad_dup = base_df.copy()
        bad_dup.at[1, "card_name"] = bad_dup.at[0, "card_name"]
        res3 = validate_generated_set(bad_dup)
        assert not res3.is_valid
        assert any("duplicate card_name" in e for e in res3.errors)

        # 4. Creature missing keyword in oracle_text
        bad_kw = base_df.copy()
        cr_idx = bad_kw[bad_kw["primary_type"] == "Creature"].index[0]
        bad_kw.at[cr_idx, "colors"] = ["W"]
        bad_kw.at[cr_idx, "cmc"] = 2
        bad_kw.at[cr_idx, "mana_cost"] = "{1}{W}"
        bad_kw.at[cr_idx, "keywords"] = ["Flying"]
        bad_kw.at[cr_idx, "oracle_text"] = ""
        res4 = validate_generated_set(bad_kw)
        assert not res4.is_valid
        assert any("keyword" in e.lower() for e in res4.errors)

        # 5. Creature missing sampled ability in oracle_text
        bad_ab = base_df.copy()
        bad_ab.at[cr_idx, "colors"] = ["U"]
        bad_ab.at[cr_idx, "cmc"] = 3
        bad_ab.at[cr_idx, "mana_cost"] = "{2}{U}"
        bad_ab.at[cr_idx, "keywords"] = []
        bad_ab.at[cr_idx, "abilities"] = ["draw"]
        bad_ab.at[cr_idx, "oracle_text"] = "This creature can't be blocked."
        res5 = validate_generated_set(bad_ab)
        assert not res5.is_valid
        assert any("ability" in e.lower() or "abilities" in e.lower() for e in res5.errors)

        # 6. Non-Planeswalker with non-null loyalty
        bad_loy = base_df.copy()
        bad_loy.at[cr_idx, "loyalty"] = 4
        res6 = validate_generated_set(bad_loy)
        assert not res6.is_valid
        assert any("loyalty" in e.lower() for e in res6.errors)

        # 7. Non-empty Land mana_cost
        land_rows = base_df[base_df["primary_type"] == "Land"]
        if len(land_rows) > 0:
            bad_land = base_df.copy()
            l_idx = land_rows.index[0]
            bad_land.at[l_idx, "mana_cost"] = "{1}"
            res7 = validate_generated_set(bad_land)
            assert not res7.is_valid
            assert any("Land cards with non-empty mana_cost" in e for e in res7.errors)
