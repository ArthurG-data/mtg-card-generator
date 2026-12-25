from pathlib import Path

import matplotlib
import numpy as np
import pytest

matplotlib.use("Agg")

from data.data_loader import load_offline_datasets
from generation.set_generator import sample_set_with_cmc, sample_set_with_stats
from generation.validators import validate_generated_set
from models.model_utils import load_model_from_disk
from models.rarity_model import RarityModel
from mtg_dataclasses.card_models import GeneratedCard
from pipelines.MTGCardAnalysisReport import MTGCardAnalysisReport
from utils.constants import MAX_TAGS_BY_RARITY

REPO_ROOT = Path(__file__).resolve().parent.parent
MODELS_DIR = str(REPO_ROOT / "models" / "saved")


class TestSavedModelsIntegrity:
    def test_all_phase1_saved_models_pass_schema_validation(self):
        primary = load_model_from_disk("primary_model", "1", folder_path=MODELS_DIR)
        combo = load_model_from_disk("combo_model", "1", folder_path=MODELS_DIR)
        cmc = load_model_from_disk("cmc_model", "1", folder_path=MODELS_DIR)
        stat = load_model_from_disk("stat_model", "1", folder_path=MODELS_DIR)
        power_share = load_model_from_disk("power_share_model", "1", folder_path=MODELS_DIR, validate=False)

        assert "posterior_mean" in primary
        assert "combo_post" in combo
        assert "tail_cmc_values" in cmc
        assert "prob_stats" in stat
        assert {"W", "U", "B", "R", "G"}.issubset(power_share.keys())

    def test_saved_stat_model_1_drop_means_are_realistic(self):
        stat = load_model_from_disk("stat_model", "1", folder_path=MODELS_DIR)
        vals = np.array(stat["stats_levels"])
        for rarity, max_expected in [("common", 2.8), ("mythic", 3.5)]:
            r_idx = stat["rarity_levels"].index(rarity)
            k_idx = stat["cmc_levels"].index("1")
            mean_stats = float((stat["prob_stats"][r_idx, k_idx] * vals).sum())
            assert mean_stats < max_expected


@pytest.fixture(scope="module")
def models():
    return {
        "primary": load_model_from_disk("primary_model", "1", folder_path=MODELS_DIR),
        "combo": load_model_from_disk("combo_model", "1", folder_path=MODELS_DIR),
        "cmc": load_model_from_disk("cmc_model", "1", folder_path=MODELS_DIR),
        "stat": load_model_from_disk("stat_model", "1", folder_path=MODELS_DIR),
        "power_share": load_model_from_disk("power_share_model", "1", folder_path=MODELS_DIR, validate=False),
    }


class TestSetGenerationAndValidation:

    def test_sample_set_with_cmc_default_signature_and_reproducibility(self, models):
        counts = RarityModel().calculate_rarity_counts(60)
        df1 = sample_set_with_cmc(counts, models["primary"], models["combo"], models["cmc"], rng=np.random.default_rng(7))
        df2 = sample_set_with_cmc(counts, models["primary"], models["combo"], models["cmc"], rng=np.random.default_rng(7))

        assert len(df1) == 60
        assert df1["primary_type"].tolist() == df2["primary_type"].tolist()
        assert df1["cmc"].tolist() == df2["cmc"].tolist()
        lands = df1[df1["primary_type"] == "Land"]
        if len(lands) > 0:
            assert (lands["cmc"] == 0).all()

    def test_sample_set_with_stats_end_to_end_and_dataclass_roundtrip(self, models):
        counts = RarityModel().calculate_rarity_counts(249)
        df = sample_set_with_stats(
            rarity_counts=counts,
            primary_model=models["primary"],
            combo_models=models["combo"],
            cmc_model=models["cmc"],
            stats_model=models["stat"],
            power_share_config=models["power_share"],
            set_name="TEST_POC",
            rng=np.random.default_rng(42),
        )
        result = validate_generated_set(df, expected_rarity_counts=counts, max_tags_by_rarity=MAX_TAGS_BY_RARITY)
        assert result.is_valid, f"Validation errors: {result.errors}"

        # Round-trip first 10 cards through GeneratedCard dataclass
        for _, row in df.head(10).iterrows():
            card = GeneratedCard.from_row(row)
            as_dict = card.to_dict()
            assert as_dict["rarity_name"] == row["rarity_name"]
            if card.is_creature:
                assert card.power is not None and card.toughness is not None
                assert card.toughness >= 1

    def test_validator_catches_domain_violations(self, models):
        counts = RarityModel().calculate_rarity_counts(40)
        df = sample_set_with_stats(
            rarity_counts=counts,
            primary_model=models["primary"],
            combo_models=models["combo"],
            cmc_model=models["cmc"],
            stats_model=models["stat"],
            power_share_config=models["power_share"],
            rng=np.random.default_rng(99),
        )
        broken = df.copy()
        # Inject invalid toughness = 0 on first creature
        creature_idx = broken[broken["primary_type"] == "Creature"].index[0]
        broken.loc[creature_idx, "toughness"] = 0
        # Inject non-zero CMC on a land
        broken.loc[broken.index[-1], "primary_type"] = "Land"
        broken.loc[broken.index[-1], "cmc"] = 3

        result = validate_generated_set(broken, expected_rarity_counts=counts, max_tags_by_rarity=MAX_TAGS_BY_RARITY)
        assert not result.is_valid
        assert any("toughness < 1" in e for e in result.errors)
        assert any("Land cards with non-zero CMC" in e for e in result.errors)


class TestOfflineAnalysisReport:
    def test_report_pipeline_runs_offline_and_creates_outputs(self, tmp_path):
        datasets = load_offline_datasets(MODELS_DIR)
        assert "cards" in datasets and len(datasets["cards"]) > 0

        report_dir = tmp_path / "report"
        analyzer = MTGCardAnalysisReport(random_seed=42, output_dir=str(report_dir))
        analyzer.load_and_preprocess_data(raw_df=datasets["cards"])
        analyzer.analyze_distributions(save_plots=True)
        analyzer.train_models()
        analyzer.validate_models(save_plots=True)
        analyzer.generate_sample_set(n_cards=100)
        analyzer.compare_sets(save_plots=True)
        report_file = analyzer.generate_report(output_dir=str(report_dir), save_plots=True)

        assert report_file.exists()
        assert analyzer.validation_result is not None
        assert analyzer.validation_result.is_valid
        plots = list((report_dir / "plots").glob("*.png"))
        assert len(plots) >= 6
