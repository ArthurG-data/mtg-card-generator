from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from generation.keyword_sampler import (
    apply_stat_budget,
    compute_kit_stat_cost,
    sample_creature_abilities,
    sample_creature_keywords,
)
from generation.set_generator import sample_set_with_stats
from generation.validators import validate_generated_set
from models.color_model import format_color_key, parse_color_key
from models.keywords_model import (
    extract_creature_ability_flags,
    extract_mana_colors,
    fit_keyword_model,
    fit_power_level_cost_model,
)
from models.model_utils import load_model_from_disk
from models.rarity_model import RarityModel
from mtg_dataclasses.card_models import GeneratedCard
from scripts.run_poc import write_generated_set_csv
from utils.constants import (
    COLOR_PIE_ABILITIES,
    COLOR_PIE_KEYWORDS,
    INCOMPATIBLE_KEYWORD_PAIRS,
    MAX_TAGS_BY_RARITY,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
MODELS_DIR = str(REPO_ROOT / "models" / "saved")


@pytest.fixture(scope="module")
def phase2_bundle():
    return {
        "primary": load_model_from_disk("primary_model", "1", folder_path=MODELS_DIR),
        "combo": load_model_from_disk("combo_model", "1", folder_path=MODELS_DIR),
        "cmc": load_model_from_disk("cmc_model", "1", folder_path=MODELS_DIR),
        "color": load_model_from_disk("color_model", "1", folder_path=MODELS_DIR),
        "stat": load_model_from_disk("stat_model", "1", folder_path=MODELS_DIR),
        "power_share": load_model_from_disk("power_share_model", "1", folder_path=MODELS_DIR, validate=False),
        "keyword": load_model_from_disk("keyword_model", "1", folder_path=MODELS_DIR),
        "cost": load_model_from_disk("power_level_cost_model", "1", folder_path=MODELS_DIR),
    }


class TestKeywordAndCostModels:
    def test_extract_mana_colors_and_ability_flags(self):
        assert extract_mana_colors("{2}{W}{U}") == ["W", "U"]
        assert extract_mana_colors("{5}") == ["C"]
        assert extract_mana_colors(None) == ["C"]

        flags = extract_creature_ability_flags(
            "When this creature enters, draw a card and create a 1/1 white Soldier creature token."
        )
        assert flags["self_etb"] == 1
        assert flags["other_etb"] == 0
        assert flags["draw"] == 1
        assert flags["tokens"] == 1
        assert flags["dies"] == 0

        # Cleaned Phase 2.5 extractors: other_etb, split removal, loot_rummage, widened ramp
        other_etb = extract_creature_ability_flags("Whenever another creature enters under your control, gain 1 life.")
        assert other_etb["other_etb"] == 1
        assert other_etb["self_etb"] == 0

        red_burn = extract_creature_ability_flags(
            "When this creature enters, it deals 3 damage to target creature an opponent controls."
        )
        assert red_burn["creature_removal"] == 1
        assert red_burn["artifact_enchantment_removal"] == 0
        assert red_burn["graveyard_hate"] == 0

        green_fight = extract_creature_ability_flags(
            "When this creature enters, it fights up to one target creature you don't control."
        )
        assert green_fight["creature_removal"] == 1

        disenchant = extract_creature_ability_flags("When this creature enters, destroy target artifact or enchantment.")
        assert disenchant["artifact_enchantment_removal"] == 1
        assert disenchant["creature_removal"] == 0

        gy_hate = extract_creature_ability_flags("When this creature enters, exile target card from a graveyard.")
        assert gy_hate["graveyard_hate"] == 1
        assert gy_hate["creature_removal"] == 0

        rummage = extract_creature_ability_flags(
            "When this creature enters, you may discard a card. If you do, draw a card."
        )
        assert rummage["loot_rummage"] == 1

        ramp = extract_creature_ability_flags(
            "When this creature enters, search your library for a basic land card, put it onto the battlefield tapped."
        )
        assert ramp["ramp"] == 1

    def test_keyword_model_enforces_color_pie_zeros(self, phase2_bundle):
        kw_model = phase2_bundle["keyword"]
        # Off-pie keywords must have strictly 0 probability across all rarities
        assert (kw_model["kw_post"]["G"]["Flying"] == 0.0).all()
        assert (kw_model["kw_post"]["U"]["Haste"] == 0.0).all()
        assert (kw_model["kw_post"]["R"]["Lifelink"] == 0.0).all()
        assert (kw_model["ab_post"]["U"]["ramp"] == 0.0).all()
        # Blue dies triggers are legal in Phase 2.5
        assert "dies" in COLOR_PIE_ABILITIES["U"]
        # CMC-conditioned count distributions are present
        assert "kw_count_by_cmc_post" in kw_model
        assert "ab_count_by_cmc_post" in kw_model

        # Each row sums to 1.0
        for df in kw_model["kw_post"].values():
            assert np.allclose(df.sum(axis=1).values, 1.0)

    def test_cost_model_ridge_fit_ablation_cis_and_trample_interaction(self, phase2_bundle):
        cost_model = phase2_bundle["cost"]
        assert cost_model["cv_r2"] > 0.68
        assert cost_model["cv_mae"] < 1.3
        assert cost_model["cmc_slope"] > 1.0
        # R2 ablation ladder + grouped-by-set CV
        assert cost_model["cv_r2_cmc_only"] < cost_model["cv_r2_cmc_rarity"] < cost_model["cv_r2"]
        assert cost_model["cv_r2_grouped_set"] > 0.65

        kw_costs = cost_model["keyword_cost_lookup"]
        ab_costs = cost_model["ability_cost_lookup"]
        # High-value combat/evasion keywords & self_etb cost stats; Defender grants bonus stats
        assert kw_costs["Double strike"] > 0.5
        assert kw_costs["Flying"] > 0.2
        assert ab_costs["self_etb"] > 0.3
        assert kw_costs["Defender"] < -0.5

        # Trample CMC interaction: low-CMC Trample gets less stat bonus than high-CMC Trample
        trample_int = cost_model["cmc_interaction_costs"]["Trample"]
        assert trample_int["low_cmc_cost"] > trample_int["high_cmc_cost"]
        assert compute_kit_stat_cost(["Trample"], [], cost_model, cmc=2) > compute_kit_stat_cost(
            ["Trample"], [], cost_model, cmc=6
        )

        # 95% bootstrap CIs bracket point estimates
        for kw, (lo, hi) in cost_model["keyword_ci"].items():
            assert lo <= kw_costs[kw] + 1e-6 and kw_costs[kw] <= hi + 1e-6

    def test_refit_from_creatures_dataframe(self, phase2_bundle):
        creatures = phase2_bundle["stat"]["_training_data"]
        kw_m = fit_keyword_model(creatures)
        cost_m = fit_power_level_cost_model(creatures)
        assert set(kw_m["colors"]) == {"W", "U", "B", "R", "G", "C"}
        assert cost_m["n_samples"] == len(creatures)


class TestKeywordSamplingAndStatBudgeting:
    def test_sampled_keywords_and_abilities_always_respect_color_pie_and_compatibility(self, phase2_bundle):
        kw_model = phase2_bundle["keyword"]
        rng = np.random.default_rng(123)
        for color in ["W", "U", "B", "R", "G", "WU", "BR", "C"]:
            color_list = parse_color_key(color)
            allowed_kw = (
                set().union(*(COLOR_PIE_KEYWORDS[c] for c in color_list)) if color_list else COLOR_PIE_KEYWORDS["C"]
            )
            allowed_ab = (
                set().union(*(COLOR_PIE_ABILITIES[c] for c in color_list)) if color_list else COLOR_PIE_ABILITIES["C"]
            )
            for rarity in ["common", "uncommon", "rare", "mythic"]:
                for _ in range(25):
                    kws = sample_creature_keywords(kw_model, color=color, rarity=rarity, cmc=4, rng=rng)
                    assert len(kws) == len(set(kws))
                    assert all(k in allowed_kw for k in kws)
                    for i in range(len(kws)):
                        for j in range(i + 1, len(kws)):
                            assert frozenset({kws[i], kws[j]}) not in INCOMPATIBLE_KEYWORD_PAIRS

                    abs_tags = sample_creature_abilities(
                        kw_model, color=color, rarity=rarity, cmc=4, keywords=kws, rng=rng
                    )
                    assert len(abs_tags) == len(set(abs_tags))
                    assert all(a in allowed_ab for a in abs_tags)
                    if "Defender" in kws:
                        assert "attack" not in abs_tags

    def test_stat_budget_stochastic_rounding_and_vanilla_floor(self, phase2_bundle):
        cost_model = phase2_bundle["cost"]
        rng = np.random.default_rng(999)
        expensive_stats, expensive_cost = apply_stat_budget(
            base_stats=6,
            keywords=["Double strike", "Flying"],
            abilities=["self_etb", "counters"],
            cost_model=cost_model,
            rarity="rare",
            cmc=4,
            rng=rng,
        )
        defender_stats, defender_cost = apply_stat_budget(
            base_stats=6,
            keywords=["Defender"],
            abilities=[],
            cost_model=cost_model,
            rarity="common",
            cmc=4,
            rng=rng,
        )
        assert expensive_cost > 1.5
        assert defender_cost < -0.5
        assert expensive_stats < 6
        assert defender_stats > 6
        assert compute_kit_stat_cost([], [], cost_model) == 0.0

        # Unbiased stochastic rounding: Flying-only at CMC 4 should reduce mean stats vs no-kit
        fly_draws = [
            apply_stat_budget(6, ["Flying"], [], cost_model, rarity="common", cmc=4, rng=rng)[0] for _ in range(500)
        ]
        nokit_draws = [
            apply_stat_budget(6, [], [], cost_model, rarity="common", cmc=4, rng=rng)[0] for _ in range(500)
        ]
        assert np.mean(nokit_draws) - np.mean(fly_draws) > 0.25

        # Vanilla high-CMC floor anchored to baseline_by_cmc[5] - 1
        vanilla_stats, _ = apply_stat_budget(
            base_stats=1,
            keywords=[],
            abilities=[],
            cost_model=cost_model,
            rarity="common",
            cmc=5,
            rng=rng,
        )
        expected_floor = int(round(cost_model["baseline_by_cmc"][5])) - 1
        assert vanilla_stats >= expected_floor


class TestPhase25EndToEndAndDistributions:
    def test_full_set_with_color_model_and_csv_roundtrip_validates(self, phase2_bundle, tmp_path):
        counts = RarityModel().calculate_rarity_counts(249)
        df = sample_set_with_stats(
            rarity_counts=counts,
            primary_model=phase2_bundle["primary"],
            combo_models=phase2_bundle["combo"],
            cmc_model=phase2_bundle["cmc"],
            stats_model=phase2_bundle["stat"],
            power_share_config=phase2_bundle["power_share"],
            keyword_model=phase2_bundle["keyword"],
            cost_model=phase2_bundle["cost"],
            color_model=phase2_bundle["color"],
            set_name="PHASE25_TEST",
            rng=np.random.default_rng(42),
        )
        result = validate_generated_set(df, expected_rarity_counts=counts, max_tags_by_rarity=MAX_TAGS_BY_RARITY)
        assert result.is_valid, f"Validation errors: {result.errors}"

        # Lossless CSV round-trip validation
        csv_path = tmp_path / "generated_set.csv"
        write_generated_set_csv(df, csv_path)
        reloaded = pd.read_csv(csv_path)
        reloaded_result = validate_generated_set(
            reloaded, expected_rarity_counts=counts, max_tags_by_rarity=MAX_TAGS_BY_RARITY
        )
        assert reloaded_result.is_valid, f"CSV round-trip validation errors: {reloaded_result.errors}"

        # Check GeneratedCard round-trip includes colors, keywords, abilities, and kit_stat_cost
        creatures = df[df["primary_type"] == "Creature"]
        assert len(creatures) > 0
        for _, row in creatures.head(10).iterrows():
            card = GeneratedCard.from_row(row)
            assert isinstance(card.colors, list)
            assert format_color_key(card.colors) == card.color
            assert isinstance(card.keywords, list)
            assert isinstance(card.abilities, list)
            assert card.kit_stat_cost is not None

        # Any Defender creature must have toughness >= power and no attack trigger
        defenders = creatures[creatures["keywords"].apply(lambda ks: "Defender" in ks)]
        if len(defenders) > 0:
            assert (defenders["toughness"] >= defenders["power"]).all()
            assert not defenders["abilities"].apply(lambda ab: "attack" in ab).any()

    def test_distribution_calibration_invariants_across_multiple_sets(self, phase2_bundle):
        """Regression guard for H1 (|P-T|>=4), H4 (multicolor/colorless), and M3 (CMC-rising keywords)."""
        counts = RarityModel().calculate_rarity_counts(249)
        frames = [
            sample_set_with_stats(
                rarity_counts=counts,
                primary_model=phase2_bundle["primary"],
                combo_models=phase2_bundle["combo"],
                cmc_model=phase2_bundle["cmc"],
                stats_model=phase2_bundle["stat"],
                power_share_config=phase2_bundle["power_share"],
                keyword_model=phase2_bundle["keyword"],
                cost_model=phase2_bundle["cost"],
                color_model=phase2_bundle["color"],
                rng=np.random.default_rng(1000 + i),
            )
            for i in range(8)
        ]
        big = pd.concat(frames, ignore_index=True)
        creatures = big[big["primary_type"] == "Creature"]

        # H1: |P - T| >= 4 should be realistic (~2-3%, well below Phase 2's 11.4%)
        skew_rate = ((creatures["power"] - creatures["toughness"]).abs() >= 4).mean()
        assert skew_rate < 0.06, f"Unexpectedly high |P-T|>=4 rate: {skew_rate:.3f}"

        # H4: Multicolor & colorless creatures and colorless artifacts are generated
        multi_share = (creatures["colors"].apply(len) >= 2).mean()
        cless_share = (creatures["colors"].apply(len) == 0).mean()
        assert 0.10 <= multi_share <= 0.35
        assert 0.01 <= cless_share <= 0.12
        artifacts = big[big["primary_type"] == "Artifact"]
        assert (artifacts["colors"].apply(len) == 0).mean() > 0.20

        # M3: Keyword frequency rises with CMC (CMC >= 5 strictly higher than CMC <= 2)
        low_cmc = creatures[creatures["cmc"] <= 2]
        high_cmc = creatures[creatures["cmc"] >= 5]
        low_kw_rate = (low_cmc["keywords"].apply(len) > 0).mean()
        high_kw_rate = (high_cmc["keywords"].apply(len) > 0).mean()
        assert high_kw_rate > low_kw_rate + 0.12

    def test_validator_catches_strict_domain_pie_combat_and_csv_violations(self, phase2_bundle):
        counts = RarityModel().calculate_rarity_counts(60)
        df = sample_set_with_stats(
            rarity_counts=counts,
            primary_model=phase2_bundle["primary"],
            combo_models=phase2_bundle["combo"],
            cmc_model=phase2_bundle["cmc"],
            stats_model=phase2_bundle["stat"],
            power_share_config=phase2_bundle["power_share"],
            keyword_model=phase2_bundle["keyword"],
            cost_model=phase2_bundle["cost"],
            color_model=phase2_bundle["color"],
            rng=np.random.default_rng(7),
        )
        broken = df.copy()
        c_indices = broken[broken["primary_type"] == "Creature"].index
        # 1. Off-pie Green Flying encoded as CSV JSON string
        broken.at[c_indices[0], "color"] = "G"
        broken.at[c_indices[0], "keywords"] = '["Flying"]'
        # 2. Incompatible Defender + Vigilance on White creature
        broken.at[c_indices[1], "color"] = "W"
        broken.at[c_indices[1], "keywords"] = ["Defender", "Vigilance"]
        # 3. Incompatible Defender + attack trigger on Red creature
        broken.at[c_indices[2], "color"] = "R"
        broken.at[c_indices[2], "keywords"] = ["Defender"]
        broken.at[c_indices[2], "abilities"] = ["attack"]
        # 4. 0-power creature with combat keyword Menace
        broken.at[c_indices[3], "color"] = "B"
        broken.at[c_indices[3], "power"] = 0
        broken.at[c_indices[3], "toughness"] = int(broken.at[c_indices[3], "stats"])
        broken.at[c_indices[3], "keywords"] = ["Menace"]
        # 5. Duplicate keyword + unknown color + unknown rarity
        broken.at[c_indices[4], "color"] = "W"
        broken.at[c_indices[4], "keywords"] = ["Flying", "Flying"]
        broken.at[c_indices[5], "color"] = "XYZ"
        broken.at[c_indices[6], "rarity_name"] = "super_mythic"

        result = validate_generated_set(broken, max_tags_by_rarity=MAX_TAGS_BY_RARITY)
        assert not result.is_valid
        err_text = "\n".join(result.errors)
        assert "off-pie keywords" in err_text
        assert "incompatible keyword pairs" in err_text
        assert "incompatible keyword-ability pairs" in err_text
        assert "zero-power Creature cards with combat keywords" in err_text
        assert "duplicate keywords" in err_text
        assert "invalid or unknown color" in err_text
        assert "unknown or missing rarities" in err_text

