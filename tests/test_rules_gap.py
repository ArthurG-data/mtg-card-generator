import numpy as np
import pandas as pd
import pytest

from scripts import audit_rules_gap as gap


def test_composition_preserves_color_multiplicity():
    assert [gap.commitment(p) for p in ("", "G", "GG", "GR", "GGR")] == [
        "generic",
        "one",
        "same",
        "mixed",
        "mixed",
    ]
    assert gap.covariates("mana", "GG", 3, [], []) != gap.covariates(
        "mana", "GR", 3, [], []
    )
    assert gap.covariates("mana", "GG", 3, [], []) != gap.covariates(
        "mana", "BB", 3, [], []
    )
    assert gap.covariates("subtype", "GG", 3, ["Artifact"], ["Elf", "Scout"]) == {
        "subtype Elf": 1,
        "subtype Scout": 1,
    }


def test_matching_uses_generated_weights_and_compares_the_same_subset():
    made = pd.DataFrame(
        {
            "cell": ["a", "a", "b", "c"],
            "pattern": ["x", "x", "y", "z"],
            "pt": [4, 4, 9, 12],
        }
    )
    printed = pd.DataFrame(
        {
            "cell": ["a"] * 10 + ["b"] * 5 + ["c"] * 4,
            "pattern": ["x"] * 5 + ["y"] * 14,
            "pt": [3] * 5 + [5] * 5 + [6] * 5 + [12] * 4,
        }
    )
    a, b = gap.match(made, printed, ["cell"])
    assert len(a) == 3
    assert a.pt.mean() - b.pt.mean() == pytest.approx(1)
    a, b = gap.match(made, printed, ["cell", "pattern"])
    assert len(a) == 3
    assert a.pt.mean() - b.pt.mean() == pytest.approx(5 / 3)


def test_rounding_and_second_attempt_are_separate():
    budget = {"probabilities": {2: 1.0}, "mean": 2}
    result = {"prices": {"rules_text": 1.25}, "body": [2, 2], "attempts": 2}
    parts = gap.settlement(budget, result, "s")
    assert parts["sample"] == 0
    assert abs(parts["round"]) < 1
    assert parts["retry"] > 0
    assert sum(parts.values()) == pytest.approx(4 - (2 - 1.25))


def test_adjustment_does_not_take_credit_for_losing_unmatched_cards():
    made = pd.DataFrame(
        {
            "cell": ["a", "a", "b"],
            "pattern": ["x", "y", "x"],
            "rules_body": [1, 7, 15],
            "words_body": [2, 8, 10],
        }
    )
    real = pd.DataFrame(
        {
            "cell": ["a"] * 10 + ["b"] * 5,
            "pattern": ["x"] * 5 + ["z"] * 10,
            "pt": [2] * 5 + [6] * 5 + [7] * 5,
        }
    )
    result = gap.sensitivity(made, real, ["cell", "pattern"])
    assert result["cards"] == 1
    assert result["before"] == -3
    assert result["after"] == -1
    assert result["change"] == 2


def test_budget_steps_reconcile_with_card_weighting():
    a = pd.DataFrame(
        {
            "rules_plain": [7.0],
            "rules_keywords": [-1.0],
            "rules_generic": [0.0],
            "rules_effects": [-2.0],
            "rules_raw": [4.0],
            "rules_body": [3.0],
            "rules_floor": [-0.5],
            "rules_blend": [0.0],
            "rules_sample": [-1.0],
            "rules_round": [0.5],
            "rules_retry": [0.0],
            "rules_fallback": [0.0],
        }
    )
    b = pd.DataFrame(
        {
            "pt": [6.0],
            "rules_plain": [8.0],
            "rules_keywords": [-1.0],
            "rules_generic": [-1.0],
            "rules_effects": [-1.0],
            "rules_raw": [5.0],
        }
    )
    result = gap.breakdown(a, b, "rules")
    assert result["forecast"] == -1
    assert result["plain"] == -1
    assert result["effects"] == -1
    assert sum(result.values()) == -3


def test_probe_gains_resample_whole_sets():
    r = gap.gain(
        np.array([4.0, 4.0, 2.0]), np.array([2.0, 2.0, 1.0]), np.array(["A", "A", "B"])
    )
    assert r["value"] == 0.5
    assert r["range_90"] == [0.5, 0.5]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "When this creature enters, create two 1/1 white Soldier creature tokens.",
            (4, 0),
        ),
        ("When this creature enters, put a +1/+1 counter on this creature.", (0, 2)),
        ("This creature enters with two +1/+1 counters on it.", (0, 4)),
        (
            "When this creature enters, if a creature died this turn, create a 2/2 black Zombie creature token.",
            (0, 0),
        ),
        (
            "This creature enters with a +1/+1 counter on it if you attacked this turn.",
            (0, 0),
        ),
        (
            "When this creature enters, create a 1/1 green Elf creature token for each land you control.",
            (0, 0),
        ),
        ("{2}: Create a 1/1 blue Illusion creature token.", (0, 0)),
        (
            "When this creature enters, create a 0/1 black Wizard creature token with flying.",
            (1, 0),
        ),
    ],
)
def test_only_count_explicit_fixed_entry_stats(text, expected):
    assert gap.entry_stats(text) == expected


