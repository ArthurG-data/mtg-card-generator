"""Phase 5A keeps generator behavior opt-in and preserves whole-product variation."""

import json
import sys

import numpy as np
import pandas as pd
import pytest

from models.limited_atlas import (
    FEATURES,
    condition_models,
    draw_profile,
    feature_matrix,
    load_atlas,
    peer_weights,
    sample_roles,
    training_pool,
)
from models.rarity_model import RarityModel
from scripts import run_poc
from scripts.evaluate_limited_atlas import evaluate


@pytest.fixture(scope="module")
def atlas():
    return load_atlas()


def test_snapshot_totals_and_disjoint_roles(atlas):
    assert len(atlas) == 185
    assert len(training_pool(atlas)) == 150
    assert "MB1" not in training_pool(atlas)
    assert "JMP" not in training_pool(atlas)
    total = 0
    for row in atlas.values():
        for rarity, table in row["types"].items():
            n = sum(sum(hist) for hist in table.values())
            total += n
            assert all(len(hist) == 7 and min(hist) >= 0 for hist in table.values())
            for link, counts in row["roles"].items():
                assert len(row["signals"][link]) == 2
                assert sum(counts[rarity]) == n and min(counts[rarity]) >= 0
    assert total == 44421
    a, b, both = np.sum(list(atlas["MKM"]["roles"]["Clues"].values()), axis=0)[1:]
    assert (a + both, b + both, both) == (39, 19, 7)


@pytest.mark.parametrize("refs", [[], ["mkm", "MKM"], ["MB1"], ["XXX"]])
def test_invalid_references(atlas, refs):
    with pytest.raises(ValueError):
        draw_profile(atlas, refs, 53)


def test_pooling_and_fallback(atlas):
    pool = training_pool(atlas)
    empty = peer_weights(pool, "unknown", "play")
    assert np.allclose(empty, 1 / len(pool))
    local = peer_weights(pool, "expansion", "play")
    assert local.sum() == pytest.approx(1)
    by_code = dict(zip(pool, local, strict=True))
    assert by_code["MKM"] > by_code["SOI"] > by_code["LTR"] > 0


def test_joint_sampling_moments_and_replay(atlas):
    pool = training_pool(atlas)
    first = draw_profile(atlas, ["HOU", "MKM"], 43)
    assert first == draw_profile(atlas, ["mkm", "hou"], 43)
    assert first != draw_profile(atlas, ["HOU", "MKM"], 44)
    weights = np.array(list(first["product_weights"].values()))
    assert weights.sum() == pytest.approx(1)
    assert np.allclose(weights @ feature_matrix(pool), first["sampled_features"])
    assert np.linalg.eigvalsh(first["draw_covariance"]).min() > -1e-10
    # Verify analytic covariance against draws across varying profile seeds.
    samples = np.array(
        [
            draw_profile(atlas, ["HOU", "MKM"], i)["sampled_features"]
            for i in range(1200)
        ]
    )
    cov = np.array(first["draw_covariance"])
    assert np.all(
        np.abs(samples.mean(axis=0) - first["expected_features"])
        < 0.13 * np.sqrt(cov.diagonal())
    )
    empirical = np.cov(samples.T)
    scale = np.sqrt(np.outer(cov.diagonal(), cov.diagonal()))
    assert np.max(np.abs(empirical - cov) / scale) < 0.25


def test_conditional_tables_preserve_masks_and_empty_fallback(atlas):
    bundle = run_poc.load_poc_models()
    primary, cmc = bundle["primary_model"], bundle["cmc_model"]
    primary["posterior_mean"].loc["common", "Planeswalker"] = 0
    primary["posterior_mean"] = primary["posterior_mean"].div(
        primary["posterior_mean"].sum(axis=1), axis=0
    )
    before = [m["posterior_mean"].copy() for m in (primary, cmc)]
    adjusted = condition_models(atlas, draw_profile(atlas, ["MKM"], 8), primary, cmc)
    for original, model, old in zip((primary, cmc), adjusted, before, strict=True):
        pd.testing.assert_frame_equal(original["posterior_mean"], old)
        new = model["posterior_mean"]
        assert not np.allclose(old, new)
        assert (new >= 0).all().all() and np.allclose(new.sum(axis=1), 1)
    assert adjusted[0]["posterior_mean"].at["common", "Planeswalker"] == 0
    empty = {"product_weights": {"LGN": 1}}
    fallback, _ = condition_models(atlas, empty, primary, cmc)
    assert np.allclose(
        fallback["posterior_mean"].loc["mythic"], before[0].loc["mythic"]
    )


def test_role_budget_respects_structural_zeros_and_rarities(atlas):
    sizes = RarityModel().calculate_rarity_counts(249)
    sample = sample_roles(atlas, "KLD:Energy", sizes, 19)
    assert sample == sample_roles(
        atlas, "KLD:Energy", dict(reversed(list(sizes.items()))), 19
    )
    for rarity, q in sample["by_rarity"].items():
        assert q["b_only"] == 0
        assert sum(q.values()) == sizes[rarity] and min(q.values()) >= 0
    with pytest.raises(ValueError):
        sample_roles(atlas, "MKM:missing", sizes, 19)


def test_holdout(atlas):
    results = evaluate(training_pool(atlas))
    assert results["held_out_products"] == 150
    for model in ("global", "hierarchical"):
        assert set(results[model]["feature_crps"]) == set(FEATURES)
        assert 0 < results[model]["joint_nats_per_design"] < 4


def test_cli_seed_isolation_and_validation(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    def run(extra):
        monkeypatch.setattr(
            sys,
            "argv",
            [
                "run_poc",
                "--seed",
                "42",
                "--show-cards",
                "0",
                "--export-json",
                "cards.json",
                *extra,
            ],
        )
        assert run_poc.main() == 0
        return (tmp_path / "cards.json").read_bytes()

    opts = [
        "--references",
        "MKM",
        "LTR",
        "HOU",
        "--profile-out",
        "profile.json",
        "--profile-seed",
        "0",
    ]
    baseline = run([])
    sample = run(opts)
    assert sample != baseline
    assert run(opts + ["--role-analogue", "MKM:Clues"]) == sample
    profile = json.loads((tmp_path / "profile.json").read_bytes())
    assert profile["profile_seed"] == 0 and profile["valid"]
    assert profile["roles"]["status"] == "planning_only"
    assert sum(profile["rarities"].values()) == 249
    assert run([]) == baseline
    with pytest.raises(SystemExit, match="2"):
        run(["--role-analogue", "MKM:Clues"])


def test_reference_share_extremes(atlas):
    exact = draw_profile(atlas, ["MKM"], 1, 1)
    assert exact["product_weights"]["MKM"] == 1
    assert np.allclose(exact["draw_covariance"], 0)
    assert exact["sampled_features"] == [atlas["MKM"]["features"][k] for k in FEATURES]
    assert (
        draw_profile(atlas, ["MKM"], 2, 0)["product_weights"]
        == draw_profile(atlas, ["DFT"], 2, 0)["product_weights"]
    )
    for invalid in (-1, 1.2, float("nan")):
        with pytest.raises(ValueError, match="share"):
            draw_profile(atlas, ["MKM"], 1, invalid)
