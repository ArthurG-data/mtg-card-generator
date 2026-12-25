from pathlib import Path

import numpy as np
import pytest

from generation.keyword_sampler import (
    apply_stat_budget,
    compute_kit_stat_cost,
    sample_creature_abilities,
    sample_creature_keywords,
)
from generation.set_generator import sample_set_with_stats
from generation.validators import validate_generated_set
from models.keywords_model import (
    extract_creature_ability_flags,
    extract_mana_colors,
    fit_keyword_model,
    fit_power_level_cost_model,
)
from models.model_utils import load_model_from_disk
from models.rarity_model import RarityModel
from mtg_dataclasses.card_models import GeneratedCard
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
        assert flags["etb"] == 1
        assert flags["draw"] == 1
        assert flags["tokens"] == 1
        assert flags["dies"] == 0

    def test_keyword_model_enforces_color_pie_zeros(self, phase2_bundle):
        kw_model = phase2_bundle["keyword"]
        # Off-pie keywords must have strictly 0 probability across all rarities
        assert (kw_model["kw_post"]["G"]["Flying"] == 0.0).all()
        assert (kw_model["kw_post"]["U"]["Haste"] == 0.0).all()
        assert (kw_model["kw_post"]["R"]["Lifelink"] == 0.0).all()
        assert (kw_model["ab_post"]["U"]["ramp"] == 0.0).all()

        # Each row sums to 1.0
        for df in kw_model["kw_post"].values():
            assert np.allclose(df.sum(axis=1).values, 1.0)

    def test_cost_model_ridge_fit_and_mtg_directionality(self, phase2_bundle):
        cost_model = phase2_bundle["cost"]
        assert cost_model["cv_r2"] > 0.65
        assert cost_model["cv_mae"] < 1.3
        assert cost_model["cmc_slope"] > 1.0

        kw_costs = cost_model["keyword_cost_lookup"]
        ab_costs = cost_model["ability_cost_lookup"]
        # High-value combat/evasion keywords & ETB cost stats; Defender grants bonus stats
        assert kw_costs["Double strike"] > 0.5
        assert kw_costs["Flying"] > 0.2
        assert ab_costs["etb"] > 0.3
        assert kw_costs["Defender"] < -0.5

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
        for color in ["W", "U", "B", "R", "G"]:
            for rarity in ["common", "uncommon", "rare", "mythic"]:
                for _ in range(50):
                    kws = sample_creature_keywords(kw_model, color=color, rarity=rarity, rng=rng)
                    assert len(kws) == len(set(kws))
                    assert all(k in COLOR_PIE_KEYWORDS[color] for k in kws)
                    for i in range(len(kws)):
                        for j in range(i + 1, len(kws)):
                            assert frozenset({kws[i], kws[j]}) not in INCOMPATIBLE_KEYWORD_PAIRS

                    abs_tags = sample_creature_abilities(kw_model, color=color, rarity=rarity, rng=rng)
                    assert len(abs_tags) == len(set(abs_tags))
                    assert all(a in COLOR_PIE_ABILITIES[color] for a in abs_tags)

    def test_stat_budget_trades_off_high_cost_kits_vs_defender(self, phase2_bundle):
        cost_model = phase2_bundle["cost"]
        expensive_stats, expensive_cost = apply_stat_budget(
            base_stats=6,
            keywords=["Double strike", "Flying"],
            abilities=["etb", "counters"],
            cost_model=cost_model,
            rarity="rare",
            cmc=4,
        )
        defender_stats, defender_cost = apply_stat_budget(
            base_stats=6,
            keywords=["Defender"],
            abilities=[],
            cost_model=cost_model,
            rarity="common",
            cmc=4,
        )
        assert expensive_cost > 1.5
        assert defender_cost < -0.5
        assert expensive_stats < 6
        assert defender_stats > 6
        assert compute_kit_stat_cost([], [], cost_model) == 0.0

        # Vanilla high-CMC floor prevents 0/1 vanilla 5-drops
        vanilla_stats, _ = apply_stat_budget(
            base_stats=1,
            keywords=[],
            abilities=[],
            cost_model=cost_model,
            rarity="common",
            cmc=5,
        )
        assert vanilla_stats >= 5


class TestPhase2EndToEndGeneration:
    def test_full_set_with_keywords_and_budgeting_validates(self, phase2_bundle):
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
            set_name="PHASE2_TEST",
            rng=np.random.default_rng(42),
        )
        result = validate_generated_set(df, expected_rarity_counts=counts, max_tags_by_rarity=MAX_TAGS_BY_RARITY)
        assert result.is_valid, f"Validation errors: {result.errors}"

        # Check GeneratedCard round-trip includes keywords, abilities, and kit_stat_cost
        creatures = df[df["primary_type"] == "Creature"]
        assert len(creatures) > 0
        for _, row in creatures.head(10).iterrows():
            card = GeneratedCard.from_row(row)
            assert isinstance(card.keywords, list)
            assert isinstance(card.abilities, list)
            assert card.kit_stat_cost is not None

        # Any Defender creature must have toughness >= power
        defenders = creatures[creatures["keywords"].apply(lambda ks: "Defender" in ks)]
        if len(defenders) > 0:
            assert (defenders["toughness"] >= defenders["power"]).all()

    def test_validator_catches_off_pie_and_incompatible_keywords(self, phase2_bundle):
        counts = RarityModel().calculate_rarity_counts(40)
        df = sample_set_with_stats(
            rarity_counts=counts,
            primary_model=phase2_bundle["primary"],
            combo_models=phase2_bundle["combo"],
            cmc_model=phase2_bundle["cmc"],
            stats_model=phase2_bundle["stat"],
            power_share_config=phase2_bundle["power_share"],
            keyword_model=phase2_bundle["keyword"],
            cost_model=phase2_bundle["cost"],
            rng=np.random.default_rng(7),
        )
        broken = df.copy()
        c_indices = broken[broken["primary_type"] == "Creature"].index
        # Inject off-pie Green Flying
        broken.at[c_indices[0], "color"] = "G"
        broken.at[c_indices[0], "keywords"] = ["Flying"]
        # Inject incompatible Defender + Haste on a Red creature
        broken.at[c_indices[1], "color"] = "R"
        broken.at[c_indices[1], "keywords"] = ["Defender", "Haste"]

        result = validate_generated_set(broken, expected_rarity_counts=counts, max_tags_by_rarity=MAX_TAGS_BY_RARITY)
        assert not result.is_valid
        assert any("off-pie keywords" in e for e in result.errors)
        assert any("incompatible keyword pairs" in e for e in result.errors)
