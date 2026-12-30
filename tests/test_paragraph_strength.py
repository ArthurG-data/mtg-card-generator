"""Unit tests for strength-bounded listed-effect draws and exact color_power_v2 pricing."""

import numpy as np
import pytest

from models.mana_layers import COLOR_POWER, SUPPORT, forecast
from scripts import audit_listed_effects as listed_audit
from scripts import audit_listed_sound as sound_audit
from scripts import audit_paragraph_strength as strength_audit
from scripts.listed_effects import Listed, composed
from scripts.paragraph_bank import Paragraph, does, printed_case
from scripts.paragraph_strength import (
    NEUTRAL_BODY,
    BoundedListed,
    PriceModel,
    mv_bounds,
)


def _para(kind, text, mv, group="SET", color="G"):
    pairs, unread = does(text)
    assert not unread
    return Paragraph(kind, pairs, text, group, color, False, False, mv)


def test_printed_case_opt_in_cost_words():
    raw = "{1}, sacrifice another creature: put a +1/+1 counter on this creature."
    assert (
        printed_case(raw)
        == "{1}, sacrifice another creature: Put a +1/+1 counter on this creature."
    )
    assert (
        printed_case(raw, costs=True)
        == "{1}, Sacrifice another creature: Put a +1/+1 counter on this creature."
    )
    # Commas in the effect clause (after ": ") are not capitalised.
    raw2 = "{T}, tap an untapped creature you control: draw a card, then discard a card."
    assert (
        printed_case(raw2, costs=True)
        == "{T}, Tap an untapped creature you control: Draw a card, then discard a card."
    )


def test_composed_lead_mv_opt_in():
    # A lead printed only at MV 4 joined with a clause printed at MV 1.
    lead_a = _para(
        "event",
        "Whenever you cast a noncreature spell, draw a card.",
        mv=4,
        group="S1",
        color="U",
    )
    lead_b = _para(
        "event",
        "Whenever you cast a noncreature spell, draw a card.",
        mv=5,
        group="S2",
        color="U",
    )
    lead_c = _para(
        "event",
        "Whenever you cast a noncreature spell, scry 1.",
        mv=4,
        group="S3",
        color="U",
    )
    clause = _para(
        "event",
        "Whenever this creature attacks, you gain 2 life.",
        mv=1,
        group="S4",
        color="W",
    )
    # Print also has (event, gain life) in >= 2 sets so composed keeps it.
    known_1 = _para(
        "event",
        "Whenever another creature you control enters, you gain 1 life.",
        mv=2,
        group="S1",
        color="W",
    )
    known_2 = _para(
        "event",
        "Whenever another creature you control enters, you gain 1 life.",
        mv=2,
        group="S2",
        color="W",
    )
    found = [lead_a, lead_b, lead_c, clause, known_1, known_2]
    old = composed([lead_a, lead_b, lead_c], [clause], found, strict=True)
    new = composed(
        [lead_a, lead_b, lead_c], [clause], found, strict=True, lead_mv=True
    )
    assert len(old) == len(new) > 0
    assert all(p.mv == 1 for p in old)
    assert all(p.mv == 4 for p in new)


def test_price_model_matches_exact_color_power_v2():
    scorer = PriceModel()
    # Pick representative rows from all three stages (0=vanilla, 1=keyword, 2=other).
    queries = []
    for stage in (0, 1, 2):
        queries.extend([r for r in scorer.train if r["stage"] == stage][-5:])
    exact_probs = forecast(COLOR_POWER, scorer.train, queries)[-1]
    fast_probs = scorer.probabilities(queries)
    assert np.max(np.abs(exact_probs - fast_probs)) < 1e-13
    assert np.max(np.abs(exact_probs @ SUPPORT - scorer.expected_mvs(queries))) < 1e-12


def test_rebuild_fast_matches_exact_rebuild():
    from generation.color_budget import ColorBudget
    from scripts import audit_color_generation as audit
    from scripts import audit_effect_weights as single
    from scripts.audit_set_mechanics import rebuild

    frame, draw_seed = next(iter(single.drafts(range(481, 482))))
    budget = ColorBudget(audit.YEAR)
    scorer = PriceModel(audit.YEAR)
    exact_variants = {"base": frame.copy()}
    fast_variants = {"base": frame.copy()}
    exact_fb = rebuild(budget, draw_seed, exact_variants, {}, {})
    fast_fb = strength_audit.rebuild_fast(
        budget, scorer, draw_seed, fast_variants, {}, {}
    )
    assert exact_fb == fast_fb
    assert exact_variants["base"].equals(fast_variants["base"])


def test_bounded_listed_unbounded_matches_listed_exactly():
    p1 = _para(
        "entry",
        "When this creature enters, draw a card.",
        mv=4,
        group="S1",
        color="U",
    )
    p2 = _para(
        "activation",
        "{2}{U}, {T}: Draw a card.",
        mv=2,
        group="S2",
        color="U",
    )
    base = Listed([p1, p2], [p1, p2], back_off=True)
    bounded = BoundedListed(
        [p1, p2], [p1, p2], back_off=True, mv_mode=None, price_tol=None
    )
    card = {
        "mana_cost": "{U}",
        "colors": ["U"],
        "keywords": [],
        "type_line": "Creature — Merfolk",
        "rarity_name": "common",
        "oracle_text": "When this creature enters, draw a card.",
        "abilities": ["etb_draw", "draw"],
    }
    for k in range(25):
        out_base = base.rewrite(card, dict(card), f"{k}:0")
        out_bounded = bounded.rewrite(card, dict(card), f"{k}:0")
        assert out_base == out_bounded
    assert base.status == bounded.status


