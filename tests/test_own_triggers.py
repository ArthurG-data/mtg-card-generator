import json
from collections import Counter
from pathlib import Path

import pytest

from scripts import audit_own_triggers as audit
from scripts import own_triggers as own
from scripts import paragraph_bank as bank
from scripts.creature_ability_counts import describe
from scripts.own_triggers_figures import figures

ROOT = Path(__file__).resolve().parents[1]
ENTERS = "when this creature enters, target creature can't block this turn."
MILL = "when this creature enters, target player mills two cards."
ATTACKS = "whenever this creature attacks, it gets +2/+0 until end of turn."
DIES = "when this creature dies, target player mills two cards."
SPELL = "whenever you cast a noncreature spell, untap this creature."
COST = "{1}{r}: this creature gets +1/+0 until end of turn."
STATIC = "this creature can't block."
PING = "When this creature enters, this creature deals 1 damage to each opponent."


def printed(text, group="AAA", color="R", mv=2):
    return {
        "text": text,
        "set": group,
        "color": color,
        "rarity": "common",
        "mv": mv,
        "desc": describe(text),
    }


def collected(rows):
    """Paragraphs as the audit collects and writes them."""
    found = list(bank.collect(rows, own.COLLECTED))
    return found, [p._replace(text=bank.printed_case(p.text)) for p in found]


def made(rows):
    return own.Own(*collected(rows))


def slot(text="", cost="{2}{R}", colors=("R",), keywords=(), abilities=()):
    return {
        "oracle_text": text,
        "mana_cost": cost,
        "colors": list(colors),
        "keywords": list(keywords),
        "abilities": list(abilities),
    }


@pytest.fixture(scope="module")
def saved():
    return json.loads((ROOT / "data/own_triggers_v1.json").read_bytes())


def test_role_names_the_trigger_a_paragraph_can_replace():
    found, _ = collected(
        [printed(t) for t in (ENTERS, ATTACKS, DIES, SPELL, COST, STATIC)]
    )

    assert [own.role(p) for p in found] == [
        "enters",
        "attacks",
        "dies",
        "event",
        "activated",
        None,
    ]


def test_role_needs_one_timing():
    paragraph = bank.Paragraph(
        "event",
        (("attacks", "pump itself"), ("dies", "mill")),
        "x",
        "AAA",
        "R",
        False,
        False,
    )

    assert own.role(paragraph) is None
    assert own.role(paragraph._replace(does=())) is None


def test_written_lists_every_trigger_of_an_unchanged_creature():
    card = slot(PING + "\nWhenever this creature attacks, each opponent loses 1 life.")
    card["abilities"] = ["attack", "self_etb"]

    assert own.written(card, describe(card["oracle_text"]).state) == [
        "self_etb",
        "attack",
    ]


def test_written_follows_the_count_pilot_when_it_rebuilds():
    card = slot("Whenever this creature attacks, each opponent loses 1 life.")
    card["abilities"] = ["attack"]

    assert own.written(card, (2, True)) == ["self_etb", "attack"]
    assert own.written(card, (2, False)) == ["attack", None]
    assert own.written(card, (1, True)) == ["self_etb"]
    assert own.written(slot(), (2, False)) == [None, None]
    assert own.written(card, (0, False)) == []


def test_standalone_drops_set_mechanics_and_own_counters():
    texts = [
        ENTERS,
        "when this creature enters, it explores.",
        "when this creature enters, you become the monarch.",
        "when this creature enters, if it was kicked, untap target creature.",
        "when this creature dies, put its counters on target creature you control.",
    ]
    _, kept = collected([printed(t) for t in texts])

    kept, dropped = own.standalone(kept)

    assert [p.text for p in kept] == [bank.printed_case(ENTERS)]
    assert dropped == {"set mechanic": 3, "its own counters": 1}


def test_fixed_matches_the_six_colour_defaults_only():
    stun = "tap target creature an opponent controls and put a stun counter on it."
    boost = "target creature you control gets +2/+2 until end of turn."
    fixed = [
        "When this creature enters, tap target creature an opponent controls.",
        "{2}{U}, {T}: " + stun.capitalize(),
        "Whenever this creature attacks, each opponent loses 2 life.",
        PING,
        "When this creature dies, " + boost,
        "{2}, {T}: Untap another target artifact you control.",
    ]

    assert all(own.FIXED.search(line) for line in fixed)
    assert not own.FIXED.search(bank.printed_case(ENTERS))
    assert not own.FIXED.search("When this creature enters, draw a card.")


