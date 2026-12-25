import pickle

import numpy as np
import pandas as pd
import pytest

from generation.power_share_sampler import sample_power_share
from generation.stats_sampler import (
    get_baseline_stats,
    sample_stats_from_model,
    split_stats_to_power_toughness,
)
from models.cmc_model import fit_cmc_model_by_rarity_primary
from models.model_utils import load_model_from_disk, save_model_to_disk
from models.rarity_model import RarityModel
from models.stats_model import fit_power_share_models, fit_stats_model
from models.type_model import fit_combo_model, fit_primary_model
from utils.card_preprocessing import make_and_ensure_non_land
from utils.constants import (
    ALLOWED_COMBOS_BY_PRIMARY,
    MAX_TAGS_BY_RARITY,
    TAGS_ORDER,
    type_priority,
)
from utils.data_pipeline import create_training_subset, preprocess_raw_card_data


class TestPreprocessing:
    def test_deduplication_basic_land_exclusion_and_idempotence(self):
        raw = pd.DataFrame(
            [
                # Multi-type artifact creature appearing on 2 rows
                {"set_name": "TST", "card_name": "Iron Golem", "type": "Artifact", "cmc": 0, "mana_cost": "{3}", "rarity_name": "Common"},
                {"set_name": "TST", "card_name": "Iron Golem", "type": "Creature", "cmc": 0, "mana_cost": "{3}", "rarity_name": "Common"},
                # Duplicate printing of same card in same set
                {"set_name": "TST", "card_name": "Lightning Bolt", "type": "Instant", "cmc": 1, "mana_cost": "{R}", "rarity_name": "Uncommon"},
                {"set_name": "TST", "card_name": "Lightning Bolt", "type": "Instant", "cmc": 1, "mana_cost": "{R}", "rarity_name": "Uncommon"},
                # Basic land should be excluded
                {"set_name": "TST", "card_name": "Island", "type": "Land", "cmc": 0, "mana_cost": "", "rarity_name": "Common"},
                # Non-basic land kept
                {"set_name": "TST", "card_name": "Command Tower", "type": "Land", "cmc": 0, "mana_cost": "", "rarity_name": "Rare"},
            ]
        )
        processed = preprocess_raw_card_data(raw, type_priority, exclude_basic_lands=True)
        assert len(processed) == 3
        assert "Island" not in set(processed["card_name"])

        golem = processed[processed["card_name"] == "Iron Golem"].iloc[0]
        assert golem["primary_type"] == "Creature"
        assert golem["type_tags"] == "Artifact"
        assert golem["cmc"] == 3
        assert golem["rarity_name"] == "common"

        # Running preprocess_raw_card_data again must preserve primary_type and type_tags
        reprocessed = preprocess_raw_card_data(processed, type_priority, exclude_basic_lands=True)
        assert len(reprocessed) == 3
        golem2 = reprocessed[reprocessed["card_name"] == "Iron Golem"].iloc[0]
        assert golem2["primary_type"] == "Creature"
        assert golem2["type_tags"] == "Artifact"

    def test_make_and_ensure_non_land_excludes_primary_and_tagged_lands(self):
        df = pd.DataFrame(
            [
                {"primary_type": "Land", "type_tags": []},
                {"primary_type": "Artifact", "type_tags": ["Land"]},
                {"primary_type": "Creature", "type_tags": ["Artifact"]},
            ]
        )
        non_lands = make_and_ensure_non_land(df)
        assert len(non_lands) == 1
        assert non_lands.iloc[0]["primary_type"] == "Creature"


class TestRarityModel:
    def test_does_not_mutate_class_preset(self):
        before = dict(RarityModel.DEFAULT_RARITY_RATIOS)
        model = RarityModel()
        model.rarity_ratios["common"] = 0.5
        assert RarityModel.DEFAULT_RARITY_RATIOS == before

    @pytest.mark.parametrize("n_cards", [1, 3, 15, 249, 300])
    def test_calculate_rarity_counts_exact_sum_and_non_negative(self, n_cards):
        model = RarityModel()
        counts = model.calculate_rarity_counts(n_cards)
        assert sum(counts.values()) == n_cards
        assert all(v >= 0 for v in counts.values())


