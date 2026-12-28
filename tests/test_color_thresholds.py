import numpy as np
import pytest

from scripts.audit_color_thresholds import (
    assess,
    color,
    cutoff,
    matched,
    overlap,
    prices,
)
from scripts.audit_power_prices import replay_fold


def card(c, p, t=3, mv=4, year=2021, stage=0):
    return {
        "pt": (p, t),
        "mv": mv,
        "pips": c,
        "year": year,
        "set": str(year),
        "family": "expansion",
        "frame": "Creature",
        "rarity": "common",
        "stage": stage,
        "keys": ["flying"] if stage == 1 else [],
        "words": 0,
        "facts": {},
        "flex": False,
    }


@pytest.mark.parametrize(
    ("symbols", "expected"), [("UU", "U"), ("UG", "other"), ("", "other")]
)
def test_mono_assignments(symbols, expected):
    assert color(card(symbols, 4)) == expected


def test_overlap_requires_same_set_and_mana_and_weights_both_colors():
    rows = [
        card("U", 3),
        card("G", 5),
        card("U", 5, mv=5),
        card("G", 3, mv=5),
        card("G", 3, mv=5),
        card("G", 6, mv=6),
        card("U", 5, year=2023),
    ]
    result = overlap(rows)
    assert result["cells"] == 2
    assert result["G"]["cards"] == 3
    assert result["G"]["p5"] == pytest.approx(3 / 7)
    assert result["U"]["p5"] == pytest.approx(4 / 7)


def test_equal_weight_exact_matches_preserve_symbol_counts_and_other_stat():
    rows = [
        card("U", 5, mv=6),
        card("U", 5, mv=8),
        card("G", 5, mv=5),
        card("GG", 5, mv=4),
        card("G", 5, t=4, mv=4),
        card("U", 6),
        card("G", 6),
    ]
    assert matched(rows)["five_plus"] == {"cells": 2, "gap": 1}


def test_slopes_can_rise_and_fall_and_missing_support_is_not_extrapolated():
    rows = []
    for c in "WUBRG":
        for year in [2019, 2020, 2021]:
            for p in range(1, 5 if c == "W" else 7):
                for t in (1, 3, 5):
                    price = (
                        2 * p
                        + t
                        + (year - 2019)
                        + max(p - 4, 0) * {"U": 1, "G": -1}.get(c, 0)
                    )
                    rows.append(card(c, p, t, price, year))
    estimate = prices(rows, 4)
    assert "above" not in estimate["W"]
    assert estimate["U"]["above"]["estimate"] == pytest.approx(3)
    assert estimate["G"]["above"]["estimate"] == pytest.approx(1)
    assert estimate["U_minus_G"]["change"]["estimate"] == pytest.approx(2)
    assert estimate["U_minus_G"]["body_5_5"]["estimate"] == pytest.approx(2)


@pytest.mark.parametrize("knot", [4, 5])
def test_only_larger_queries_change_even_with_keyword_and_rule_layers(knot):
    train = [card("G", p, mv=p + s, stage=s) for s in range(3) for p in range(1, 8)]
    test = [card("G", p, stage=s) for s in range(3) for p in [knot, knot + 2]]
    for r in test:
        del r["mv"]
    ref = replay_fold(train, test, "locked")
    result = replay_fold(train, test, "locked", query_knot=knot)
    np.testing.assert_allclose(result[:, ::2], ref[:, ::2])
    assert not np.allclose(ref[:, 1::2], result[:, 1::2])
    assert np.allclose(result.sum(axis=2), 1)


def test_color_choice_shrinks_and_low_power_cards_cannot_change_it():
    rows = [card("U", 5), card("G", 6), card("G", 4)]
    errors = {4: np.array([1.0, 0.0, 100.0]), 5: np.array([0.0, 2.0, 0.0])}
    assert cutoff(rows, errors, prior=0)["U"] == 5
    assert cutoff(rows, errors)["U"] == 4
    assert cutoff(rows, errors)["shared"] == 4
    assert cutoff(rows, {4: errors[4], 5: errors[4]})["shared"] == 5


def test_latest_labels_do_not_choose_thresholds():
    rows = [card("U", 6, mv=4), card("U", 6, mv=5, year=2024)]

    def point(n):
        return np.eye(20)[[n - 1, n - 1]]

    predictions = {
        "locked": point(6),
        "4": point(4),
        "5": point(5),
        "neighbors": point(4),
    }
    a = assess(rows, predictions)
    rows[-1]["mv"] = 4
    b = assess(rows, predictions)
    assert a["thresholds"] == b["thresholds"]
    assert a["latest"]["all"]["color"]["rps"] == 1
    assert b["latest"]["all"]["color"]["rps"] == 0
