import numpy as np
import pytest

from scripts.audit_reduction_cost import (
    evaluate,
    exploratory,
    extend,
    policies,
    prepare,
    report,
)


def card(text, keys=()):
    p = {"family": "expansion", "release": "2023-01-01"}
    c = {
        "code": "SET",
        "name": "Test",
        "cost": "{5}{U}",
        "mv": 6,
        "kw": keys,
        "text": text,
        "front": ["Creature"],
        "layout": "normal",
        "reprint": False,
        "power": 4,
        "toughness": 4,
        "supers": [],
        "rarity": "common",
    }
    return prepare(p, c)


@pytest.mark.parametrize(
    "name", ["Convoke", "Delve", "Improvise", "Emerge", "Affinity"]
)
def test_only_discount_is_removed(name):
    suffix = {"Emerge": " {4}{U}", "Affinity": " for artifacts"}.get(name, "")
    r = card(name + suffix + "\nFlying", [name, "Flying"])
    assert r["group"] == name.lower()
    assert r["stage"] == 1 and r["keys"] == ["flying"] and r["facts"] == {}
    assert r["pt"] == (4, 4)


@pytest.mark.parametrize(
    ("condition", "expected"),
    [
        ("for each card in your graveyard", "graveyard"),
        ("for each creature in your party", "battlefield"),
        ("if you control a Desert", "battlefield"),
        ("if a creature died this turn", "event"),
    ],
)
def test_classify_and_retain_other_effects(condition, expected):
    r = card(
        "This spell costs {1} less to cast "
        + condition
        + ".\nWhen this creature enters, draw a card."
    )
    assert (
        r["group"] == expected and "cheaper" not in r["facts"] and "draw" in r["facts"]
    )


def test_exclude_overlaps_and_other_players_but_keep_unrelated_effects():
    assert card("Assist", ["Assist"]) is None
    assert card("Convoke\nCycling {2}", ["Convoke", "Cycling"]) is None
    assert card("Instant spells you cast cost {1} less to cast.")["group"] == "control"


def test_mechanism_estimate_falls_back_and_shrinks_towards_shared():
    past = np.array([[0, 1, 2, 3]] * 8 + [[1, 0, 2, 3]])
    got = policies(past, np.array(["event"] * 8 + ["delve"]), ["delve", "emerge"])
    assert got["shared"] == [0, 0]
    assert got["separate"] == [1, 0]
    assert got["partial"] == [0, 0]


def test_linear_extension_only_applies_to_the_unobserved_tail():
    raw = np.array([[10, 10, 10, 8], [11, 11, 9, 6], [9, 7, 6, 4]], dtype=float)
    result = extend(raw, [9, 8, 7])
    np.testing.assert_allclose(result, [[14, 12, 10, 8], [13, 11, 9, 6], [9, 7, 6, 4]])


def test_later_results_cannot_change_choices_within_period():
    years = np.array([2019, 2020, 2021, 2024])
    groups = np.array(["delve"] * 4)
    errors = np.array([[2, 0, 4, 6], [0, 2, 4, 6], [0, 2, 4, 6], [2, 0, 4, 6]])
    choices = evaluate(errors, years, groups)
    assert choices["separate"][1:] == [1, 1, 0]
    errors[-1] = [100, 100, 100, 0]
    assert choices == evaluate(errors, years, groups)


def test_transfer_scores_exclude_affinity_but_use_its_earlier_evidence():
    rows = [
        {"year": 2019, "set": "A", "group": "affinity"},
        {"year": 2020, "set": "B", "group": "affinity"},
        {"year": 2021, "set": "C", "group": "event"},
        {"year": 2024, "set": "D", "group": "event"},
    ]
    errors = np.array([[3, 0, 4, 6], [8, 0, 4, 6], [0, 2, 4, 6], [1, 0, 4, 6]])
    recent = report(rows, errors)["recent"]
    assert recent["all"]["cards"] == 3
    transfer = recent["non_affinity"]
    assert transfer["cards"] == 2
    assert transfer["one_omit_set"] == {"C": -1, "D": 4}
    assert transfer["models"]["shared"]["mse"] == 2
    assert transfer["models"]["separate"]["mse"] == 2.5


def test_midpoint_averages_forecasts_before_scoring_and_uses_only_transfer_cards():
    rows = [
        {
            "year": year,
            "set": str(i),
            "group": group,
            "mv": 7,
            "pt": [5, 5],
            "pips": "U",
            "frame": "U",
            "rarity": "common",
        }
        for i, (year, group) in enumerate(
            [
                (2019, "event"),
                (2020, "graveyard"),
                (2024, "event"),
                (2024, "control"),
                (2024, "affinity"),
            ]
        )
    ]
    errors = np.array([[2, -2, -4, -6]] * 3 + [[8, 6, 4, 2]] * 2)
    checks = exploratory(rows, errors)
    assert checks["midpoint"]["recent"]["mse"] == 0
    assert checks["midpoint"]["recent"]["cards"] == 2
    assert checks["seven_match"]["covered"] == 1
    assert checks["seven_other_reductions"]["cards"] == 1
