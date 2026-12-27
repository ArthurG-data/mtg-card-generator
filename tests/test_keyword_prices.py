import json
from pathlib import Path

import pytest

from generation.budget_builder import BudgetBuilder
from models.creature_size import (
    ABILITIES,
    CURRENT,
    SECOND,
    Sizes,
    pair_price,
    quote,
    read_text,
    text_price,
)
from scripts.audit_gap import misses, squared
from scripts.audit_keywords import KEYWORDS, own_price, shape
from scripts.audit_size import load

ROOT = Path(__file__).resolve().parents[1]
STUDY = json.loads((ROOT / "data/keyword_prices_v1.json").read_bytes())
TABLE = json.loads((ROOT / "data/keywords_v1.json").read_bytes())
CREATURES = load()[1]
SLOT = {"mv": 3, "pips": "U", "rarity": "common"}


def printed(year, mv, pt, abilities=(), mixed=()):
    return {
        "set": f"S{year}",
        "name": f"{year} {mv} {abilities}",
        "year": year,
        "mv": mv,
        "pips": "U",
        "uncommon": False,
        "words": 0,
        "abilities": list(abilities),
        "pt": pt,
        "power": pt // 2,
        "mixed": list(mixed),
    }


def invented(setting):
    """Flying costs half a point per mana. Vigilance always costs one."""
    rows = []
    for year in range(2000, 2020):
        for mv in range(1, 7):
            rows += [printed(year, mv, 2 * mv + 1)] * 3
            rows += [printed(year, mv, 1.5 * mv + 1, ["flying"])] * 3
            rows += [printed(year, mv, 2 * mv, ["vigilance"])] * 3
    return Sizes(rows, setting)


def test_a_price_can_grow_with_mana():
    sizes = invented(CURRENT)
    coef = sizes.fit(2020, 7, 1)

    def growth(ability):
        low, high = (own_price(sizes, coef, ability, mv) for mv in (1, 6))
        return (high - low) / 5

    assert growth("flying") - growth("vigilance") == pytest.approx(0.5, abs=0.05)
    old = invented(SECOND)
    flat = old.fit(2020, 7, 1)
    assert own_price(old, flat, "flying", 1) == own_price(old, flat, "flying", 6)


@pytest.mark.parametrize(
    ("text", "abilities"),
    [
        ("Flying, ward {1}", ["flying"]),
        ("Flying, protection from red", ["flying"]),
        ("Trample; banding", ["trample"]),
        ("Flying, vigilance", ["flying", "vigilance"]),
        ("Search your library for a card with deathtouch, hexproof, reach.", []),
        ("{1}{G}: Another creature gains reach, trample", []),
    ],
)
def test_keywords_on_a_shared_line_are_found(text, abilities):
    assert read_text(text)[0] == abilities


def test_older_versions_do_not_see_shared_lines():
    assert read_text("Flying, ward {1}", mixed=False) == ([], 3)
    rows = [printed(2010, 3, 5, mixed=["flying"])] * 2
    assert Sizes(rows, SECOND).creatures[0]["abilities"] == []
    assert Sizes(rows, CURRENT).creatures[0]["abilities"] == ["flying"]


def test_a_drawback_never_costs_anything():
    sizes = Sizes(CREATURES)
    coef = sizes.fit(2026, CURRENT["half_life"], CURRENT["shrink"])
    for mv in range(1, 9):
        slot = {**SLOT, "mv": mv}
        assert quote(sizes, slot, 2026, "defender", CURRENT)[0]["mean"] <= 0
        assert text_price(coef, slot, 2026, ["defender"], 0)["abilities"] <= 0
        assert pair_price(coef, slot, 2026, "defender+reach")["alone"]["defender"] <= 0


def test_the_builder_charges_more_for_flying_on_expensive_creatures():
    builder = BudgetBuilder()

    def price(cost):
        card = {
            "mana_cost": cost,
            "oracle_text": "Flying, ward {1}",
            "rarity_name": "common",
            "abilities": [],
        }
        result = builder.build(card, "seed")
        assert result["abilities"] == ["flying"]
        return result["prices"]["abilities"]

    assert price("{U}") < price("{2}{U}") < price("{4}{U}")


@pytest.mark.parametrize(
    ("keyword", "text", "kind"),
    [
        ("flying", "flying, trample", "plain"),
        ("toxic", "flying, toxic 2", "level"),
        ("ward", "ward {2}", "cost"),
        ("ward", "ward—discard a card.", "cost"),
        ("landfall", "landfall — whenever a land enters, draw a card.", "ability word"),
        ("scry", "when this creature enters, scry 2.", "sentence"),
    ],
)
def test_keywords_are_sorted_by_how_they_are_printed(keyword, text, kind):
    assert shape(keyword, text) == kind


def test_the_keyword_table_agrees_with_the_text():
    assert TABLE["creatures"] == len(CREATURES)
    assert TABLE["same_as_catalogue"] >= TABLE["creatures"] - 1
    priced = TABLE["priced_keywords"]
    assert priced["in_table"] - priced["read"] == len(priced["differ"]) == 6
    assert all(TABLE["keywords"][k]["kind"] == "plain" for k in KEYWORDS)


def test_study_replays_from_the_bundled_rows():
    assert STUDY["settings"] == {"flat": SECOND, "by_mana": CURRENT}
    assert STUDY["chosen"] == CURRENT
    sizes = {k: Sizes(CREATURES, v) for k, v in STUDY["settings"].items()}
    saved = STUDY["periods"]["2020_onward"]["all"]
    for k, s in sizes.items():
        gaps = misses(s, 2020, 2026)
        assert squared(gaps, sizes["flat"].weight)(sorted(gaps)) == pytest.approx(
            saved["error"][k]
        )
    for period in STUDY["periods"].values():
        assert period["with_keyword"]["error_removed"]["range_90"][0] > 0
    assert set(STUDY["curves"]) == set(ABILITIES) - {"draw"}
    assert STUDY["curves"]["flying"]["per_mana_range_90"][0] > 0
    assert STUDY["generated"]["same_cards"]
