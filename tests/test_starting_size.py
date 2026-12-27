import pytest

from models.creature_size import describe
from models.starting_size import counters, starting_bodies


def test_trigger_needs_a_surviving_body():
    start = counters(
        "When this creature enters, put two +1/+1 counters on this creature."
    )
    assert start.on_entry(0, 0) is None
    assert start.after_triggers(0, 0) is None
    assert start.on_entry(1, 1) == (1, 1)
    assert start.after_triggers(1, 1) == (3, 3)


def test_fixed_size_preserves_the_counter_payment():
    cost = "Remove a +1/+1 counter from this creature: You gain 2 life."
    start = counters("This creature enters with two +1/+1 counters on it.\n" + cost)
    assert start.on_entry(0, 0) == (2, 2)
    assert start.after_triggers(0, 0) == (2, 2)
    assert start.remaining == cost
    assert start.after_triggers(1, 2) == (3, 4)


@pytest.mark.parametrize(
    ("text", "amount"),
    [
        ("Modular 3", 3),
        ("Flying\nGraft 2 (This creature enters with two +1/+1 counters on it.)", 2),
        (
            "This creature enters with an oil counter on it.\nThis creature gets +1/+1 for each oil counter on it.",
            1,
        ),
    ],
)
def test_implicit_stats_keep_nonstat_abilities(text, amount):
    start = counters(text)
    assert start.on_entry(0, 0) == (amount, amount)
    if text.startswith("Modular") or "Graft" in text:
        assert start.remaining == text


@pytest.mark.parametrize(
    "text",
    [
        "This creature enters with a +1/+1 counter on it for each creature you control.",
        "This creature enters with X +1/+1 counters on it.",
        "When this creature enters, if you control a Bird, put a +1/+1 counter on this creature.",
        "When this creature attacks, put a +1/+1 counter on this creature.",
        "When this creature enters, put a +1/+1 counter on another target creature.",
        "When this creature enters, create a 2/2 blue Bird creature token.",
        "This creature enters with two oil counters on it.",
        "You may have this creature enter as a copy of a creature you control.",
    ],
)
def test_no_credit_for_unresolved_or_unrelated_instructions(text):
    start = counters(text)
    assert start.after_triggers(0, 0) is None
    assert start.after_triggers(1, 2) == (1, 2)
    assert start.remaining == text


def test_opposing_and_cumulative_counters():
    start = counters(
        "This creature enters with two -1/-1 counters on it.\nWhen this creature enters, put a +1/+1 counter on this creature."
    )
    assert start.on_entry(3, 3) == (1, 1)
    assert start.after_triggers(3, 3) == (2, 2)
    assert start.after_triggers(2, 2) is None


def test_zero_is_opt_in_and_other_filters_still_apply():
    card = {
        "front": ["Creature"],
        "rarity": "common",
        "reprint": False,
        "layout": "normal",
        "supers": [],
        "cost": "{G}",
        "mv": 1,
        "power": "0",
        "toughness": "0",
        "text": "Graft 1",
        "code": "A",
        "name": "Test",
    }
    product = {"release": "2020-01-01"}
    assert describe(product, card) is None
    assert describe(product, card, include_zero=True)["pt"] == 0
    for k, v in [
        ("reprint", True),
        ("cost", "{X}"),
        ("power", "1"),
        ("rarity", "rare"),
    ]:
        assert describe(product, {**card, k: v}, include_zero=True) is None


def test_compare_keeps_tokens_separate_and_rejects_unverified_triggers():
    from scripts.audit_starting_size import generated

    card = {
        "text": "When this creature enters, put a +1/+1 counter on this creature.\nWhen this creature enters, create a 2/2 green Wolf creature token.",
        "rules_body": 3,
        "words_body": 4,
        "group": 1,
        "mv": 2,
        "words": 23,
        "flying": False,
    }
    assert generated(card, "rules_body", "entry")["pt"] == 3
    assert generated(card, "rules_body", "resolved")["pt"] == 5
    assert generated(card, "words_body", "resolved")["pt"] == 6
    with pytest.raises(ValueError):
        generated({**card, "rules_body": 0}, "rules_body", "resolved")


def test_three_three_can_be_printed_four_ways_for_the_same_budget():
    options = starting_bodies(3, 3)
    assert [v.printed for v in options] == [(3, 3), (2, 2), (1, 1), (0, 0)]
    assert [v.counter_count for v in options] == [0, 1, 2, 3]
    assert options[0].text == ""
    assert options[1].text == "This creature enters with a +1/+1 counter on it."
    assert options[-1].text == "This creature enters with three +1/+1 counters on it."
    for variant in options:
        state = counters(variant.text)
        assert state.on_entry(*variant.printed) == (3, 3)
        assert not state.remaining and not state.triggered
        assert sum(variant.printed) + 2 * variant.counter_count == 6


@pytest.mark.parametrize("body", [(0, 3), (1, 1), (2, 5), (5, 2), (11, 13)])
def test_representations_preserve_both_dimensions(body):
    options = starting_bodies(*body)
    assert len(options) == min(body) + 1
    for v in options:
        assert min(v.printed) >= 0
        assert counters(v.text).on_entry(*v.printed) == body


@pytest.mark.parametrize("body", [(-1, 3), (0, 0), (3, 0), (1.5, 2)])
def test_invalid_target_body_is_rejected(body):
    with pytest.raises(ValueError):
        starting_bodies(*body)
