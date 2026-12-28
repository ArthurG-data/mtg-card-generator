import numpy as np
import pytest

from models.color_bodies import training_rows
from models.mana_layers import COLOR_POWER, forecast, frozen_prices
from scripts.audit_ability_pricing import measure, mix, paragraphs, select
from scripts.frozen_prices import check, verify


def test_frozen_price_reference_covers_both_layers_for_every_fold():
    results = verify()
    assert {a: n for a, (n, _) in results.items()} == {
        2010: 2955,
        2020: 1599,
        2024: 735,
        2026: 735,
    }


def test_first_two_layers_need_no_ability_examples_or_labels():
    rows = training_rows()
    train = [r for r in rows if r["year"] < 2024]
    test = [r for r in rows if r["year"] >= 2024]
    expected = forecast(COLOR_POWER, train, test)[:2]
    check(2024, expected)
    stripped = [dict(r, facts={}, words=0, mv=99) for r in test]
    prices = frozen_prices([r for r in train if r["stage"] < 2], stripped)
    np.testing.assert_allclose(prices, expected, atol=1e-10, rtol=0)
    prices[1, 0, 2] += 0.001
    with pytest.raises(AssertionError, match="keyword forecast changed"):
        check(2024, prices)


@pytest.mark.parametrize(
    "text,n",
    [
        ("Flying, haste\nWard {2} (Reminder text.)", 0),
        ("This creature enters with two +1/+1 counters on it.\nFlying", 0),
        ("When this creature enters, draw a card. Then discard a card.", 1),
        ("Choose one —\n• Draw a card.\n• You gain 3 life.", 1),
        ("Flying\nWhen this creature dies, draw a card.\n{T}: Add {G}.", 2),
        ("When this creature enters, put a +1/+1 counter on this creature.", 1),
    ],
)
def test_ability_paragraphs(text, n):
    assert paragraphs(text) == n


def test_mix_only_last_step_before_normalizing_the_body_distribution():
    price = np.zeros((2, 20))
    price[0, 1] = 1
    price[1, 3] = 1
    np.testing.assert_array_equal(mix(*price)[[0, -1]], price)
    result = measure(
        {"mv": 3, "pt": (5, 2)},
        price,
        {(5, 2): 0.75, (2, 2): 0.25},
        np.array([[0.2, 0.6], [0.8, 0.4]]),
    )
    assert result["increment"] == pytest.approx(2)
    np.testing.assert_allclose(result["bias"], [-1, -0.5, 0, 0.5, 1])
    # The 50/50 price mixture gives both candidates a likelihood of 0.5.
    assert result["five"][2] == pytest.approx(0.75)
    assert result["brier"][2] == pytest.approx(0.125)
    assert result["five"][0] == pytest.approx(0.5)
    assert result["five"][-1] == pytest.approx(6 / 7)
    with pytest.raises(ValueError, match="Empty distribution"):
        measure({"mv": 3, "pt": (2, 2)}, price, {(2, 2): 1}, np.zeros((2, 1)))


def test_selection_guards_forward_price_accuracy_and_prefers_full_weight_on_ties():
    assert select([0.5, 0.7, 0.8], [0.4, 0.2, 0.3]) == 1
    assert select([0.7, 0.7, 0.7], [0.2, 0.2, 0.3]) == 2


def test_timing_analysis_counts_one_action_once_and_excludes_partial_reads():
    from scripts.audit_ability_pricing import by_timing

    facts = {"activated: draw": 1, "draw": 1, "amount: draw": 2, "pay mana": 2}
    row = {"paragraphs": 1, "facts": facts}
    rows = [row] * 10 + [
        {"paragraphs": 1, "facts": dict(facts, **extra)}
        for extra in (
            {"unread": 1},
            {"activated: gain life": 1},
            {"keyword: cycling": 1},
        )
    ]
    data = {
        "increment": np.array([0.5] * 10 + [4] * 3),
        "bias": np.tile([-0.3, 0.2], (13, 1)),
    }
    report = by_timing(rows, data, np.array(["A", "B"] * 6 + ["A"]))
    assert report["activated"]["cards"] == 10
    assert report["activated"]["added_mana"] == pytest.approx(0.5)
    assert report["activated"]["printed_minus_keywords"] == pytest.approx(0.3)
    assert report["activated"]["bias"] == pytest.approx(0.2)
