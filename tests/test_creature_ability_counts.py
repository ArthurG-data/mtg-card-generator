import numpy as np
import pytest

from generation.text_synthesizer import _synthesize_creature_text
from scripts.audit_creature_ability_counts import (
    Fill,
    change,
    diversity,
    editable,
    metrics,
    targets,
)
from scripts.creature_ability_counts import (
    STATES,
    Counts,
    describe,
    features,
    score,
)


@pytest.mark.parametrize(
    "text,count,narrow,entry",
    [
        ("Flying, ward {2}", 0, 0, False),
        ("Flying, cycling {2}", 1, 0, False),
        ("Cycling {2}\nThis creature can't block.", 2, 1, False),
        ("This creature enters with two +1/+1 counters on it.", 0, 0, False),
        (
            "When ~ enters the battlefield, put a +1/+1 counter on this creature.",
            1,
            1,
            True,
        ),
        (
            "When this creature enters, choose one —\n• Draw a card.\n• You gain 2 life.",
            1,
            1,
            True,
        ),
        ("When this creature dies, draw a card, then discard a card.", 1, 1, False),
        (
            "This creature can't block.\nFlying\n{T}: Add {U}.\nWhen this creature enters, draw a card.",
            2,
            2,
            True,
        ),
    ],
)
def test_count_linked_actions_once(text, count, narrow, entry):
    d = describe(text)
    assert d.state == (count, entry)
    assert d.narrow == narrow and not d.blank


def test_empty_tag_set_is_not_a_vanilla_label():
    assert describe("").blank
    assert metrics("As long as you control an artifact, this creature gets +1/+0.")[
        "no_tag_rules"
    ]
    assert not describe("This creature enters with two +1/+1 counters on it.").payload
    assert describe("When this creature enters, draw a card.").payload
    assert describe("Flying, ward {2}").evergreen


def test_probability_marginals_and_no_label_features():
    row = {
        "desc": describe("When this creature enters, draw a card."),
        "mv": 4,
        "rarity": "common",
        "color": "U",
    }
    other = dict(row, desc=describe("This creature can't block."))
    assert features(row, "era", 2024) == features(other, "era", 2024)
    assert np.array_equal(score(np.eye(5)[[2]], [row]), [[0, 0, 0]])
    assert np.array_equal(score(np.eye(5)[[1]], [row]), [[0, 1, 2]])
    assert np.array_equal(score(np.eye(5)[[4]], [row]), [[2, 0, 2]])


def test_recent_fit_ignores_remote_rows_and_cutoff_year():
    rows = [
        {
            "year": year,
            "mv": 2,
            "rarity": "common",
            "color": "W",
            "desc": describe(text),
        }
        for year, text in [
            (2019, ""),
            (2020, "This creature can't block."),
            (2023, "When this creature enters, draw a card."),
            (2024, ""),
        ]
    ]
    model = Counts(rows, 2024, "recent")
    pred = model.predict(rows)
    assert np.allclose(pred.sum(1), 1)
    assert not pred[:, [0, 3, 4]].any()


def test_interventions_share_counts_and_keep_only_the_requested_components():
    p = np.array([0, 0, 0, 1, 0])
    old = (1, True)
    assert targets(p, old, "x", "linked") == old
    assert targets(p, old, "x", "count") == (2, True)
    assert targets(p, old, "x", "joint") == (2, False)
    assert targets([0, 1, 0, 0, 0], old, "x", "timing") == (1, False)
    assert targets([1, 0, 0, 0, 0], old, "x", "count") == (0, False)


def test_round_trip_and_preserve_keyword():
    rows = [
        {
            "desc": describe("Cycling {2}\nThis creature can't block."),
            "color": "U",
            "rarity": "common",
        }
    ]
    fill = Fill(rows)
    c = {
        "type_tags": [],
        "abilities": ["self_etb", "activated"],
        "keywords": ["Flying"],
        "colors": ["U"],
        "cmc": 3,
        "mana_cost": "{2}{U}",
        "rarity_name": "common",
    }
    c["oracle_text"] = _synthesize_creature_text(
        ["U"], 3, "common", c["keywords"], c["abilities"], [], np.random.default_rng(0)
    )
    assert editable(c) and not editable(dict(c, abilities=["tokens"]))
    assert not editable(dict(c, type_tags=["Equipment"]))
    for target in STATES:
        x = change(c, target, fill, "x")
        assert x["oracle_text"].startswith("Flying")
        assert describe(x["oracle_text"]).state == target
        assert ("self_etb" in x["abilities"]) == target[1]
    assert c["abilities"] == ["self_etb", "activated"]


def test_diversity_is_within_set_and_ignores_keyword_only_cards():
    result = diversity(
        [
            ("a", "Flying"),
            ("a", "Cycling {2}"),
            ("a", "Cycling {2}"),
            ("b", "Cycling {2}"),
        ]
    )
    assert result == {"texts": 3, "extra_copies": 1, "extra_percent": 33.333}
