"""Unit and integration tests for Phase 4: archetypes, empirical subtypes, art/flavor synthesis, and exporters."""

from __future__ import annotations

import json
from pathlib import Path
import zipfile

import numpy as np
import pandas as pd
from PIL import Image
import pytest

from generation.archetype_planner import (
    SET_THEMES,
    apply_phase4_enrichment,
    compute_limited_set_report,
    get_theme_config,
)
from generation.art_prompt_synthesizer import synthesize_art_prompt, synthesize_flavor_text
from generation.exporters import (
    export_mse_set,
    export_scryfall_json,
    render_card_png,
    render_contact_sheet_png,
)
from generation.set_generator import sample_set_with_stats
from generation.validators import validate_generated_set
from models.model_utils import validate_model_schema
from models.rarity_model import RarityModel
from models.subtype_model import (
    detect_structural_subtype,
    fit_subtype_model,
    sample_structural_subtype,
    sample_vehicle_stats,
)
from mtg_dataclasses.card_models import GeneratedCard
from scripts.run_poc import DEFAULT_MODELS_DIR, load_poc_models
from utils.constants import MAX_TAGS_BY_RARITY


@pytest.fixture(scope="module")
def poc_bundle():
    return load_poc_models(models_dir=DEFAULT_MODELS_DIR)


def test_detect_structural_subtype():
    assert detect_structural_subtype("Enchantment", "Enchant creature\nEnchanted creature gets +2/+2.") == "Aura"
    assert detect_structural_subtype("Enchantment", "I — Draw a card.\nII — Create a token.") == "Saga"
    assert detect_structural_subtype("Enchantment", "Whenever a creature enters, gain 1 life.") == "none"
    assert detect_structural_subtype("Artifact", "Equipped creature gets +2/+0.\nEquip {2}") == "Equipment"
    assert detect_structural_subtype("Artifact", "Flying\nCrew 2") == "Vehicle"
    assert detect_structural_subtype("Artifact", "{T}: Add one mana of any color.") == "none"
    assert detect_structural_subtype("Creature", "Crew 2") == "none"


def test_fit_subtype_model_schema_and_rates(poc_bundle):
    training_cards = poc_bundle["primary_model"]["_training_data"]
    sm = fit_subtype_model(training_cards)
    validate_model_schema(sm, "subtype_model")
    assert sm["n_samples"] > 400
    assert sm["counts_summary"]["Enchantment"]["Aura"] > 0
    assert sm["counts_summary"]["Enchantment"]["Saga"] > 0
    assert sm["counts_summary"]["Artifact"]["Equipment"] > 0
    assert sm["counts_summary"]["Artifact"]["Vehicle"] > 0
    for ptype, dist in sm["global_by_primary"].items():
        assert abs(sum(dist.values()) - 1.0) < 1e-6, f"Global dist for {ptype} not normalized"
    for cell, dist in sm["by_primary_rarity"].items():
        assert abs(sum(dist.values()) - 1.0) < 1e-6, f"Cell dist for {cell} not normalized"


def test_sample_structural_subtype_respects_caps_and_gates(poc_bundle):
    sm = poc_bundle["subtype_model"]
    rng = np.random.default_rng(123)

    # Creature or Land tags never get structural subtypes
    for _ in range(30):
        assert sample_structural_subtype(sm, "Artifact", ["Creature"], "rare", 3, rng=rng) is None
        assert sample_structural_subtype(sm, "Enchantment", ["Land"], "rare", 0, rng=rng) is None

    # Common cap = 1: if 1 tag already exists, cannot add another tag
    for _ in range(30):
        assert sample_structural_subtype(sm, "Artifact", ["Legendary"], "common", 3, rng=rng, max_tags_by_rarity=MAX_TAGS_BY_RARITY) is None

    # CMC 1 Artifacts never become Vehicles (Vehicle requires CMC >= 2)
    sampled_cmc1 = {
        sample_structural_subtype(sm, "Artifact", [], "uncommon", 1, rng=rng, subtype_boost={"Vehicle": 100.0})
        for _ in range(60)
    }
    assert "Vehicle" not in sampled_cmc1

    # CMC 3 Artifacts with boosted Vehicle weight do sample Vehicles
    sampled_cmc3 = {
        sample_structural_subtype(sm, "Artifact", [], "uncommon", 3, rng=rng, subtype_boost={"Vehicle": 10.0})
        for _ in range(80)
    }
    assert "Vehicle" in sampled_cmc3


