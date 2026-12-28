import numpy as np
import pytest

from scripts.audit_draw_variants import (
    assess,
    classify,
    correction,
    simple,
    variants,
)


def trigger(text):
    return "When this creature enters, " + text


@pytest.mark.parametrize(
    "body,expected",
    [
        ("draw a card.", "unconditional"),
        ("you draw a card and you lose 1 life.", "unconditional"),
        ("each opponent discards a card and you draw a card.", "unconditional"),
        ("draw a card, then discard a card.", "discard_after"),
        (
            "draw a card. Then discard a card unless you control another creature.",
            "discard_after",
        ),
        ("draw a card for each creature you control.", "conditional"),
        ("draw a card if a creature died this turn.", "conditional"),
        ("if you control a creature, you may draw a card.", "conditional"),
        ("you may sacrifice another creature. If you do, draw a card.", "paid"),
        ("you may discard a card. If you do, draw a card.", "paid"),
        ("you may forage. If you do, draw a card.", "paid"),
        ("if it was kicked, draw two cards.", "paid"),
        (
            "each player discards a card. If you discarded a card this way, draw a card.",
            "paid",
        ),
    ],
)
def test_order_and_prerequisites(body, expected):
    assert classify(trigger(body))["effect"] == expected


def test_overlap_and_other_paragraphs():
    text = trigger(
        "if you attacked this turn, you may draw a card. If you do, discard a card."
    )
    row = classify(text)
    assert row["gate"] and row["after"] and row["effect"] == "conditional"
    assert not simple(dict(row, amount=1))
    other = classify(
        trigger("draw a card.") + "\nWhenever you attack, you may pay {1}."
    )
    assert other["effect"] == "unconditional" and other["separate"]
    charged = classify(
        "As an additional cost to cast this spell, sacrifice a creature.\n"
        + trigger("draw a card.")
    )
    assert charged["extra_cost"] and charged["effect"] == "paid"
    with pytest.raises(ValueError):
        classify("When this creature dies, draw a card.")


def test_replacement_keeps_stats_and_classic_keys_and_removes_secondary_rules():
    text = (
        "Flying\n" + trigger("draw two cards, then discard a card.") + "\n{T}: Add {U}."
    )
    row = dict(classify(text), pt=(3, 3), keys=["flying"], amount=2, facts={"extra": 1})
    full, isolated, bare = variants(row)
    assert full is row
    assert isolated["facts"]["discard your own"] == 1
    assert "discard your own" not in bare["facts"]
    for r in [isolated, bare]:
        assert r["pt"] == (3, 3) and r["keys"] == ["flying"]
        assert "extra" not in r["facts"]
        assert r["facts"]["amount: draw"] == 2


def test_price_correction_uses_only_earlier_errors_and_shrinks_sparse_groups():
    history = [
        {"year": 2017, "effect": "paid", "error": -1},
        {"year": 2017, "effect": "conditional", "error": 1},
        {"year": 2024, "effect": "paid", "error": 10},
        {"year": 2025, "effect": "paid", "error": 10},
    ]
    assert correction(history, 2024, None) == 0
    assert correction(history, 2024, "paid") == pytest.approx(-0.5 / 3.5)
    assert correction(history, 2024, "discard_after") == 0
    assert correction(history, 2026, "paid") == 0.75


def test_calibration_and_body_weights_are_independent():
    class Model:
        def factors(self, label, prior):
            return np.array([[1, 1], [1, 2], [2, 1]])

    r = dict(
        classify(trigger("draw a card.")),
        year=2024,
        set="X",
        pt=(2, 1),
        name="test",
        mv=2,
        amount=1,
        pips="U",
        clean=True,
    )
    prior = {(1, 1): 0.5, (2, 1): 0.5}
    prices = np.zeros((3, 3, 20))
    prices[:, :, :3] = [[0.25, 0.5, 0.25], [0.75, 0.25, 0], [0.25, 0.75, 0]]
    case = (r, prior, 1.5, prices)
    result = assess(case, Model(), [], r["effect"])
    assert result["body"]["current_current"] == pytest.approx(2 * 0.25**2)
    assert result["body"]["split_shared"] == pytest.approx(2 * (1 / 7) ** 2)
    assert result["body"]["split_split"] == pytest.approx(2 * 0.4**2)
    assert result["residual"] == 0.5 and result["unchanged"]
    assert result["mana"]["current"] == result["mana"]["shared"]


def test_two_groups_share_payment_and_condition_errors_only():
    history = [
        {"year": 2022, "effect": "paid", "error": -1},
        {"year": 2022, "effect": "unconditional", "error": 1},
    ]
    paid = correction(history, 2024, "paid", binary=True)
    assert correction(history, 2024, "conditional", binary=True) == paid < 0
    assert correction(history, 2024, "unconditional", binary=True) == -paid
