import pytest

from scripts import audit_color_generation as audit


def printed(pt, mana=6):
    return {"set": "S", "pt": pt, "color": "B", "mv": mana, "rarity": "common"}


def draw(pt, seed=1, mana=7):
    return {
        **printed(pt, mana),
        "seed": seed,
        "default": pt,
        "frozen": (5, 3),
        "current": (3, 5),
    }


def test_grouping_keeps_symbol_colors_and_pools_expensive_costs():
    assert [audit.color(s) for s in ("", "BB", "BGG")] == ["C", "B", "multi"]
    assert audit.cell(draw((1, 1))) == audit.cell(printed((1, 1)))
    assert audit.cell(printed((1, 1), 5)) != audit.cell(printed((1, 1)))


def test_joint_tv_distinguishes_bodies_with_equal_totals_and_weights_by_draft():
    real = [printed((5, 3))] * 4 + [printed((3, 5))]
    real += [printed((3, 5), 2)] * 10 + [printed((2, 2), 3)] * 4
    samples = [draw((5, 3))] * 3 + [draw((3, 5), mana=2), draw((2, 2), mana=3)]
    result = audit.compare(real, samples)
    assert (result["cards"], result["matched"], result["cells"]) == (5, 4, 2)
    assert result["printed"]["five_plus"] == pytest.approx(0.6)
    assert result["printed"]["toughness"] == pytest.approx(3.8)
    assert result["default"]["tv"] == pytest.approx(0.15)
    assert result["frozen"]["tv"] == pytest.approx(0.4)
    assert result["current"]["tv"] == pytest.approx(0.6)
    assert result["current"]["brier"] == pytest.approx(1.2)


def test_paired_interval_compares_the_same_seeds():
    real = [printed((5, 3))] * 5
    samples = [draw((3, 5), seed=i) for i in range(4)]
    assert audit.uncertainty(real, samples, draws=30) == {
        "frozen": [-1, -1],
        "current": [0, 0],
    }


def test_constraints_renormalize_and_keep_legal_bodies(monkeypatch):
    class Builder:
        def __init__(self, year):
            self.availability = self
            self.train = []

        def probabilities(self, pips, rarity):
            return {}

    monkeypatch.setattr(audit, "ColorBudget", Builder)
    monkeypatch.setattr(
        audit,
        "body_weights",
        lambda train, requests: [
            {
                (0, 4): {"probability": 0.2},
                (5, 4): {"probability": 0.4},
                (3, 3): {"probability": 0.4},
            }
        ],
    )
    result = audit.filter_batch(
        [
            {
                "constraint": {
                    "query": {"pips": "B", "rarity": "common"},
                    "legal": [[5, 4], [3, 3]],
                }
            }
        ]
    )
    assert result[0] == pytest.approx((0.2, 0.1))


def test_replay_counts_unseen_bodies_and_keeps_actual_body_out_of_features():
    row = next(
        r for r in audit.training_rows() if r["year"] >= 2024 and r["pips"] == "B"
    )
    first, second = audit.replay_batch([dict(row, pt=(1, 1)), dict(row, pt=(99, 99))])
    assert first["support"] and first["positive"]
    assert (
        not second["support"]
        and not second["relaxed_support"]
        and not second["positive"]
    )
    for key in ("prior", "pooled", "color_price", "vanilla", "relaxed"):
        assert first[key] == pytest.approx(second[key])
    assert first["actual"] == 0 and second["actual"] == 1


def test_five_six_mana_check_scores_individual_probabilities():
    records = [
        dict(printed((5, 4)), actual=1, vanilla=0.9, keywords=0.8, color_price=0.5),
        dict(
            printed((2, 4), 5),
            color="G",
            actual=0,
            vanilla=0.1,
            keywords=0.2,
            color_price=0.5,
        ),
        dict(printed((3, 3), 4), actual=0),
    ]
    result = audit.stage_check(records)
    assert result["all"]["cards"] == 2
    assert result["all"]["observed"] == 1
    assert result["all"]["color_price"]["expected"] == 1
    assert result["all"]["color_price"]["brier"] == pytest.approx(0.25)
    assert result["all"]["vanilla"]["brier"] == pytest.approx(0.01)
    assert result["black"]["rate_gap_90"] == [-0.5, -0.5]
