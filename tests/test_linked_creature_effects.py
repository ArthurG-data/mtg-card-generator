from random import Random

import numpy as np
import pytest

from generation.text_synthesizer import _synthesize_creature_text
from scripts.audit_linked_creature_effects import facts, render, revise, sample
from scripts.linked_creature_effects import (
    ACTIONS,
    AMOUNTS,
    GATES,
    METHODS,
    TIMES,
    Model,
    Rule,
    Slot,
    features,
    instructions,
    loss,
    probabilities,
    summarize,
)


@pytest.mark.parametrize(
    "text,effect,rule",
    [
        (
            "When ~ enters the battlefield, if you attacked this turn, draw a card.",
            "draw",
            ("self_etb", "conditional", "1"),
        ),
        (
            "Whenever another creature enters under your control, you gain 3 life.",
            "lifegain",
            ("other_etb", "plain", "3+"),
        ),
        (
            "{1}, {T}, Sacrifice this creature: Draw two cards.",
            "draw",
            ("activated", "paid", "2"),
        ),
        (
            "{T}: Scry 2. Activate only if you control another creature.",
            "scry_surveil",
            ("activated", "conditional", "2"),
        ),
        (
            "When this creature dies, create two 3/3 green Beast creature tokens.",
            "tokens",
            ("dies", "plain", "2"),
        ),
        (
            "Whenever this creature attacks, put a +1/+1 counter on this creature.",
            "counters",
            ("attack", "plain", "1"),
        ),
        (
            "Whenever you cast your second spell each turn, draw a card for each creature you control.",
            "draw",
            ("other", "conditional", "variable"),
        ),
        (
            "When this creature enters, you may pay {1}. If you do, draw a card.",
            "draw",
            ("self_etb", "paid", "1"),
        ),
    ],
)
def test_instruction_local_structure(text, effect, rule):
    assert list(instructions(text)) == [(effect, rule)]


def test_lines_do_not_borrow_events_or_costs_and_unread_is_not_blank():
    text = (
        "When this creature enters, draw a card.\n{T}, Discard a card: You gain 2 life."
    )
    assert list(instructions(text)) == [
        ("draw", ("self_etb", "plain", "1")),
        ("lifegain", ("activated", "paid", "2")),
    ]
    for text in (
        "This creature enters with two +1/+1 counters on it.",
        "When this creature enters, draw a card, then discard a card.",
        'Flying\nCreatures you control have "{T}: Draw a card."',
        "Whenever you draw a card, untap this creature.",
    ):
        assert not list(instructions(text)) and not facts(text)["blank"]


def test_models_observe_only_the_available_prefix():
    x = Slot("draw", "U", "common", 2)
    for m in METHODS:
        assert features("when", m, x, "dies", "paid") == features("when", m, x)
        assert features("gate", m, x, "dies", "paid") == features(
            "gate", m, x, "dies", "conditional"
        )
    assert features("when", "separate", x) == features(
        "when", "separate", x._replace(effect="tokens", mana=5)
    )
    assert features("when", "timing", x) != features(
        "when", "timing", x._replace(mana=5)
    )


@pytest.fixture(scope="module")
def tables():
    train = [
        (Slot(k, "U", "common", 2), Rule(t, g, a))
        for k in ACTIONS
        for t, g, a in zip(TIMES, GATES, AMOUNTS)
    ]
    return Model(train).table([x for x, _ in train])


def test_probability_chain_normalizes_even_for_unseen_levels(tables):
    t = tables[Slot("draw", "U", "common", 2)]
    for m in METHODS:
        assert all(
            abs(sum(p.values()) - 1) < 1e-10 and min(p.values()) > 0 for p in t.values()
        )
        total = sum(
            np.exp(-loss(t, m, Rule(w, g, a)).sum())
            for w in TIMES
            for g in GATES
            for a in AMOUNTS
        )
        assert total == pytest.approx(1)
    for method in METHODS[2:]:
        assert probabilities(t, method) == probabilities(t, "timing")
        assert (
            sample(
                t,
                method,
                Rule("self_etb", "plain", "1"),
                {"attack"},
                "draw",
                Random(21),
            ).when
            == "attack"
        )


def test_single_set_weight_is_shared_across_models():
    scores = np.array([[i, 1, 2] for i in range(len(METHODS))])
    result = summarize([("AAA", "draw", scores), ("BBB", "tokens", scores + 2)])
    assert result["scores"]["quantity"]["vs_previous"] == pytest.approx([1, 1, 1])


def test_every_template_round_trips():
    c = {"colors": ["B"], "cmc": 3}
    for effect in ACTIONS:
        for when in TIMES:
            for gate in GATES:
                rule = Rule(when, gate, "1")
                text = render(c, effect, rule, "Surveil 1.")
                assert list(instructions(text)) == [(effect, rule)]
                if effect == "draw":
                    assert "lose 1 life" in text
                if effect == "tokens" and when == "other_etb":
                    assert "nontoken" in text
                if effect == "counters" and when == "dies":
                    assert "on this creature" not in text
    assert "4 life" in render(
        c, "lifegain", Rule("dies", "plain", "3+"), "You gain 4 life.", keep_amount=True
    )


def test_paired_randomness_and_preservation_of_unmodeled_text(tables):
    c = {
        "colors": ["U"],
        "mana_cost": "{1}{U}",
        "rarity_name": "common",
        "cmc": 2,
        "power": 2,
        "abilities": ["draw", "loot_rummage"],
        "keywords": ["Defender"],
    }
    c["oracle_text"] = _synthesize_creature_text(
        ["U"], 2, "common", c["keywords"], c["abilities"], [], np.random.default_rng(21)
    )
    before = c["oracle_text"].splitlines()
    assert revise(c, tables, "current", "1") is c
    for seed in range(12):
        times = []
        for m in METHODS[2:]:
            x = revise(c, tables, m, seed)
            lines = x["oracle_text"].splitlines()
            assert lines[0] == before[0] and lines[2] == before[2]
            assert "attack" not in x["abilities"] and "self_etb" not in x["abilities"]
            times.append(next(instructions(lines[1]))[1].when)
        assert len(set(times)) == 1
    assert c["oracle_text"].splitlines() == before


def test_entry_floor_counts_default_and_unmodeled_lines_once(monkeypatch, tables):
    import pandas as pd

    from scripts import audit_linked_creature_effects as audit

    monkeypatch.setattr(audit, "SEEDS", range(1))
    printed = [{"mv": 2, "pips": "U", "rarity": "common", "year": 2024}] * 5
    cards = []
    for abilities in [["self_etb"], ["loot_rummage", "draw"], ["draw"], []]:
        text = _synthesize_creature_text(
            ["U"], 2, "common", [], abilities, [], np.random.default_rng(21)
        )
        cards.append(
            {
                "colors": ["U"],
                "type_line": "Creature",
                "mana_cost": "{1}{U}",
                "rarity_name": "common",
                "cmc": 2,
                "power": 2,
                "keywords": [],
                "abilities": abilities,
                "oracle_text": text,
            }
        )
    result = audit.diagnostics(printed, [(pd.DataFrame(cards), 42)], tables)
    assert result["fixed_1-2"] == {
        "default_entry": 25,
        "unsupported_entry": 25,
        "entry_floor": 50,
    }
    assert result["distinct"]["entry"] >= 50