class TestProbabilisticModels:
    def _make_sample_training_df(self):
        rows = [
            {"rarity_name": "common", "primary_type": "Creature", "type_tags": "", "cmc": 2},
            {"rarity_name": "common", "primary_type": "Creature", "type_tags": "Artifact", "cmc": 3},
            {"rarity_name": "common", "primary_type": "Instant", "type_tags": "", "cmc": 1},
            {"rarity_name": "rare", "primary_type": "Creature", "type_tags": "Artifact|Enchantment", "cmc": 6},
            {"rarity_name": "mythic", "primary_type": "Creature", "type_tags": "", "cmc": 7},
            {"rarity_name": "mythic", "primary_type": "Land", "type_tags": "", "cmc": 0},
        ]
        return create_training_subset(
            pd.DataFrame(rows),
            allowed_combos_by_primary=ALLOWED_COMBOS_BY_PRIMARY,
            max_tags_by_rarity=MAX_TAGS_BY_RARITY,
            tags_order=TAGS_ORDER,
        )

    def test_combo_model_respects_max_tags_by_rarity(self):
        df = self._make_sample_training_df()
        combo_model = fit_combo_model(
            df,
            allowed_combos_by_primary=ALLOWED_COMBOS_BY_PRIMARY,
            max_tags_by_rarity=MAX_TAGS_BY_RARITY,
        )
        creature_post = combo_model["combo_post"]["Creature"]
        # Common has cap=1, so 2-tag combos must have 0 probability
        assert creature_post.loc["common", "Artifact+Enchantment"] == 0.0
        assert np.isclose(creature_post.loc["common"].sum(), 1.0)

    def test_cmc_model_none_alpha_and_empirical_tail(self):
        df = self._make_sample_training_df()
        cmc_model = fit_cmc_model_by_rarity_primary(df, last_cmc_bin=6, alpha_strength_by_rarity=None)
        assert "tail_cmc_values" in cmc_model
        assert "tail_cmc_probs" in cmc_model
        assert set(cmc_model["tail_cmc_values"].tolist()) == {6, 7}
        assert np.isclose(cmc_model["tail_cmc_probs"].sum(), 1.0)

    def test_stats_model_empirical_bayes_prior_avoids_uniform_explosion(self):
        # 1-mana commons have stats=2..3; 7-mana rares have stats=14..16; only one 1-mana mythic with stats=2
        rows = []
        for _ in range(40):
            rows.append({"rarity_name": "common", "cmc_bin": "1", "Stats": 2})
        for _ in range(10):
            rows.append({"rarity_name": "common", "cmc_bin": "1", "Stats": 3})
        for _ in range(30):
            rows.append({"rarity_name": "rare", "cmc_bin": "7+", "Stats": 15})
        rows.append({"rarity_name": "mythic", "cmc_bin": "1", "Stats": 2})

        model = fit_stats_model(pd.DataFrame(rows), alpha_strength=10.0)
        stats_vals = np.array(model["stats_levels"])
        r_idx = model["rarity_levels"].index("mythic")
        k_idx = model["cmc_levels"].index("1")
        mythic_1_mean = float((model["prob_stats"][r_idx, k_idx] * stats_vals).sum())

        # Under the old flat prior over all stats, mythic 1-drop mean jumped above 8;
        # under Empirical Bayes CMC-marginal prior it stays realistic (~2.2)
        assert mythic_1_mean < 3.0
        assert get_baseline_stats(model, "mythic", "1") == 2

        with pytest.raises(ValueError, match="Unknown rarity"):
            sample_stats_from_model(model, "special", "1")

    def test_split_stats_to_power_toughness_invariants(self):
        for total in [1, 2, 5, 12]:
            for share in [0.0, 0.25, 0.5, 0.75, 1.0]:
                p, t = split_stats_to_power_toughness(total, share)
                assert p >= 0
                assert t >= 1
                assert p + t == total

    def test_power_share_models_picklable_and_deterministic(self):
        df = pd.DataFrame(
            [
                {"color": c, "power": p, "stats": p + t}
                for c in ["W", "U", "B", "R", "G"]
                for p, t in [(1, 2), (2, 2), (3, 2), (2, 3), (4, 3)]
            ]
            + [{"color": "W", "power": 0, "stats": 0}]  # zero-stats guard
        )
        cfg = fit_power_share_models(df)
        restored = pickle.loads(pickle.dumps(cfg))

        val1 = sample_power_share("G", restored, n=5, rng=np.random.default_rng(123))
        val2 = sample_power_share("G", restored, n=5, rng=np.random.default_rng(123))
        assert np.allclose(val1, val2)

    def test_model_schema_validation_blocks_mismatched_saves(self, tmp_path):
        df = self._make_sample_training_df()
        primary = fit_primary_model(df)

        # Attempting to save a primary model under combo_model must fail
        with pytest.raises(ValueError, match="missing required keys"):
            save_model_to_disk(
                primary,
                model_type="combo_model",
                version="1",
                file_path=str(tmp_path / "combo_model_v1.pkl"),
            )

        # Saving with the matching model_type succeeds and loads cleanly
        save_model_to_disk(
            primary,
            model_type="primary_model",
            version="1",
            training_df=df,
            file_path=str(tmp_path / "primary_model_v1.pkl"),
        )
        loaded = load_model_from_disk("primary_model", "1", folder_path=str(tmp_path))
        assert set(loaded["primaries"]) == set(primary["primaries"])
