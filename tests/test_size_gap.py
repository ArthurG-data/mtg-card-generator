import json
from pathlib import Path

import pytest

from models.budget_curve import vanillas
from models.creature_size import CURRENT, FIRST, LATER, Sizes, forecast
from scripts.audit_gap import average, misses, squared, twins
from scripts.audit_size import RESERVED, load

ROOT = Path(__file__).resolve().parents[1]
DESIGNS = json.loads((ROOT / "data/vanilla_budget_v1.json").read_bytes())
STUDY = json.loads((ROOT / "data/size_gap_v1.json").read_bytes())
REUSED = json.loads((ROOT / "data/size_gap_reused_v1.json").read_bytes())
CREATURES = load()[1]


def creature(year, mv, pt):
    return {
        "set": f"S{year}",
        "name": f"{year} {mv}",
        "year": year,
        "mv": mv,
        "pips": "G",
        "uncommon": False,
        "words": 0,
        "abilities": [],
        "pt": pt,
        "power": pt // 2,
    }


def growing(setting):
    """Six-drops gain a point every four years. One-drops never change."""
    return Sizes(
        [
            creature(year, mv, 2 * mv + (year - 2000) * (mv - 1) / 20)
            for year in range(2000, 2020)
            for mv in range(1, 7)
            for _ in range(3)
        ],
        setting,
    )


def test_expensive_creatures_may_grow_faster():
    def gap(setting, mv):
        sizes = growing(setting)
        gaps = misses(sizes, 2015, 2020)
        ids = [i for i in gaps if sizes.creatures[i]["mv"] == mv]
        return average(gaps)(ids)

    for mv in (1, 6):
        assert abs(gap(CURRENT, mv)) < abs(gap(FIRST, mv)) / 2


def test_first_version_ignores_the_later_terms():
    sizes = Sizes(CREATURES, FIRST)
    coef = sizes.fit(2026, 5, 1)
    assert not coef[sizes.start - LATER : sizes.start].any()
    assert Sizes(CREATURES).fit(2026, 5, 1)[sizes.start - LATER : sizes.start].all()


def test_an_old_vanilla_is_updated_before_it_counts():
    slot = {
        "mv": 6,
        "pips": "G",
        "rarity": "common",
        "family": "expansion",
        "frame": "Creature",
    }
    old = {**slot, "source": "OLD Giant", "year": 2004, "pt": [6, 7], "kind": "vanilla"}
    sizes = growing(CURRENT)
    alone, pulled = (
        forecast(sizes, cards, slot, 2020, {**CURRENT, "matches": 0})["mean"]
        for cards in ([], [old])
    )
    # The printed 13 has grown towards the forecast instead of dragging it down.
    assert 13.5 < pulled <= alone + 0.5
    first = {**FIRST, "matches": 0}
    assert forecast(growing(FIRST), [old], slot, 2020, first)["mean"] == 13


def test_later_cards_never_change_an_earlier_forecast():
    slot = {
        "mv": 2,
        "pips": "G",
        "rarity": "common",
        "family": "expansion",
        "frame": "Creature",
    }
    known = Sizes([r for r in CREATURES if r["year"] < 2022])
    plain = vanillas(DESIGNS)
    assert forecast(Sizes(CREATURES), plain, slot, 2022, CURRENT) == forecast(
        known, plain, slot, 2022, CURRENT
    )


def test_twins_measure_only_the_spread_between_equal_cards():
    cards = [creature(2010, 2, 4), creature(2011, 2, 6), creature(2019, 2, 9)]
    found = twins(cards, {"current": {0: 0.0, 1: 0.0, 2: 0.0}})
    assert (found["cards"], found["pairs"]) == (2, 1)
    assert found["floor"] == pytest.approx(2**0.5)


def test_study_replays_from_the_bundled_rows():
    assert STUDY["settings"] == {"first": FIRST, "current": CURRENT}
    assert STUDY["tuning"]["chosen"] == CURRENT
    saved = STUDY["periods"]["2020_onward"]
    gaps = {
        k: misses(Sizes(CREATURES, v), 2020, 2026) for k, v in STUDY["settings"].items()
    }
    weight = Sizes(CREATURES).weight
    ids = sorted(gaps["current"])
    removed = 1 - squared(gaps["current"], weight)(ids) / squared(
        gaps["first"], weight
    )(ids)
    assert removed == pytest.approx(saved["error_removed"]["value"])
    dear = [i for i in ids if CREATURES[i]["mv"] >= 5]
    for k, found in gaps.items():
        assert average(found)(dear) == pytest.approx(
            saved["by_mana"]["5+"][k]["value"]
        )


def test_reused_sets_are_the_ones_already_opened():
    assert REUSED["sets"] == list(RESERVED)
    assert REUSED["settings"] == STUDY["settings"]
    assert not set(RESERVED) & {r["set"] for r in CREATURES}
