import numpy as np
import pytest

from scripts.audit_effect_distributions import (
    Estimate,
    design,
    distribution,
    metrics,
    posterior,
)
from scripts.effect_matches import contrasts, shift_draw, spell_draw
from scripts.effect_text import read_effect


@pytest.mark.parametrize(
    "host,text,family,n,clean",
    [
        ("Instant", "Destroy target creature.", "destroy", 1, True),
        ("Sorcery", "Destroy target tapped creature.", "destroy", 1, False),
        ("Sorcery", "Draw two cards.", "draw", 2, True),
        ("Instant", "~ deals 3 damage to any target.", "damage", 3, True),
        ("Enchantment", "When this enchantment enters, draw a card.", "draw", 1, True),
        (
            "Creature",
            "Flying\nWhen this creature enters, it deals 2 damage to target creature.",
            "damage",
            2,
            True,
        ),
        (
            "Creature",
            "This creature enters with three +1/+1 counters on it.\nWhen this creature enters, draw a card.",
            "draw",
            1,
            True,
        ),
        (
            "Creature",
            "When this creature enters, target creature gets -X/-X until end of turn.",
            "shrink",
            None,
            False,
        ),
        (
            "Enchantment",
            "Enchant creature\nEnchanted creature gets -2/-2.",
            "shrink",
            2,
            True,
        ),
        ("Instant", "Draw a card. Destroy target creature.", "destroy", 1, False),
        (
            "Creature",
            "When this creature enters, exile target creature until this creature leaves the battlefield.",
            "exile",
            1,
            False,
        ),
    ],
)
def test_study_reader(host, text, family, n, clean):
    e = read_effect(text, host)
    assert (e.family, e.amount, e.clean) == (family, n, clean)
    assert e.aura == (host == "Enchantment" and family == "shrink")


@pytest.mark.parametrize(
    "host,text",
    [
        ("Creature", "When another creature enters, draw a card."),
        ("Creature", "{2}: Draw a card."),
        ("Creature", "When this creature dies, draw a card."),
        ("Enchantment", "At the beginning of your upkeep, draw a card."),
        ("Instant", "Exile target creature, then return it to the battlefield."),
        ("Instant", "Exile target creature card from a graveyard."),
        ("Sorcery", "Destroy target artifact attached to a creature."),
        ("Instant", "Target creature gets -3/-0 until end of turn."),
        ("Instant", "Choose one —\n• Draw a card.\n• You gain 1 life."),
    ],
)
def test_later_and_different_effects_are_excluded(host, text):
    assert read_effect(text, host) is None


def test_paid_and_conditional_shrink_preserve_the_base_amount():
    paid = read_effect(
        "When this creature enters, you may discard any number of cards. When you do, up to that many target creatures each get -2/-2 until end of turn.",
        "Creature",
    )
    assert (paid.power, paid.amount) == (-2, 2) and paid.paid and paid.variable
    conditional = read_effect(
        "Morbid — When this creature enters, target creature gets -1/-1 until end of turn. If a creature died this turn, that creature gets -13/-13 instead.",
        "Creature",
    )
    assert conditional.amount == 1 and conditional.gated and conditional.variable


def card(host, text, mv, pips="U", **kwargs):
    return dict(
        host=host,
        name=str(mv),
        family="expansion",
        year=2021,
        rarity="common",
        pips=pips,
        mv=mv,
        text=text,
        price=mv,
        effect=read_effect(text, host),
        **kwargs,
    )


def test_exact_contrasts_use_pips_and_remaining_text_and_equal_group_votes():
    rows = [
        card("Instant", "Tap target creature.", 1),
        card("Instant", "Tap target creature.", 2),
        card("Instant", "Tap target creature. Draw a card.", 3),
        card("Instant", "Tap target creature. Draw a card.", 6, "UU"),
        card("Sorcery", "Tap target creature.", 1),
        card("Creature", "Flying", 2, pt=(2, 2)),
        card(
            "Creature", "Flying\nWhen this creature enters, draw a card.", 3, pt=(2, 2)
        ),
        card("Creature", "Flying", 5, pt=(4, 4)),
    ]
    m = contrasts(rows)
    assert m["instant_minus_sorcery"]["spell"]["exact"]["mean"] == 0.5
    assert m["add_draw"]["Creature"]["exact"]["mean"] == 1
    assert spell_draw(m) == [1.5]


def test_posterior_and_cost_bounds():
    prices = distribution(np.array([-3, 4, 25]), 1, "UU")
    np.testing.assert_allclose(prices.sum(1), 1)
    assert not prices[:, 0].any()
    assert np.argmax(prices, axis=1).tolist() == [1, 3, 19]
    prior = {(1, 2): 0.25, (6, 2): 0.75}
    np.testing.assert_allclose(posterior(prior, np.array([0.75, 0.25])), [0.5, 0.5])
    scores = metrics(
        {"mv": 2, "pt": (6, 2)}, prices[:1], prior, np.array([[0.75, 0.25]])
    )
    assert scores["five"][0] == 0.5 and scores["brier"][0] == 0.5
    with pytest.raises(ValueError):
        posterior(prior, np.zeros(2))


def test_draw_shift_splits_fractional_steps_and_preserves_mass_at_the_edges():
    p = np.eye(6)
    q = shift_draw(p, [1.5], "UU")
    np.testing.assert_allclose(q.sum(1), 1)
    np.testing.assert_allclose(q[0], [0, 0.5, 0.5, 0, 0, 0])
    assert q[-1, -1] == 1
    assert shift_draw(p, [-3], "UU")[0, 1] == 1


def test_transfer_is_identifiable_against_separate_fit_and_input_is_cost_blind():
    rows = [
        card("Creature", "When this creature enters, draw a card.", 1),
        card("Creature", "When this creature enters, draw two cards.", 1),
    ]
    extra = [
        card("Instant", "Draw a card.", 1),
        card("Instant", "Draw two cards.", 4),
    ] * 20
    query = rows[-1]
    assert design(query, "shared") == design(
        dict(query, mv=10, pt=(5, 6), price=22), "shared"
    )
    assert Estimate(rows, "separate").predict(query) == pytest.approx(
        Estimate(rows + extra, "separate").predict(query)
    )
    assert Estimate(rows + extra, "partial").predict(query) > 1


def test_era_check_limits_pairs_inside_each_group():
    from scripts.effect_matches import sensitivity

    rows = [
        dict(card("Instant", "Tap target creature.", 1), year=2000),
        dict(card("Instant", "Tap target creature.", 2), year=2020),
        dict(card("Instant", "Tap target creature. Draw a card.", 3), year=2021),
    ]
    check = sensitivity(contrasts(rows), rows)["add_draw"]["all"]
    assert check["full"]["mean"] == 1.5
    assert check["five_years"]["mean"] == 1