def test_sample_vehicle_stats_bounds():
    rng = np.random.default_rng(7)
    for cmc in (2, 3, 4, 5, 6):
        for rar in ("common", "uncommon", "rare", "mythic"):
            p, t, crew = sample_vehicle_stats(cmc, rar, rng=rng)
            assert p >= 2 and t >= 2
            assert 1 <= crew <= 4


def test_art_prompt_and_flavor_text_synthesis():
    rng = np.random.default_rng(99)
    creature_row = {
        "card_name": "Sunlit Griffin",
        "primary_type": "Creature",
        "type_line": "Creature — Griffin",
        "type_tags": [],
        "keywords": ["Flying", "Vigilance"],
        "oracle_text": "Flying, vigilance",
        "colors": ["W"],
    }
    prompt = synthesize_art_prompt(creature_row, archetype_name="Skyward Tempo", rng=rng)
    assert "Sunlit Griffin" in prompt
    assert "wings" in prompt.lower()
    assert "Skyward Tempo" in prompt

    flavor = synthesize_flavor_text(creature_row, plane_name="Aethelgard", archetype_name="Skyward Tempo", rng=rng)
    assert len(flavor) > 0

    # Planeswalkers, Sagas, and dense cards skip flavor text
    pw_row = {"card_name": "Elspeth, Dawnblade", "primary_type": "Planeswalker", "type_line": "Legendary Planeswalker — Elspeth", "type_tags": [], "oracle_text": "+1: Draw.", "colors": ["W"]}
    saga_row = {"card_name": "The Oath of Aethelgard", "primary_type": "Enchantment", "type_line": "Enchantment — Saga", "type_tags": ["Saga"], "oracle_text": "I — Draw.\nII — Scry 2.", "colors": ["U"]}
    dense_row = {"card_name": "Wordy Spell", "primary_type": "Sorcery", "type_line": "Sorcery", "type_tags": [], "oracle_text": "Line one.\nLine two.\nLine three.", "colors": ["B"]}
    assert synthesize_flavor_text(pw_row, rng=rng) == ""
    assert synthesize_flavor_text(saga_row, rng=rng) == ""
    assert synthesize_flavor_text(dense_row, rng=rng) == ""


def test_unknown_theme_raises():
    with pytest.raises(ValueError, match="Unknown set theme"):
        get_theme_config("nonexistent_theme")


