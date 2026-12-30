"""Unit tests for strength-bounded Mix draws and on-color listed-fallback rescue."""

from pathlib import Path

import pytest

from scripts import audit_creature_strength as cs_audit
from scripts import audit_paragraph_strength as ps_audit
from scripts.creature_strength import BoundedMix, BoundedOwn
from scripts.own_triggers import Own
from scripts.paragraph_bank import Paragraph, does
from scripts.paragraph_strength import BoundedListed, PriceModel
from scripts.trigger_mix import TIMINGS, Mix


def _para(kind, text, mv, group="SET", color="G"):
    pairs, unread = does(text)
    assert not unread
    return Paragraph(kind, pairs, text, group, color, False, False, mv)


def test_bounded_own_unbounded_matches_own_exactly():
    p1 = _para("entry", "When this creature enters, scry 1.", mv=2, group="S1", color="U")
    p2 = _para(
        "entry", "When this creature enters, mill two cards.", mv=4, group="S2", color="U"
    )
    p3 = _para(
        "event",
        "Whenever this creature attacks, it gets +1/+0 until end of turn.",
        mv=2,
        group="S1",
        color="R",
    )
    p4 = _para(
        "other",
        "Other creatures you control have trample.",
        mv=2,
        group="S1",
        color="G",
    )
    p5 = _para(
        "other",
        "This creature attacks or blocks each combat if able.",
        mv=2,
        group="S2",
        color="G",
    )
    found = [p1, p2, p3, p4, p5]
    base = Own(found, found, TIMINGS)
    bounded = BoundedOwn(found, found, TIMINGS, mv_ceil=False, price_tol=None)
    card = {
        "mana_cost": "{1}{G}",
        "colors": ["G"],
        "keywords": [],
        "type_line": "Creature — Elf",
        "rarity_name": "common",
        "oracle_text": "When this creature enters, scry 1.",
        "abilities": ["self_etb"],
    }
    for k in range(25):
        for at in ("enters", "attacks", "always"):
            assert base.pick(card, at, f"{k}:{at}") == bounded.pick(
                card, at, f"{k}:{at}"
            )
    assert base.status == bounded.status


def test_bounded_own_enforces_mv_and_price_bounds():
    scorer = PriceModel()
    high_mv = _para(
        "entry",
        "When this creature enters, scry 1.",
        mv=5,
        group="S1",
        color="U",
    )
    expensive = _para(
        "other",
        "Other creatures you control have trample.",
        mv=2,
        group="S1",
        color="G",
    )
    cheap = _para(
        "other",
        "This creature must be blocked if able.",
        mv=2,
        group="S2",
        color="G",
    )
    card_g2 = {
        "mana_cost": "{G}{U}",
        "colors": ["G", "U"],
        "keywords": ["Reach", "Vigilance"],
        "type_line": "Creature — Spider",
        "rarity_name": "uncommon",
        "oracle_text": "Reach, vigilance\nOther creatures you control have trample.",
        "abilities": [],
    }
    # MV ceiling blocks an MV-5 paragraph on an MV-2 creature.
    mv_draw = BoundedOwn([high_mv], [high_mv], TIMINGS, mv_ceil=True, price_tol=None)
    assert mv_draw.pick_with_context(
        card_g2,
        lambda t: f"Reach, vigilance\n{t}",
        "enters",
        "841:0",
    ) is None

    # Price bound rejects the overpriced lord and picks the affordable static ability.
    price_draw = BoundedOwn(
        [expensive, cheap],
        [expensive, cheap],
        TIMINGS,
        mv_ceil=True,
        price_tol=0.75,
        scorer=scorer,
    )
    assert (
        scorer.score(card_g2, "Reach, vigilance\nOther creatures you control have trample.")
        - 2
        > 0.75
    )
    for k in range(10):
        picked = price_draw.pick_with_context(
            card_g2,
            lambda t: f"Reach, vigilance\n{t}",
            "always",
            f"{k}:0",
        )
        assert picked == cheap.text


def test_bounded_own_requires_scorer_for_price_tol():
    with pytest.raises(ValueError, match="scorer"):
        BoundedOwn([], [], price_tol=0.75, scorer=None)


