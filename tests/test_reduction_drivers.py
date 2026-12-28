import numpy as np
import pytest

from scripts.audit_reduction_drivers import (
    MODELS,
    evaluate,
    fit,
    follow_up,
    interpolate,
    predict,
    properties,
    qualifying,
    supply,
)


@pytest.mark.parametrize(
    ("group", "line", "pips", "maximum", "scales", "timing", "payment"),
    [
        (
            "event",
            "This spell costs {2} less to cast if a creature died this turn.",
            "GG",
            2,
            False,
            True,
            "check",
        ),
        (
            "event",
            "This spell costs {2} less to cast if it's bargained.",
            "GG",
            2,
            False,
            False,
            "spend",
        ),
        (
            "event",
            "This spell costs {1} less to cast for each creature you attacked with this turn.",
            "W",
            6,
            True,
            True,
            "check",
        ),
        ("battlefield", "For each creature in your party", "", 4, True, False, "check"),
        ("battlefield", "For each basic land type", "G", 5, True, False, "check"),
        (
            "battlefield",
            "Can't reduce by more than {5}.",
            "WWW",
            4,
            True,
            False,
            "check",
        ),
        ("convoke", "Convoke", "RR", 5, True, False, "tap"),
        ("delve", "Delve", "B", 6, True, False, "spend"),
        ("emerge", "Emerge {4}{C}{U}", "", 5, True, False, "spend"),
    ],
)
def test_rule_dimensions(group, line, pips, maximum, scales, timing, payment):
    assert properties(group, line, 7, pips) == {
        "generic": 7 - len(pips),
        "per_opponent": False,
        "maximum": maximum,
        "scales": scales,
        "this_turn": timing,
        "payment": payment,
    }


def test_supply_only_for_direct_matches():
    assert qualifying("affinity", "Affinity for tokens") is None
    assert qualifying("affinity", "Affinity for Equipment") == {"Equipment"}
    assert qualifying(
        "graveyard", "For each instant and sorcery card in your graveyard."
    ) == {"Instant", "Sorcery"}
    assert (
        qualifying(
            "graveyard",
            "For each Cave you control and each Cave card in your graveyard.",
        )
        is None
    )
    assert (
        qualifying(
            "graveyard",
            "For each creature card you own in exile and in your graveyard.",
        )
        is None
    )


def test_opportunity_denominator_excludes_target_and_keeps_expensive_cards():
    target = {"mv": 5, "name": "A"}
    cheap = {
        "mv": 3,
        "name": "B",
        "front": ["Artifact"],
        "subs": ["Equipment"],
        "weight": 3,
    }
    other = {**cheap, "name": "C", "mv": 5, "weight": 1}
    assert supply([target, cheap, other], target, {"Equipment"}) == {
        "weighted": 0.75,
        "equal": 0.5,
    }


def test_shared_fit_and_interpolation_use_signed_steps():
    errors = np.array([[3, 1, -2, -6], [0, -1, -4, -9]])
    offsets = fit([{}, {}], errors, [{}, {}], ())
    np.testing.assert_allclose(offsets, [6 / 5, 6 / 5])
    np.testing.assert_allclose(interpolate(errors, offsets), [0.4, -1.6])


def fixture():
    rows = [
        {
            "year": year,
            "name": name,
            "group": group,
            "set": name,
            **properties(group, line, 5, "G"),
        }
        for year, name, group, line in [
            (2019, "A", "convoke", "Convoke"),
            (2020, "B", "affinity", "Affinity for artifacts"),
            (
                2023,
                "C",
                "battlefield",
                "This spell costs {1} less to cast if you control a Desert.",
            ),
            (2024, "D", "delve", "Delve"),
        ]
    ]
    return rows, np.array(
        [[4, 2, 0, -2], [2, 0, -2, -4], [0, -2, -4, -6], [1, -1, -3, -5]]
    )


def test_fit_freezes_before_each_period_and_respects_card_limits():
    rows, errors = fixture()
    _, amounts, _, counts = predict(rows, errors, MODELS)
    assert counts[2020]["payment"] == {"tap": 1}
    assert counts[2024]["payment"] == {"tap": 1, "check": 2}
    np.testing.assert_allclose(amounts["shared"], [2, 1, 1])
    errors[1:] += 100
    other = predict(rows, errors, MODELS)[1]
    for k in amounts:
        np.testing.assert_allclose(amounts[k][:2], other[k][:2])
    assert other["shared"][2] == 3


def test_transfer_and_follow_up_compare_identical_targets():
    rows, errors = fixture()
    output = evaluate(rows, errors, MODELS, "shared")
    assert output["all"]["cards"] == 3
    main = output["non_affinity"]
    assert main["cards"] == main["sets"] == 2
    assert main["models"]["shared"]["mse"] == 2.5
    checks = follow_up(rows, errors)
    assert checks["models"]["joint"]["mse"] == main["models"]["joint"]["mse"]
    assert checks["models"]["midpoint"]["mse"] == 0.5
    assert set(checks["card_loss_minus_joint"]) == {"C", "D"}
    assert checks["duel_mse"] == checks["models"]["joint"]["mse"]


def test_duel_check_limits_an_opponent_based_reduction():
    rows, errors = fixture()
    rows[2].update(
        properties(
            "event",
            "This spell costs {1} less to cast for each opponent who was dealt damage this turn.",
            5,
            "R",
        )
    )
    rows[2]["group"] = "event"
    checks = follow_up(rows, errors)
    assert checks["duel_mse"] < checks["models"]["joint"]["mse"]