def test_phase4_enrichment_strict_validation_across_20_seeds_and_all_themes(poc_bundle):
    rarity_counts = RarityModel().calculate_rarity_counts(249)
    themes = list(SET_THEMES.keys())
    total_subtypes = {"Aura": 0, "Saga": 0, "Equipment": 0, "Vehicle": 0}
    total_signposts = 0

    for seed in range(20):
        theme = themes[seed % len(themes)]
        rng = np.random.default_rng(seed)
        base_df = sample_set_with_stats(
            rarity_counts=rarity_counts,
            primary_model=poc_bundle["primary_model"],
            combo_models=poc_bundle["combo_model"],
            cmc_model=poc_bundle["cmc_model"],
            stats_model=poc_bundle["stat_model"],
            power_share_config=poc_bundle["power_share_model"],
            keyword_model=poc_bundle["keyword_model"],
            cost_model=poc_bundle["cost_model"],
            color_model=poc_bundle["color_model"],
            mana_cost_model=poc_bundle["mana_cost_model"],
            set_name=f"TEST_{theme}_{seed}",
            rng=rng,
        )
        base_cols = list(base_df.columns)
        enriched = apply_phase4_enrichment(
            base_df,
            theme=theme,
            subtype_model=poc_bundle["subtype_model"],
            rng=rng,
            max_tags_by_rarity=MAX_TAGS_BY_RARITY,
        )
        # Non-mutating
        assert list(base_df.columns) == base_cols

        # Strict validation passes with zero errors
        res = validate_generated_set(
            enriched,
            expected_rarity_counts=rarity_counts,
            max_tags_by_rarity=MAX_TAGS_BY_RARITY,
            require_synthesis=True,
        )
        assert res.is_valid, f"Seed {seed} ({theme}) failed validation: {res.errors}"

        # Collector numbers are unique 001..249
        assert sorted(enriched["collector_number"].tolist()) == [str(i).zfill(3) for i in range(1, 250)]
        assert enriched["art_prompt"].astype(str).str.len().min() > 20

        rep = compute_limited_set_report(enriched, theme=theme)
        for k, v in rep["subtype_counts"].items():
            total_subtypes[k] += v
        total_signposts += rep["signpost_count"]

        # Vehicles all have valid P/T >= 1 and Crew N
        vehicles = enriched[enriched["type_tags"].apply(lambda ts: "Vehicle" in ts)]
        for _, vrow in vehicles.iterrows():
            assert pd.notna(vrow["power"]) and int(vrow["power"]) >= 1
            assert pd.notna(vrow["toughness"]) and int(vrow["toughness"]) >= 1
            assert "Crew " in str(vrow["oracle_text"])

    for st, cnt in total_subtypes.items():
        assert cnt > 0, f"Expected nonzero {st} across 20 sets"
    assert total_signposts > 60


def test_validator_vehicle_pt_negative_cases():
    base_vehicle = {
        "set_name": "T",
        "rarity_name": "uncommon",
        "primary_type": "Artifact",
        "cmc": 3,
        "cmc_bin": "3",
        "combo_key": "none",
        "type_tags": ["Vehicle"],
        "color": "C",
        "colors": [],
        "power": 4.0,
        "toughness": 4.0,
        "stats": np.nan,
        "keywords": [],
        "abilities": [],
        "card_name": "Iron Cruiser",
        "mana_cost": "{3}",
        "type_line": "Artifact — Vehicle",
        "oracle_text": "Trample\nCrew 2",
        "loyalty": np.nan,
    }
    ok_res = validate_generated_set(pd.DataFrame([base_vehicle]), require_synthesis=True)
    assert ok_res.is_valid, ok_res.errors

    # Invalid Vehicle: power == 0
    bad_zero = dict(base_vehicle, power=0.0)
    assert not validate_generated_set(pd.DataFrame([bad_zero]), require_synthesis=True).is_valid

    # Invalid Vehicle: only power set without toughness
    bad_partial = dict(base_vehicle, toughness=np.nan)
    assert not validate_generated_set(pd.DataFrame([bad_partial]), require_synthesis=True).is_valid

    # Invalid non-Vehicle Artifact with P/T
    bad_non_veh = dict(base_vehicle, type_tags=[], type_line="Artifact", oracle_text="{T}: Add {C}.")
    assert not validate_generated_set(pd.DataFrame([bad_non_veh]), require_synthesis=True).is_valid


def test_generated_card_dataclass_phase4_roundtrip():
    row = pd.Series(
        {
            "set_name": "AET",
            "rarity_name": "uncommon",
            "primary_type": "Artifact",
            "cmc": 4,
            "cmc_bin": "4",
            "type_tags": ["Vehicle"],
            "color": "C",
            "colors": [],
            "power": 5,
            "toughness": 5,
            "card_name": "Brass Cruiser",
            "mana_cost": "{4}",
            "type_line": "Artifact — Vehicle",
            "oracle_text": "Trample\nCrew 3",
            "flavor_text": '"Built to outrun storms."',
            "art_prompt": "dramatic shot of Brass Cruiser",
            "archetype_tag": "RW: Forged Armory",
            "collector_number": "224",
            "is_signpost": False,
        }
    )
    card = GeneratedCard.from_row(row)
    assert card.is_vehicle
    assert not card.is_creature
    assert card.flavor_text == '"Built to outrun storms."'
    assert card.collector_number == "224"
    preview = card.render_text_card()
    assert "5/5" in preview
    assert "Built to outrun storms." in preview