def test_options_fit_the_colours_and_add_a_new_keyword():
    haste = "{g}: this creature gains haste until end of turn."
    source = made([printed(COST), printed(haste, color="G")])

    assert [p.text for p in source.options(slot(), "activated")] == [
        bank.printed_case(COST)
    ]
    assert [
        p.text for p in source.options(slot(cost="{1}{G}", colors=("G",)), "activated")
    ] == [bank.printed_case(haste)]
    assert not source.options(
        slot(cost="{1}{G}", colors=("G",), keywords=("Haste",)), "activated"
    )
    assert not source.options(slot(), "dies")


def test_draw_prefers_a_paragraph_printed_near_the_mana_value():
    source = made([printed(ENTERS, mv=2), printed(MILL, mv=6)])

    cheap = {source.draw(slot(cost="{1}{R}"), "self_etb", f"1:{i}") for i in range(20)}
    dear = {source.draw(slot(cost="{5}{R}"), "self_etb", f"1:{i}") for i in range(20)}

    assert cheap == {bank.printed_case(ENTERS)}
    assert dear == {bank.printed_case(MILL)}
    assert source.status == {"enters: drawn": 40}


def test_draw_counts_each_relaxation():
    source = made([printed(ENTERS, color="G", mv=6)])

    text = source.draw(slot(cost="{1}{R}"), "self_etb", "1:1")

    assert text == bank.printed_case(ENTERS)
    assert source.status == {
        "enters: drawn": 1,
        "enters: no paragraph near the mana value": 1,
        "enters: printed in another colour": 1,
    }


def test_draw_is_repeatable_and_none_when_nothing_fits():
    source = made([printed(ENTERS), printed(MILL)])

    first = [source.draw(slot(), "self_etb", f"1:{i}") for i in range(30)]
    again = [source.draw(slot(), "self_etb", f"1:{i}") for i in range(30)]

    assert first == again
    assert set(first) == {bank.printed_case(ENTERS), bank.printed_case(MILL)}
    assert source.draw(slot(), "dies", "1:1") is None
    assert source.status["dies: no paragraph fits"] == 1


def test_redraw_replaces_own_triggers_and_keeps_the_rest():
    source = made([printed(ENTERS)])
    fill = "This creature can't block."
    card = slot("Haste\n" + PING, keywords=("Haste",), abilities=("self_etb",))
    changed = dict(card, oracle_text="Haste\n" + PING + "\n" + fill)

    result = source.redraw(card, changed, (2, True), "1:1")

    assert result["oracle_text"].splitlines() == [
        "Haste",
        bank.printed_case(ENTERS),
        fill,
    ]
    assert result["abilities"] == ["self_etb"]
    assert source.status["own paragraphs"] == 1
    assert source.status["fixed effects"] == 1


def test_redraw_keeps_the_generators_line_when_nothing_fits():
    source = made([printed(ENTERS)])
    line = "When this creature dies, each opponent loses 1 life."
    card = slot(line, colors=("B",), cost="{1}{B}", abilities=("dies",))

    result = source.redraw(card, card, describe(line).state, "1:1")

    assert result["oracle_text"] == line
    assert source.status["dies: no paragraph fits"] == 1


def test_redraw_leaves_an_unexpected_structure_alone():
    source = made([printed(ENTERS)])
    card = slot(PING + "\n" + PING, abilities=("self_etb",))

    result = source.redraw(card, card, describe(card["oracle_text"]).state, "1:1")

    assert result is card
    assert source.status == {"other structure": 1}


def test_coverage_counts_each_trigger():
    found, kept = collected(
        [printed(ENTERS), printed(ENTERS, "BBB"), printed(MILL), printed(ATTACKS)]
    )

    cover = audit.coverage(found, kept[:2])

    assert set(cover) == set(own.ROLES.values())
    assert cover["enters"]["paragraphs"] == 3
    assert cover["enters"]["kept"] == 2
    assert cover["enters"]["distinct"] == 1
    assert (cover["enters"]["effects"], cover["enters"]["effects_kept"]) == (2, 1)
    assert cover["enters"]["mix_covered"] == pytest.approx(66.7)
    assert cover["enters"]["top"][0]["printed"] == 2
    assert cover["attacks"]["kept"] == 0
    assert cover["dies"]["paragraphs"] == 0


def test_draws_report_each_trigger():
    status = Counter(
        {
            "enters: drawn": 5,
            "enters: no paragraph near the mana value": 2,
            "dies: no paragraph fits": 3,
        }
    )

    found = audit.draws(status)

    assert found["enters"] == {
        "paragraphs": 5,
        "drawn": 5,
        "kept the generator's line": 0,
        "no paragraph near the mana value": 2,
        "printed in another colour": 0,
    }
    assert found["dies"]["paragraphs"] == 3
    assert found["dies"]["kept the generator's line"] == 3