def test_bounded_listed_rescue_validation_and_on_color_only():
    scorer = PriceModel()
    with pytest.raises(ValueError, match="rescue_over"):
        BoundedListed([], [], rescue_over=0.75, price_tol=None, scorer=scorer)
    with pytest.raises(ValueError, match="scorer"):
        BoundedListed([], [], rescue_over=0.75, price_tol=0.75, scorer=None)

    # Expensive red ETB removal, affordable blue debuff (off-color), affordable red sac-ping (on-color).
    red_etb = _para(
        "entry",
        "When this creature enters, it deals 2 damage to any target.",
        mv=4,
        group="S1",
        color="R",
    )
    blue_debuff = _para(
        "entry",
        "When this creature enters, target creature an opponent controls gets -2/-0 until end of turn.",
        mv=1,
        group="S2",
        color="U",
    )
    red_sac = _para(
        "activation",
        "{T}, Sacrifice this creature: It deals 1 damage to any target.",
        mv=1,
        group="S3",
        color="R",
    )
    overpriced_red = {
        "mana_cost": "{R}",
        "colors": ["R"],
        "keywords": [],
        "type_line": "Creature — Goblin",
        "rarity_name": "common",
        "oracle_text": "When this creature enters, this creature deals 2 damage to target creature an opponent controls.",
        "abilities": ["removal"],
    }
    affordable_red = {
        "mana_cost": "{R}",
        "colors": ["R"],
        "keywords": [],
        "type_line": "Creature — Goblin",
        "rarity_name": "common",
        "oracle_text": "{T}, Sacrifice this creature: It deals 1 damage to target creature an opponent controls.",
        "abilities": ["removal"],
    }
    assert scorer.score(overpriced_red, overpriced_red["oracle_text"]) - 1 > 0.75
    assert scorer.score(affordable_red, affordable_red["oracle_text"]) - 1 <= 0.75

    # Force normal draw to pick red_etb (MV 4, overpriced) so rescue is triggered.
    # When only an off-color affordable paragraph exists, rescue must NOT borrow it.
    off_only = BoundedListed(
        [red_etb],
        [red_etb, blue_debuff],
        back_off=True,
        mv_mode="ceil1",
        price_tol=0.75,
        scorer=scorer,
        rescue_over=0.75,
    )
    out_off = off_only.rewrite(overpriced_red, dict(overpriced_red), "841:0")
    assert out_off["oracle_text"] == overpriced_red["oracle_text"]
    assert not off_only.rescues

    # When an own-color affordable paragraph exists alongside an off-color one,
    # rescue must pick ONLY the own-color paragraph.
    with_red = BoundedListed(
        [red_etb],
        [red_etb, blue_debuff, red_sac],
        back_off=True,
        mv_mode="ceil1",
        price_tol=0.75,
        scorer=scorer,
        rescue_over=0.75,
    )
    for k in range(10):
        out = with_red.rewrite(overpriced_red, dict(overpriced_red), f"{k}:0")
        assert out["oracle_text"] == red_sac.text
    assert len(with_red.rescues) == 10

    # Already-affordable card must NEVER trigger rescue when `found` is unavailable.
    only_high = BoundedListed(
        [red_etb],
        [red_etb, red_sac],
        back_off=True,
        mv_mode="ceil1",
        price_tol=0.75,
        scorer=scorer,
        rescue_over=0.75,
    )
    out_ok = only_high.rewrite(affordable_red, dict(affordable_red), "841:0")
    assert out_ok["oracle_text"] == affordable_red["oracle_text"]
    assert not only_high.rescues
    out_bad = only_high.rewrite(overpriced_red, dict(overpriced_red), "841:1")
    assert out_bad["oracle_text"] == red_sac.text
    assert len(only_high.rescues) == 1


def test_audit_creature_strength_seed_ranges_are_fresh_and_disjoint():
    prior_max = max(max(s) for s in ps_audit.SETS.values())
    assert prior_max == 840
    first_seeds = set(cs_audit.SETS["first"])
    second_seeds = set(cs_audit.SETS["second"])
    fit_seeds = set(cs_audit.FIT["fit"])
    assert len(first_seeds) == 40
    assert len(second_seeds) == 40
    assert min(first_seeds) == 841
    assert min(second_seeds) == 881
    assert first_seeds.isdisjoint(second_seeds)
    assert first_seeds.isdisjoint(fit_seeds)
    assert second_seeds.isdisjoint(fit_seeds)
    assert min(first_seeds) > prior_max