def test_exporters_png_gallery_mse_and_scryfall_json(poc_bundle, tmp_path: Path):
    rarity_counts = RarityModel().calculate_rarity_counts(60)
    rng = np.random.default_rng(11)
    df = sample_set_with_stats(
        rarity_counts=rarity_counts,
        primary_model=poc_bundle["primary_model"],
        combo_models=poc_bundle["combo_model"],
        cmc_model=poc_bundle["cmc_model"],
        stats_model=poc_bundle["stat_model"],
        power_share_config=poc_bundle["power_share_model"],
        keyword_model=poc_bundle["keyword_model"],
        cost_model=poc_bundle["cost_model"],
        color_model=poc_bundle["color_model"],
        mana_cost_model=poc_bundle["mana_cost_model"],
        set_name="Export Test Set",
        rng=rng,
    )
    enriched = apply_phase4_enrichment(
        df,
        theme="artifacts_matter",
        subtype_model=poc_bundle["subtype_model"],
        rng=rng,
    )

    # 1. Single card PNG (including hybrid mana & Unicode minus & custom art image)
    art_file = tmp_path / "dummy_art.png"
    Image.new("RGB", (200, 140), (40, 90, 140)).save(art_file)

    pw_dict = {
        "card_name": "Kaya, Twilight Arbiter",
        "mana_cost": "{2}{W/B}{W/B}",
        "primary_type": "Planeswalker",
        "type_tags": [],
        "type_line": "Legendary Planeswalker — Kaya",
        "oracle_text": "+1: Exile target card from a graveyard.\n−2: Exile target creature.",
        "flavor_text": "",
        "art_prompt": "gothic portrait of Kaya",
        "rarity_name": "mythic",
        "colors": ["W", "B"],
        "loyalty": 4,
        "collector_number": "001",
        "archetype_tag": "WB: Relic Tithe",
    }
    card_png = tmp_path / "kaya.png"
    img = render_card_png(pw_dict, output_path=card_png, width=400, art_image_path=art_file, set_code="TST")
    assert card_png.exists()
    assert img.size == (400, 560)

    # 2. Contact sheet gallery PNG
    gallery_png = render_contact_sheet_png(enriched, output_path=tmp_path / "gallery.png", max_cards=8, cols=4, card_width=300, set_code="TST")
    assert gallery_png.exists()
    with Image.open(gallery_png) as gimg:
        assert gimg.width > 1200 and gimg.height > 800

    # 3. Magic Set Editor (.mse-set) ZIP archive
    mse_path = export_mse_set(enriched, output_path=tmp_path / "test.mse-set", set_name="Export Test Set", set_code="TST")
    assert mse_path.exists()
    with zipfile.ZipFile(mse_path, "r") as zf:
        assert "set" in zf.namelist()
        manifest = zf.read("set").decode("utf-8")
    assert "stylesheet: m15-altered" in manifest
    assert "set_code: TST" in manifest
    assert manifest.count("\ncard:\n") == len(enriched)

    # 4. Scryfall-compatible JSON
    json_path = export_scryfall_json(enriched, output_path=tmp_path / "test.json", set_name="Export Test Set", set_code="TST")
    payload = json.loads(json_path.read_text(encoding="utf-8"))
    assert payload["object"] == "list"
    assert payload["set_code"] == "TST"
    assert payload["total_cards"] == len(enriched)
    assert len(payload["data"]) == len(enriched)
    sample_card = payload["data"][0]
    assert {"name", "mana_cost", "type_line", "oracle_text", "collector_number", "art_prompt", "archetype_tag"}.issubset(sample_card.keys())
