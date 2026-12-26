import json

import numpy as np
import pytest

from generation import forge_rules
from generation.text_synthesizer import _synthesize_creature_text, creature_draw
from models.mechanics import (
    PHRASES,
    Activation,
    Effect,
    Mechanic,
    draw_lines,
    parse_draw,
)
from scripts import audit_draw


@pytest.mark.parametrize(
    ("event", "colors", "mv", "rarity", "expected"),
    [
        (
            "attack",
            ["W"],
            4,
            "rare",
            "Whenever this creature attacks, draw a card. This ability triggers only once each turn.",
        ),
        (
            "other_etb",
            ["G"],
            4,
            "common",
            "Whenever another creature enters under your control, draw a card.",
        ),
        (
            "self_etb",
            ["B"],
            5,
            "rare",
            "When this creature enters, you draw two cards and you lose 2 life.",
        ),
        ("dies", ["U", "B"], 5, "rare", "When this creature dies, draw two cards."),
        (
            "activated",
            ["B"],
            7,
            "mythic",
            "{3}{B}, {T}: You draw a card and you lose 1 life.",
        ),
        ("activated", [], 0, "common", "{2}, {T}: Draw a card."),
    ],
)
def test_generated_draw_is_identical_to_existing_wording(
    event, colors, mv, rarity, expected
):
    item = creature_draw(event, colors, mv, rarity)
    assert item.render() == expected
    assert parse_draw(expected) == item
    rng = np.random.default_rng(42)
    assert (
        _synthesize_creature_text(colors, mv, rarity, [], [event, "draw"], [], rng)
        == expected
    )
    assert rng.random() == np.random.default_rng(42).random()


def test_generation_grid_and_every_spell_phrase():
    grid = audit_draw.generation_grid()
    assert sum(x["distinct"] for x in grid.values()) == 37
    assert sum(x["cases"] for x in grid.values()) == 5720
    for row in grid.values():
        assert row["distinct"] == row["recovered"]
        assert row["cases"] == row["roundtrip"]
    for effects in PHRASES:
        item = Mechanic("spell", effects)
        assert parse_draw(item.render(), spell=True) == item


def test_costs_conditions_targets_and_drawbacks_are_separate():
    limited = parse_draw(
        "{1}, Sacrifice an artifact: Draw a card. Activate only once each turn."
    )
    assert limited.cost == Activation("{1}", sacrifice="an artifact")
    assert limited.once_per_turn and limited.frequency == "repeatable"
    once = parse_draw("{2}, {T}, Sacrifice this artifact: Draw a card.")
    assert once.frequency == "single" and once.cost.tap
    assert parse_draw("Sacrifice ~: Draw a card.").frequency == "single"
    optional = parse_draw(
        "When this creature enters, if you control an artifact, you may draw a card."
    )
    assert (
        optional.condition == "artifact"
        and optional.optional
        and optional.frequency == "single"
    )
    upkeep = parse_draw(
        "At the beginning of your upkeep, if you control a permanent named Spice, draw a card, then discard a card."
    )
    assert upkeep.event == "your_upkeep" and upkeep.condition == "spice"
    assert upkeep.effects == (Effect("draw"), Effect("discard"))
    spell = parse_draw("Target player draws two cards and loses 2 life.", spell=True)
    assert spell.effects == (
        Effect("draw", 2, "target_player"),
        Effect("lose_life", 2, "target_player"),
    )
    assert spell.cost is None and spell.frequency == "single"


@pytest.mark.parametrize(
    "line",
    [
        "When this creature enters, draw a card. Discard two cards.",
        "When this creature enters, draw a card. Activate only once each turn.",
        "When this creature enters, you may draw a card, then discard a card.",
        "{T}: Draw a card. This ability triggers only once each turn.",
        "{T}, Sacrifice two artifacts: Draw a card.",
        "Whenever this creature attacks, draw X cards.",
        "When this creature enters, if you control a land, draw a card.",
        "Draw a card.",
        "Whenever you draw a card, draw another card.",
    ],
)
def test_keep_unresolved_lines_instead_of_silently_dropping_qualifiers(line):
    assert parse_draw(line) is None
    assert list(draw_lines("Flying\n" + line)) == [
        {"line": 2, "status": "unresolved", "text": line, "mechanic": None}
    ]


def test_watch_draw_and_draw_reward_are_distinct():
    text = "Whenever you draw your second card each turn, create a Spice token.\nWhen this creature enters, draw a card."
    watcher, reward = draw_lines(text)
    assert watcher["status"] == "draw_trigger" and watcher["mechanic"] is None
    assert reward["status"] == "matched" and reward["mechanic"]["frequency"] == "single"


def test_forge_only_accepts_reviewed_draw_bindings():
    mechanic = creature_draw("attack", ["U"], 3, "common")
    card = {
        "name": "Storm Guide",
        "type_line": "Creature — Human Scout",
        "mana_cost": "{2}{U}",
        "power": "2",
        "toughness": "1",
        "rarity": "common",
        "oracle_text": mechanic.render(),
    }
    script = forge_rules.translate(card)
    assert "Mode$ Attacks" in script[0] and "DB$ Draw | NumCards$ 1" in script[1]
    for change in (
        {"optional": True},
        {"once_per_turn": True},
        {"condition": "artifact"},
    ):
        variant = Mechanic(mechanic.event, mechanic.effects, **change)
        assert parse_draw(variant.render()) == variant
        with pytest.raises(ValueError):
            forge_rules.translate({**card, "oracle_text": variant.render()})


def test_invalid_structures_cannot_render():
    draw = (Effect("draw"),)
    for variant in [
        Mechanic("unknown", draw),
        Mechanic("activated", draw),
        Mechanic("spell", draw, Activation("{T}")),
        Mechanic("spell", draw, condition="artifact"),
        Mechanic("attack", (Effect("draw", 90),)),
        Mechanic("activated", draw, Activation("{1}\nOther")),
        Mechanic("attack", draw, condition="unknown"),
    ]:
        with pytest.raises(ValueError):
            variant.render()


def test_historical_population_and_contexts():
    baseline = json.loads(audit_draw.BASELINE.read_bytes())
    result = json.loads(audit_draw.SUMMARY.read_bytes())
    assert result["source"] == baseline["source"]["catalog_sha256"]
    assert result["products"] == len(baseline["split"]["development"])
    assert result["observations"] == baseline["counts"]["included"]
    assert sum(v["mentions"] for v in result["groups"].values()) == 3409
    for key in ("single", "repeatable"):
        stats = result["groups"][key]
        assert (
            stats["baseline"]
            < stats["matched"]
            == stats["roundtrip"]
            < stats["mentions"]
        )
    for example in result["examples"].values():
        assert example["set"] in baseline["split"]["development"]
    assert audit_draw.cue("when this creature enters, draw x cards.", False) == "single"
    assert audit_draw.cue("{t}: draw x cards.", False) == "repeatable"
    assert audit_draw.cue("skip your draw step.", False) == "other"
    assert audit_draw.cue("whenever you draw a card, gain 1 life.", False) == "other"
    assert audit_draw.cue("• draw a card.", True) == "uncertain"