def kind(printed_, old, new, change):
    return {
        "printed": printed_,
        audit.OLD: old,
        f"{audit.OLD}_gap": [old - printed_, old - printed_ - 1, old - printed_ + 1],
        audit.NEW: new,
        f"{audit.NEW}_gap": [new - printed_, new - printed_ - 1, new - printed_ + 1],
        "change": change,
    }


def decided(steady):
    found = {
        "effect: tap enemy": kind(3, 13, 4, [-9, -10, -8]),
        "effect: damage player": kind(7, 13, 8, [-5, -6, -4]),
        "effect: gain keyword": steady,
    }
    repeats = {"change": [-1.0, -1.5, -0.5]}
    return audit.decide(found, repeats, {"valid": True, "read back": True})


def test_decide_passes_when_the_targets_move_and_keywords_hold():
    result = decided(kind(10, 5.5, 6.5, [1, 0.5, 1.5]))

    assert result["useful"]
    assert set(result["targets"]) == set(audit.TARGETS)
    assert result["steady"]["closer"] == 1


def test_decide_fails_when_granting_a_keyword_moves_away():
    result = decided(kind(10, 5.5, 4.5, [-1, -1.5, -0.5]))

    assert not result["criteria"]["granting a keyword did not move away"]
    assert not result["useful"]


def test_decide_tolerates_an_unsettled_move_of_keywords():
    assert decided(kind(10, 5.5, 5.2, [-0.3, -0.8, 0.2]))["useful"]


def test_saved_collection_counts_add_up(saved):
    made_ = saved["own"]

    assert made_["window"] == [bank.WINDOW, 2023]
    assert made_["near"] == own.NEAR
    assert made_["kept"] + sum(made_["dropped"].values()) == made_["collected"]
    assert set(made_["coverage"]) == set(own.ROLES.values())
    assert sum(v["kept"] for v in made_["coverage"].values()) <= made_["kept"]
    for cover in made_["coverage"].values():
        assert cover["effects_kept"] <= cover["effects"]
        assert 0 <= cover["mix_covered"] <= 100
    assert set(made_["draws"]) == set(own.ROLES.values())
    assert (
        sum(v["paragraphs"] for v in made_["draws"].values()) == (made_["paragraphs"])
    )
    assert made_["fixed_effects"] <= made_["paragraphs"]
    for found in made_["draws"].values():
        assert (
            found["drawn"] + found["kept the generator's line"] == (found["paragraphs"])
        )
        assert found["no paragraph near the mana value"] <= found["drawn"]
        assert found["printed in another colour"] <= found["drawn"]


def test_saved_rates_and_decision_follow_the_plan(saved):
    kinds = saved["kinds"]

    assert saved["samples"]["generated"] == {"cards": 3915, "seeds": 40}
    assert saved["samples"]["rewritten"] == saved["bodies"]["creatures"]
    assert saved["listed"] == audit.banked.listed(kinds, audit.PAIR)
    for name, found in kinds.items():
        for method in audit.PAIR:
            estimate, low, high = found[f"{method}_gap"]
            assert estimate == pytest.approx(
                found[method] - found["printed"], abs=2e-3
            ), name
            assert low <= estimate <= high
        estimate, low, high = found["change"]
        assert estimate == pytest.approx(
            found[audit.NEW] - found[audit.OLD], abs=2e-3
        ), name
        assert low <= estimate <= high
    assert saved["unread"] == {audit.OLD: 0, audit.NEW: 0}
    assert saved["decision"] == audit.decide(
        kinds, saved["repeated_text"], {"valid": True, "read back": True}
    )


def test_saved_bank_variant_matches_the_merged_study(saved):
    merged = json.loads((ROOT / "data/paragraph_bank_v1.json").read_bytes())

    assert saved["samples"]["matched"] == merged["samples"]["matched"]
    for name, found in merged["kinds"].items():
        assert saved["kinds"][name][audit.OLD] == found["bank"], name
        assert saved["kinds"][name][f"{audit.OLD}_gap"] == found["bank_gap"], name
    assert saved["repeated_text"][audit.OLD] == merged["repeated_text"]["bank"]
    assert saved["body_fallbacks"][audit.OLD] == merged["body_fallbacks"]["bank"]


def test_saved_examples_differ_between_the_variants(saved):
    assert 0 < len(saved["examples"]) <= audit.banked.EXAMPLES
    for example in saved["examples"]:
        assert example[audit.OLD] != example[audit.NEW]


def test_figures_are_reproducible_from_saved_results(tmp_path):
    made_ = figures(tmp_path)

    assert [path.name for path in made_] == [
        "own-triggers-kinds.png",
        "own-triggers-coverage.png",
    ]
    for path in made_:
        assert (
            path.read_bytes() == (ROOT / "docs/distributions" / path.name).read_bytes()
        )