def test_quoted_token_ability_is_not_an_entry_condition():
    assert gap.entry_stats(
        'When this creature enters, create a 1/1 red Mercenary creature token with "{T}: Draw a card."'
    ) == (2, 0)


def test_entry_reweight_keeps_each_cell_size_fixed():
    made = pd.DataFrame(
        {
            "cell": ["a", "a", "a", "b"],
            "extra": [1, 1, 0, 0],
            "rules_body": [2, 2, 5, 3],
        }
    )
    printed = pd.DataFrame(
        {"cell": ["a"] * 5 + ["b"] * 5, "extra": [1] + [0] * 9, "pt": [5] * 5 + [3] * 5}
    )
    result = gap.reweight(made, printed)
    assert result["cards"] == 4
    assert result["before"] == pytest.approx(-1.5)
    assert result["after"] == pytest.approx(-0.45)


def test_resampling_matches_set_weights_and_signs():
    made = pd.DataFrame(
        {
            "cell": ["a", "b"],
            "group": [1, 1],
            "rules_body": [3, 10],
            "words_body": [4, 10],
            "entry": [2, 0],
        }
    )
    real = pd.DataFrame(
        {
            "cell": ["a"] * 5 + ["b"] * 4,
            "group": ["set"] * 9,
            "pt": [4] * 9,
            "entry": [0] * 9,
        }
    )
    result = gap.ranges(made, real)
    assert result["body"] == [-1.0, -1.0]
    assert result["with_entry"] == [1.0, 1.0]
    assert result["shift"] == [-1.0, -1.0]


def test_exact_cost_check_and_replay_agree_with_original_study():
    import json

    from scripts.audit_rules import SUMMARY

    saved = json.loads(gap.REPORT.read_bytes())
    prior = json.loads(SUMMARY.read_bytes())["generated"]
    recent = saved["2024"]
    for model, field in (("rules", "body"), ("words", "old")):
        assert recent["matched"][field] == pytest.approx(
            prior["matched"][model]["bias"]
        )
        assert recent["distance"][model] == pytest.approx(
            prior["matched"][model]["distance"]
        )
    assert recent["controls"]["exact"]["cards"] < recent["matched"]["cards"]
    assert saved["replication"]["entry"]["any"]["shift"] < 0
    assert saved["replication"]["entry"]["neither"]["shift"] > 0
    for label in ("2020", "2024", "replication"):
        data = saved[label]
        unpaired = data["unpaired"]
        assert unpaired["all"] <= unpaired["any"] <= data["entry"]["any"]["cards"]
        assert unpaired["any"] == (
            unpaired["token"] + unpaired["counter"] - data["entry"]["both"]["cards"]
        )
        assert data["reweight"]["after"] > data["reweight"]["before"]
        assert data["reweight_exact"]["after"] > data["reweight_exact"]["before"]
        assert sum(data["stages"]["rules"].values()) == pytest.approx(
            data["matched"]["body"]
        )
        assert data["matched"]["with_entry"] == pytest.approx(
            data["matched"]["body"]
            + data["mix"]["entry"]["generated"]
            - data["mix"]["entry"]["printed"]
        )
        assert sum(data["terms"].values()) == pytest.approx(
            data["stages"]["rules"]["effects"]
        )


def test_material_recognizes_token_without_adjectives():
    assert gap.entry_stats(
        "When this creature enters, create a 1/1 creature token."
    ) == (2, 0)


def test_stricter_reweight_drops_only_unsupported_groups():
    made = pd.DataFrame(
        {
            "cell": ["a"] * 3,
            "exact": ["3/G", "3/B", "3/B"],
            "extra": [False, False, True],
            "rules_body": [7, 5, 3],
        }
    )
    real = pd.DataFrame(
        {
            "cell": ["a"] * 10,
            "exact": ["3/G"] * 5 + ["3/B"] * 5,
            "extra": [True] * 6 + [False] * 4,
            "pt": [4] * 10,
        }
    )
    result = gap.reweight(made, real, control="exact")
    assert result["cards"] == 2
    assert result["before"] == 0
    assert result["after"] == pytest.approx(0.6)
    assert gap.reweight(made[:1], real, control="exact") == {"cards": 0}


def test_shared_subtype_counts_each_print_once_and_skips_empty_types():
    made = pd.DataFrame(
        {"cell": ["a"] * 2, "subtypes": ["Elf Scout", ""], "rules_body": [5, 2]}
    )
    real = pd.DataFrame(
        {
            "cell": ["a"] * 6,
            "subtypes": ["Elf Scout", "Elf", "Scout", "Elf", "Scout", ""],
            "pt": [1, 5, 5, 5, 4, 10],
        }
    )
    result = gap.shared_subtype(made, real)
    assert result["cards"] == 1
    assert result["before"] == 0
    assert result["after"] == 1


def test_unpaired_effects_follow_synthesizer_priority():
    assert gap.unpaired_stats(["self_etb", "counters"]) == (False, False)
    assert gap.unpaired_stats(["counters", "tokens", "self_etb"]) == (False, True)
    assert gap.unpaired_stats(["counters", "tokens", "draw", "activated"]) == (
        True,
        True,
    )
    assert gap.unpaired_stats(["attack", "dies", "tokens", "counters"]) == (
        False,
        False,
    )
