"""Selection audit contracts. No external catalogue needed for the tests."""

import json

import pytest

from models.mechanics import (
    Activation,
    Effect,
    Mechanic,
    Payment,
    draw_lines,
    parse_draw,
)
from scripts import draw_selection as audit


@pytest.mark.parametrize(
    ("line", "item"),
    [
        (
            "Whenever another creature you control with power 2 or less enters, you may pay {1}. If you do, draw a card.",
            Mechanic("small_etb", (Effect("draw"),), payment=Payment("mana", 1, "1")),
        ),
        (
            "At the beginning of your end step, if you gained life this turn, you may pay {2}. If you do, draw a card.",
            Mechanic(
                "your_end",
                (Effect("draw"),),
                condition="gained_life",
                payment=Payment("mana", 2, "2"),
            ),
        ),
        (
            "Whenever this creature attacks, you may discard a card. If you do, draw a card.",
            Mechanic("attack", (Effect("draw"),), payment=Payment("discard")),
        ),
        (
            "Whenever this creature deals combat damage to a player, you may draw a card. If you do, discard a card.",
            Mechanic("combat_hit", (Effect("draw"), Effect("discard")), optional=True),
        ),
        (
            "Discard a card: Draw a card. Activate only as a sorcery and only once each turn.",
            Mechanic(
                "activated",
                (Effect("draw"),),
                Activation(discard=True),
                once_per_turn=True,
                sorcery_only=True,
            ),
        ),
        (
            "{B}, Pay 2 life: Draw a card.",
            Mechanic("activated", (Effect("draw"),), Activation("{B}", life=2)),
        ),
        (
            "At the beginning of each player's draw step, if this artifact is untapped, that player draws an additional card.",
            Mechanic(
                "each_draw_step",
                (Effect("draw_additional", 1, "active_player"),),
                condition="untapped",
            ),
        ),
        (
            "Draw a card at the beginning of the next turn's upkeep.",
            Mechanic("spell", (Effect("draw_next_upkeep"),)),
        ),
    ],
)
def test_extended_draw(line, item):
    spell = item.event == "spell"
    assert parse_draw(line, spell=spell, legacy=True) is None
    assert parse_draw(line, spell=spell) == item
    assert item.render() == line
    assert next(draw_lines(line, spell=spell))["mechanic"] == item.record()


@pytest.mark.parametrize(
    "line",
    [
        "When this creature enters, you may pay {1}. Draw a card.",
        "When this creature enters, you may discard a card. If you do, you may draw a card.",
        "Whenever this creature attacks, you may pay {X}. If you do, draw X cards.",
        "{T}: Draw a card. Activate only if you control a Forest.",
        "When this creature enters, draw a card. Activate only as a sorcery.",
        "At the beginning of your draw step, that player draws an additional card.",
        "{1}: The next time you would draw a card this turn, gain 2 life instead.",
        "Whenever an opponent draws a card, you gain 1 life.",
    ],
)
def test_incomplete_or_non_draw_stays_unresolved(line):
    assert parse_draw(line) is None
    assert next(draw_lines(line)) == {
        "line": 1,
        "text": line,
        "status": "unresolved",
        "mechanic": None,
    }


def test_activation_and_resolution_costs_cannot_be_interchanged():
    for extra in (
        {"payment": Payment("life", 2)},
        {"payment": Payment("mana", 2, "1")},
    ):
        with pytest.raises(ValueError):
            Mechanic(
                "activated", (Effect("draw"),), Activation(tap=True), **extra
            ).render()
    with pytest.raises(ValueError):
        Mechanic("attack", (Effect("draw"),), sorcery_only=True).render()
    assert parse_draw(
        "Whenever this creature attacks, you may pay 2 life. If you do, draw a card."
    ).payment == Payment("life", 2)
    assert (
        parse_draw(
            "When this artifact is put into a graveyard from the battlefield, draw a card."
        ).frequency
        == "single"
    )
    assert (
        parse_draw("Whenever this creature enters or attacks, draw a card.").frequency
        == "repeatable"
    )


def test_review_split_is_wording_based_and_sampling_blind_to_output():
    assert audit.wording("  It's MY card ") == audit.wording("it’s my card")
    data = json.loads(audit.REVIEW.read_text())
    split_keys = []
    for split, labels in data.items():
        keys = {r["key"] for r in labels}
        assert len(keys) == 48
        assert all((int(k[:8], 16) % 5 == 0) == (split == "validation") for k in keys)
        split_keys.append(keys)
        rows = []
        for i, r in enumerate(labels):
            group, old = audit.STRATA[i // 8]
            rows.append(dict(r, split=split, old=old, group=group, frequency=None))
        # Additional copies and different predictions must not affect selection.
        pool = list(reversed(rows)) + [dict(rows[0], code="ZZZ", frequency="single")]
        assert audit.sample(pool, split) == rows
        audit.reviewed(rows, labels)
        with pytest.raises(ValueError, match="align"):
            audit.reviewed(rows, labels[::-1])
    assert not split_keys[0] & split_keys[1]


def test_published_denominators_and_prior_results_reconcile():
    report = json.loads(audit.AUDIT.read_text())
    prior = json.loads(audit.SUMMARY.read_text())
    assert prior["source"] == report["source"]
    for k, v in prior["groups"].items():
        current = report["all"]["contexts"][k]
        assert current["total"] == v["mentions"]
        assert current["before"] == v.get("matched", 0)
        for metric, n in current.items():
            assert n == sum(report[s]["contexts"][k][metric] for s in audit.SPLITS)
    for part in ("all", *audit.SPLITS):
        d = report[part]
        if part != "all":
            assert sum(x["reviewed"] for x in d["review"].values()) == 48
        rep = d["contexts"]["repeatable"]
        assert d["initial_gaps"]["total"] == rep["total"] - rep["before"]
        assert d["initial_gaps"]["excluded"] == rep["excluded"]
        for axis in (*d["repeatable_by"].values(), d["event_family"]):
            for metric, n in rep.items():
                assert sum(group[metric] for group in axis.values()) == n
        for printing, axes in d["repeatable_by_printing"].items():
            for axis in axes.values():
                assert (
                    sum(v["after"] for v in axis.values())
                    == d["repeatable_by"]["printing"][printing]["after"]
                )