def test_bounded_listed_enforces_mv_and_price_bounds():
    scorer = PriceModel()
    expensive = _para(
        "entry",
        "When this creature enters, it deals 2 damage to any target.",
        mv=4,
        group="S1",
        color="R",
    )
    cheap = _para(
        "entry",
        "When this creature enters, you gain 1 life.",
        mv=1,
        group="S2",
        color="W",
    )
    card_r1 = {
        "mana_cost": "{R}",
        "colors": ["R"],
        "keywords": [],
        "type_line": "Creature — Goblin",
        "rarity_name": "common",
        "oracle_text": "When this creature enters, this creature deals 2 damage to target creature an opponent controls.",
        "abilities": ["removal"],
    }
    # Under ceil1, MV-4 paragraph cannot be written on an MV-1 card.
    ceil_draw = BoundedListed(
        [expensive], [expensive], back_off=True, mv_mode="ceil1", price_tol=None
    )
    out = ceil_draw.rewrite(card_r1, dict(card_r1), "761:0")
    assert out["oracle_text"] == card_r1["oracle_text"]
    assert not ceil_draw.rewrites

    # Under price_tol=0.75, a 1-drop ETB 2 damage (E[1/1] > 2.0) is also rejected.
    price_draw = BoundedListed(
        [expensive],
        [expensive],
        back_off=True,
        mv_mode=None,
        price_tol=0.75,
        scorer=scorer,
    )
    out2 = price_draw.rewrite(card_r1, dict(card_r1), "761:0")
    assert out2["oracle_text"] == card_r1["oracle_text"]
    assert not price_draw.rewrites

    # Under ceil1, a cheap MV-1 paragraph IS allowed on an MV-5 card, whereas `near` blocks it.
    card_w5 = {
        "mana_cost": "{4}{W}",
        "colors": ["W"],
        "keywords": [],
        "type_line": "Creature — Angel",
        "rarity_name": "common",
        "oracle_text": "When this creature enters, you gain 3 life.",
        "abilities": ["lifegain"],
    }
    near_draw = BoundedListed([cheap], [cheap], back_off=True, mv_mode="near")
    ceil_w5 = BoundedListed(
        [cheap], [cheap], back_off=True, mv_mode="ceil1", price_tol=0.75, scorer=scorer
    )
    assert near_draw.rewrite(card_w5, dict(card_w5), "761:1")["oracle_text"] == card_w5["oracle_text"]
    assert ceil_w5.rewrite(card_w5, dict(card_w5), "761:1")["oracle_text"] == cheap.text
    assert len(ceil_w5.rewrites) == 1
    assert ceil_w5.rewrites[0]["overshoot_11"] <= 0.75

    bounds = mv_bounds([expensive, cheap], [])
    assert bounds[expensive.text.lower()] == (4, 4)
    assert bounds[cheap.text.lower()] == (1, 1)


def test_strength_audit_seeds_are_fresh_and_disjoint():
    used_before = set()
    for rng in (
        *listed_audit.SETS.values(),
        *listed_audit.AGAIN.values(),
        *sound_audit.SETS.values(),
        *sound_audit.FIT.values(),
    ):
        used_before.update(rng)
    first_set = set(strength_audit.SETS["first"])
    second_set = set(strength_audit.SETS["second"])
    assert len(first_set) == 40
    assert len(second_set) == 40
    assert first_set.isdisjoint(second_set)
    assert first_set.isdisjoint(used_before)
    assert second_set.isdisjoint(used_before)
    assert min(first_set) == 761
    assert max(second_set) == 840


def test_bounded_listed_requires_scorer_for_price_tol():
    with pytest.raises(ValueError):
        BoundedListed([], [], price_tol=0.75, scorer=None)
    with pytest.raises(ValueError):
        BoundedListed([], [], mv_mode="bogus")


def test_build_capped_matches_wider_bank_structure():
    # Build synthetic cards across pre-WINDOW (2015) and WINDOW (2020-2022) sets
    # including a non-listed static/activation/event paragraph and a listed paragraph.
    cards = []
    for i, code in enumerate(("S1", "S2", "S3")):
        year = 2020 + i
        cards.append(
            {
                "set": code,
                "year": year,
                "host": "Creature",
                "mv": 2,
                "pips": "G",
                "rarity": "common",
                "text": "{1}, sacrifice another creature: This creature gets +2/+2 until end of turn.",
                "keywords": [],
            }
        )
        cards.append(
            {
                "set": code,
                "year": year,
                "host": "Creature",
                "mv": 3,
                "pips": "U",
                "rarity": "common",
                "text": "When this creature enters, draw a card.",
                "keywords": [],
            }
        )
    # Include a pre-WINDOW card (2014) to verify train is filtered to >= WINDOW.
    cards.append(
        {
            "set": "OLD",
            "year": 2014,
            "host": "Creature",
            "mv": 2,
            "pips": "W",
            "rarity": "common",
            "text": "When this creature enters, tap target creature an opponent controls.",
            "keywords": [],
        }
    )
    wide, lost_w = listed_audit.build(cards, set(), strict=True, tokens=True)
    capped, lost_c = strength_audit.build_capped(cards, set())
    assert lost_w == lost_c
    for i in range(1, 7):
        assert len(wide[i]) == len(capped[i])
    assert [p.text.lower() for p in wide[3]] == [p.text.lower() for p in capped[3]]
    assert [p.text.lower() for p in wide[5]] == [p.text.lower() for p in capped[5]]
    assert any("Sacrifice another creature:" in p.text for p in capped[3])
    assert not any("Sacrifice another creature:" in p.text for p in wide[3])

