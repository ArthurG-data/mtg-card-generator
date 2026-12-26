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


class TestAstraReviewRegressions:
    """Regression suite covering every finding from GPT-6.3 Astra's PR #4 review."""

    def test_c1_other_etb_tokens_nontoken_and_validator_rejects_loop(self):
        rng = np.random.default_rng(101)
        for color in (["W"], ["U"], ["B"], ["R"], ["G"], ["W", "G"], []):
            out = synthesize_card_rules(
                primary_type="Creature",
                type_tags=[],
                colors=color,
                cmc=3,
                rarity="uncommon",
                keywords=[],
                abilities=["other_etb", "tokens"],
                rng=rng,
            )
            text = out["oracle_text"]
            assert "another nontoken creature enters under your control" in text.lower()
            flags = extract_creature_ability_flags(text)
            assert flags["other_etb"] == 1
            assert flags["tokens"] == 1

        # Validator must reject a mandatory infinite token loop
        bundle = load_poc_models(models_dir=str(MODELS_DIR))
        rarity_counts = RarityModel().calculate_rarity_counts(60)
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
            set_name="LoopCheck",
            rng=np.random.default_rng(11),
        )
        cr_idx = df[df["primary_type"] == "Creature"].index[0]
        df.at[cr_idx, "colors"] = ["R"]
        df.at[cr_idx, "cmc"] = 2
        df.at[cr_idx, "mana_cost"] = "{1}{R}"
        df.at[cr_idx, "keywords"] = []
        df.at[cr_idx, "abilities"] = ["other_etb", "tokens"]
        df.at[cr_idx, "oracle_text"] = (
            "Whenever another creature enters under your control, create a 1/1 red Goblin creature token."
        )
        res = validate_generated_set(df, require_synthesis=True)
        assert not res.is_valid
        assert any("infinite token-generation loop" in e.lower() for e in res.errors)

    def test_h1_death_triggers_never_modify_or_fight_dead_source(self):
        rng = np.random.default_rng(202)
        for color in (["W"], ["U"], ["B"], ["R"], ["G"], []):
            out_cnt = synthesize_card_rules(
                primary_type="Creature",
                type_tags=[],
                colors=color,
                cmc=3,
                rarity="common",
                keywords=[],
                abilities=["dies", "counters"],
                rng=rng,
            )
            txt = out_cnt["oracle_text"]
            assert "on this creature" not in txt.lower()
            assert "target creature you control" in txt.lower()
            flags = extract_creature_ability_flags(txt)
            assert flags["dies"] == 1 and flags["counters"] == 1

            out_rem = synthesize_card_rules(
                primary_type="Creature",
                type_tags=[],
                colors=["G"],
                cmc=4,
                rarity="uncommon",
                keywords=[],
                abilities=["dies", "creature_removal"],
                rng=rng,
            )
            txt_rem = out_rem["oracle_text"]
            assert "fights" not in txt_rem.lower()
            flags_rem = extract_creature_ability_flags(txt_rem)
            assert flags_rem["dies"] == 1 and flags_rem["creature_removal"] == 1

        # Validator rejects dead-creature self-buff and dead-creature fight
        bundle = load_poc_models(models_dir=str(MODELS_DIR))
        rarity_counts = RarityModel().calculate_rarity_counts(60)
        base = sample_set_with_stats(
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
            set_name="DiesCheck",
            rng=np.random.default_rng(12),
        )
        cr_idx = base[base["primary_type"] == "Creature"].index[0]

        bad_self_mod = base.copy()
        bad_self_mod.at[cr_idx, "colors"] = ["B"]
        bad_self_mod.at[cr_idx, "cmc"] = 3
        bad_self_mod.at[cr_idx, "mana_cost"] = "{2}{B}"
        bad_self_mod.at[cr_idx, "keywords"] = []
        bad_self_mod.at[cr_idx, "abilities"] = ["dies", "counters"]
        bad_self_mod.at[cr_idx, "oracle_text"] = "When this creature dies, put a +1/+1 counter on this creature."
        r1 = validate_generated_set(bad_self_mod, require_synthesis=True)
        assert not r1.is_valid
        assert any("dies" in e.lower() or "dead" in e.lower() for e in r1.errors)

        bad_fight = base.copy()
        bad_fight.at[cr_idx, "colors"] = ["G"]
        bad_fight.at[cr_idx, "cmc"] = 3
        bad_fight.at[cr_idx, "mana_cost"] = "{2}{G}"
        bad_fight.at[cr_idx, "keywords"] = []
        bad_fight.at[cr_idx, "abilities"] = ["dies", "creature_removal"]
        bad_fight.at[cr_idx, "oracle_text"] = (
            "When this creature dies, this creature fights up to one target creature you don't control."
        )
        r2 = validate_generated_set(bad_fight, require_synthesis=True)
        assert not r2.is_valid
        assert any("dies" in e.lower() or "dead" in e.lower() for e in r2.errors)

    def test_h2_artifact_and_enchantment_lands_preserve_land_type_line(self):
        rng = np.random.default_rng(303)
        tl_art_land, _ = synthesize_type_line("Artifact", ["Land"], [], rng=rng)
        assert tl_art_land == "Artifact Land"

        tl_ench_land, _ = synthesize_type_line("Enchantment", ["Land"], [], rng=rng)
        assert tl_ench_land == "Enchantment Land"

        tl_leg_art_land, _ = synthesize_type_line("Artifact", ["Legendary", "Land"], [], rng=rng)
        assert tl_leg_art_land == "Legendary Artifact Land"

        # Validator rejects a Land-tagged Artifact whose type_line omits 'Land'
        bundle = load_poc_models(models_dir=str(MODELS_DIR))
        rarity_counts = RarityModel().calculate_rarity_counts(60)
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
            set_name="LandTagCheck",
            rng=np.random.default_rng(13),
        )
        art_idx = df[df["primary_type"] == "Artifact"].index[0]
        df.at[art_idx, "type_tags"] = ["Land"]
        df.at[art_idx, "cmc"] = 0
        df.at[art_idx, "colors"] = []
        df.at[art_idx, "mana_cost"] = ""
        df.at[art_idx, "type_line"] = "Artifact"
        res = validate_generated_set(df, require_synthesis=True)
        assert not res.is_valid
        assert any("inconsistent type_line" in e.lower() for e in res.errors)

    def test_h3_strict_validator_schema_syntax_and_structural_checks(self):
        bundle = load_poc_models(models_dir=str(MODELS_DIR))
        rarity_counts = RarityModel().calculate_rarity_counts(60)
        base = sample_set_with_stats(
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
            set_name="StrictVal",
            rng=np.random.default_rng(14),
        )
        assert validate_generated_set(base, require_synthesis=True).is_valid

        # Partial Phase 3 schema (missing oracle_text) must fail
        partial = base.drop(columns=["oracle_text"])
        r_partial = validate_generated_set(partial)
        assert not r_partial.is_valid
        assert any("oracle_text" in e for e in r_partial.errors)

        # Phase 2.5 skeleton fails when require_synthesis=True
        skel = sample_set_with_stats(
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
            set_name="SkelOnly",
            rng=np.random.default_rng(14),
            synthesize_cards=False,
        )
        assert validate_generated_set(skel, require_synthesis=False).is_valid
        assert not validate_generated_set(skel, require_synthesis=True).is_valid

        # Empty Instant oracle_text must fail
        inst_idx = base[base["primary_type"] == "Instant"].index[0]
        bad_inst = base.copy()
        bad_inst.at[inst_idx, "oracle_text"] = ""
        assert not validate_generated_set(bad_inst, require_synthesis=True).is_valid

        # Prepended {X} in mana_cost must fail strict mana symbol syntax
        bad_x = base.copy()
        bad_x.at[inst_idx, "mana_cost"] = "{X}" + str(bad_x.at[inst_idx, "mana_cost"])
        r_x = validate_generated_set(bad_x, require_synthesis=True)
        assert not r_x.is_valid
        assert any("mana_cost" in e.lower() for e in r_x.errors)

        # Vehicle without Crew must fail
        art_idx = base[base["primary_type"] == "Artifact"].index[0]
        bad_veh = base.copy()
        bad_veh.at[art_idx, "type_tags"] = ["Vehicle"]
        bad_veh.at[art_idx, "type_line"] = "Artifact — Vehicle"
        bad_veh.at[art_idx, "oracle_text"] = "{T}: Add {C}."
        r_veh = validate_generated_set(bad_veh, require_synthesis=True)
        assert not r_veh.is_valid
        assert any("subtype mechanics" in e.lower() for e in r_veh.errors)

        # Enchantment with spell-like removal must fail
        ench_idx = base[base["primary_type"] == "Enchantment"].index[0]
        bad_ench = base.copy()
        bad_ench.at[ench_idx, "type_tags"] = []
        bad_ench.at[ench_idx, "type_line"] = "Enchantment"
        bad_ench.at[ench_idx, "oracle_text"] = "Destroy target creature."
        r_ench = validate_generated_set(bad_ench, require_synthesis=True)
        assert not r_ench.is_valid
        assert any("enchantment" in e.lower() for e in r_ench.errors)

    def test_h4_power_and_color_pie_guardrails(self):
        rng = np.random.default_rng(404)
        # Zero-mana non-land Artifact must not tap for free mana
        for _ in range(30):
            out = synthesize_card_rules("Artifact", [], [], cmc=0, rarity="rare", rng=rng)
            assert not out["oracle_text"].startswith("{T}: Add")

        # Unpaired creature draw must never emit free upkeep draw; black pays life
        for color in (["W"], ["U"], ["B"], ["R"], ["G"], []):
            out = synthesize_card_rules(
                "Creature", [], color, cmc=2, rarity="common", keywords=[], abilities=["draw"], rng=rng
            )
            assert "at the beginning of your upkeep, draw" not in out["oracle_text"].lower()
            if color == ["B"]:
                assert "lose 1 life" in out["oracle_text"].lower()

        # Colorless low-CMC Instant/Sorcery must not exile nonland permanents
        for pt in ("Instant", "Sorcery"):
            for cmc in (1, 2, 3, 4):
                for _ in range(10):
                    out = synthesize_card_rules(pt, [], [], cmc=cmc, rarity="rare", rng=rng)
                    assert "exile target nonland permanent" not in out["oracle_text"].lower()

    def test_m1_backward_compatible_positional_api_and_rng_decoupling(self):
        bundle = load_poc_models(models_dir=str(MODELS_DIR))
        rarity_counts = RarityModel().calculate_rarity_counts(60)

        # Legacy Phase 2.5 positional argument order (set_name, rng, max_cmc before mana_cost_model)
        df_on = sample_set_with_stats(
            rarity_counts,
            bundle["primary_model"],
            bundle["combo_model"],
            bundle["cmc_model"],
            bundle["stat_model"],
            bundle["power_share_model"],
            bundle["keyword_model"],
            bundle["cost_model"],
            bundle["color_model"],
            "PosTest",
            np.random.default_rng(99),
            10,
            mana_cost_model=bundle["mana_cost_model"],
            synthesize_cards=True,
        )
        df_off = sample_set_with_stats(
            rarity_counts,
            bundle["primary_model"],
            bundle["combo_model"],
            bundle["cmc_model"],
            bundle["stat_model"],
            bundle["power_share_model"],
            bundle["keyword_model"],
            bundle["cost_model"],
            bundle["color_model"],
            "PosTest",
            np.random.default_rng(99),
            10,
            mana_cost_model=bundle["mana_cost_model"],
            synthesize_cards=False,
        )
        base_cols = list(df_off.columns)
        assert df_on[base_cols].equals(df_off[base_cols])

    def test_m4_four_color_canonical_order_and_representability_errors(self):
        from models.mana_cost_model import CANONICAL_FOUR_COLOR_ORDER

        assert len(CANONICAL_FOUR_COLOR_ORDER) == 5
        for color_set, expected in CANONICAL_FOUR_COLOR_ORDER.items():
            assert tuple(order_colors_for_mana_cost(sorted(color_set))) == expected
            assert tuple(order_colors_for_mana_cost(sorted(color_set, reverse=True))) == expected

        rng = np.random.default_rng(505)
        # Colored card with cmc == 0 cannot be represented without dropping color
        with pytest.raises(ValueError, match="cmc=0"):
            synthesize_mana_cost(0, ["W"], "rare", None, is_land=False, rng=rng)

        # 3 colors with cmc == 1 exceeds 2 * cmc hybrid capacity
        with pytest.raises(ValueError, match="maximum representable colors"):
            synthesize_mana_cost(1, ["W", "U", "B"], "rare", None, is_land=False, rng=rng)

    def test_m6_non_creature_text_diversity(self):
        rng = np.random.default_rng(606)
        land_texts = {
            synthesize_card_rules("Land", [], [], cmc=0, rarity=r, rng=rng)["oracle_text"]
            for r in ("common", "uncommon", "rare", "mythic")
            for _ in range(25)
        }
        assert len(land_texts) >= 15

        art_texts = {
            synthesize_card_rules("Artifact", [], [], cmc=c, rarity="uncommon", rng=rng)["oracle_text"]
            for c in (0, 2, 4, 6)
            for _ in range(15)
        }
        assert len(art_texts) >= 10

    def test_m7_pandas_nullable_string_pd_na_roundtrip(self):
        bundle = load_poc_models(models_dir=str(MODELS_DIR))
        rarity_counts = RarityModel().calculate_rarity_counts(60)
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
            set_name="NullableStr",
            rng=np.random.default_rng(707),
        )
        # Convert text columns to pandas nullable StringDtype and inject pd.NA for Lands / vanilla creatures
        for col in ("mana_cost", "oracle_text", "card_name", "type_line"):
            df[col] = df[col].astype("string")
        land_mask = df["primary_type"] == "Land"
        if land_mask.any():
            df.loc[land_mask, "mana_cost"] = pd.NA
        vanilla_mask = (df["primary_type"] == "Creature") & (df["oracle_text"] == "")
        if vanilla_mask.any():
            df.loc[vanilla_mask, "oracle_text"] = pd.NA

        res = validate_generated_set(df, require_synthesis=True)
        assert res.is_valid, f"Nullable string validation failed: {res.errors}"

        for idx in df.index[:15]:
            card = GeneratedCard.from_row(df.loc[idx])
            assert "<NA>" not in card.mana_cost
            assert "<NA>" not in card.oracle_text
            rendered = card.render_text_card()
            assert "<NA>" not in rendered

    def test_l1_l2_planeswalker_ultimate_grammar_roman_names_and_render_header(self):
        import re

        rng = np.random.default_rng(808)
        # L1: Planeswalker ultimate always strictly greater than starting loyalty
        for cmc in (3, 4, 5, 6, 7):
            for color in (["W"], ["U"], ["B"], ["R"], ["G"], ["W", "U"]):
                pw = synthesize_card_rules("Planeswalker", ["Legendary"], color, cmc=cmc, rarity="mythic", rng=rng)
                ults = [int(m.group(1)) for m in re.finditer(r"^[−-](\d+):", pw["oracle_text"], re.M)]
                assert ults and max(ults) > pw["loyalty"]

        # L2: Colorless multiple tokens never emit "flyings"
        tok_out = synthesize_card_rules(
            "Creature", [], [], cmc=6, rarity="rare", keywords=[], abilities=["self_etb", "tokens"], rng=rng
        )
        assert "flyings" not in tok_out["oracle_text"].lower()

        # L2: Collision fallback uses Roman numerals instead of "#2"
        used_pw: set[str] = set()
        pw_names = [
            synthesize_card_name("Planeswalker", ["Legendary"], ["U"], "mythic", "Jace", used_pw, rng=rng)
            for _ in range(30)
        ]
        assert len(used_pw) == 30
        assert all("#" not in n for n in pw_names)
        assert any(n.endswith(" II") for n in pw_names)

        # L2: Long card names never truncate mana_cost in render_text_card
        card = GeneratedCard(
            set_name="TEST",
            rarity_name="mythic",
            primary_type="Creature",
            type_tags=["Legendary"],
            cmc_bin="6+",
            cmc=9,
            colors=["W", "U", "B", "R", "G"],
            card_name="Grand Sovereign of the Eternal Shattered Horizon Vanguard",
            mana_cost="{4}{W}{U}{B}{R}{G}",
            type_line="Legendary Creature — Avatar",
            oracle_text="Flying, trample",
            power=8,
            toughness=8,
            loyalty=None,
            keywords=["Flying", "Trample"],
            abilities=[],
        )
        rendered = card.render_text_card(width=54)
        assert "{4}{W}{U}{B}{R}{G}" in rendered

    def test_rereview_h3_strict_semantic_rejections_and_m5_reconfigure(self):
        bundle = load_poc_models(models_dir=str(MODELS_DIR))
        rarity_counts = RarityModel().calculate_rarity_counts(60)
        base = sample_set_with_stats(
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
            set_name="ReReviewStrict",
            rng=np.random.default_rng(909),
        )
        assert validate_generated_set(base, require_synthesis=True).is_valid

        # H3-1: Instant with extra structural card types ("Instant Land Creature") must fail
        inst_idx = base[base["primary_type"] == "Instant"].index[0]
        bad_tl = base.copy()
        bad_tl.at[inst_idx, "type_tags"] = []
        bad_tl.at[inst_idx, "type_line"] = "Instant Land Creature"
        r1 = validate_generated_set(bad_tl, require_synthesis=True)
        assert not r1.is_valid
        assert any("inconsistent type_line" in e.lower() for e in r1.errors)

        # H3-2: Enchantment with spell-like temporary pump ("Target creature gets +2/+2 until end of turn.") must fail
        ench_idx = base[base["primary_type"] == "Enchantment"].index[0]
        bad_ench = base.copy()
        bad_ench.at[ench_idx, "type_tags"] = []
        bad_ench.at[ench_idx, "type_line"] = "Enchantment"
        bad_ench.at[ench_idx, "oracle_text"] = "Target creature gets +2/+2 until end of turn."
        r2 = validate_generated_set(bad_ench, require_synthesis=True)
        assert not r2.is_valid
        assert any("enchantment" in e.lower() for e in r2.errors)

        # H3-3: Saga containing only chapter III ("III — ...") must fail anchored chapter I check
        bad_saga = base.copy()
        bad_saga.at[ench_idx, "type_tags"] = ["Saga"]
        bad_saga.at[ench_idx, "type_line"] = "Enchantment — Saga"
        bad_saga.at[ench_idx, "oracle_text"] = "III — Draw two cards."
        r3 = validate_generated_set(bad_saga, require_synthesis=True)
        assert not r3.is_valid
        assert any("subtype mechanics" in e.lower() for e in r3.errors)

        # H3-4: Planeswalker subtype "Koth" named "Kothar, Impostor" must fail word-boundary check
        bad_pw = base.copy()
        pw_idx = bad_pw.index[0]
        bad_pw.at[pw_idx, "primary_type"] = "Planeswalker"
        bad_pw.at[pw_idx, "type_tags"] = ["Legendary"]
        bad_pw.at[pw_idx, "cmc"] = 4
        bad_pw.at[pw_idx, "colors"] = ["R"]
        bad_pw.at[pw_idx, "mana_cost"] = "{2}{R}{R}"
        bad_pw.at[pw_idx, "power"] = np.nan
        bad_pw.at[pw_idx, "toughness"] = np.nan
        bad_pw.at[pw_idx, "loyalty"] = 4
        bad_pw.at[pw_idx, "type_line"] = "Legendary Planeswalker — Koth"
        bad_pw.at[pw_idx, "card_name"] = "Kothar, Impostor"
        bad_pw.at[pw_idx, "oracle_text"] = "+1: Scry 1.\n−2: Deal 2 damage to target creature.\n−6: You get an emblem."
        r4 = validate_generated_set(bad_pw, require_synthesis=True)
        assert not r4.is_valid
        assert any("planeswalker" in e.lower() for e in r4.errors)

        # M5: Manually tagged Equipment creature must synthesize Reconfigure (not plain Equip) and pass validation
        rng = np.random.default_rng(910)
        eq_cr_tl, _ = synthesize_type_line("Creature", ["Artifact", "Equipment"], ["W"], rng=rng)
        assert eq_cr_tl.startswith("Artifact Creature — Equipment ")
        eq_cr_rules = synthesize_card_rules(
            "Creature", ["Artifact", "Equipment"], ["W"], cmc=3, rarity="rare", keywords=[], abilities=[], rng=rng
        )
        assert "Reconfigure {" in eq_cr_rules["oracle_text"]
        assert "\nEquip {" not in eq_cr_rules["oracle_text"]

        # Validator accepts Reconfigure on Equipment creature and rejects plain Equip on Equipment creature
        cr_idx = base[base["primary_type"] == "Creature"].index[0]
        good_eq_cr = base.copy()
        good_eq_cr.at[cr_idx, "type_tags"] = ["Artifact", "Equipment"]
        good_eq_cr.at[cr_idx, "type_line"] = "Artifact Creature — Equipment Angel"
        good_eq_cr.at[cr_idx, "keywords"] = []
        good_eq_cr.at[cr_idx, "abilities"] = []
        good_eq_cr.at[cr_idx, "oracle_text"] = "Equipped creature gets +2/+1.\nReconfigure {3}"
        assert validate_generated_set(good_eq_cr, require_synthesis=True).is_valid

        bad_eq_cr = good_eq_cr.copy()
        bad_eq_cr.at[cr_idx, "oracle_text"] = "Equipped creature gets +2/+1.\nEquip {3}"
        r5 = validate_generated_set(bad_eq_cr, require_synthesis=True)
        assert not r5.is_valid
        assert any("subtype mechanics" in e.lower() for e in r5.errors)

        # Common-balance notes: low-CMC other_etb draw is capped once/turn; 1-mana W enchantment has no anthem
        low_draw = synthesize_card_rules(
            "Creature", [], ["U"], cmc=1, rarity="common", keywords=[], abilities=["other_etb", "draw"], rng=rng
        )
        assert "once each turn" in low_draw["oracle_text"].lower()
        for _ in range(30):
            low_w_ench = synthesize_card_rules("Enchantment", [], ["W"], cmc=1, rarity="common", rng=rng)
            assert "creatures you control get +1/+1" not in low_w_ench["oracle_text"].lower()


