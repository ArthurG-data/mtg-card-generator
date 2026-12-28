import json
from collections import Counter
from pathlib import Path

import pytest

from scripts import audit_paragraph_bank as audit
from scripts import paragraph_bank as bank
from scripts.creature_ability_counts import describe
from scripts.paragraph_bank_figures import figures

ROOT = Path(__file__).resolve().parents[1]
TYPES = {"zombie", "elf", "knight"}
BOOST = "{1}{r}: this creature gets +1/+0 until end of turn."
HASTE = "{2}: this creature gains haste until end of turn."
BLOCK = "this creature can't block."


def printed(text, group, color="R", rarity="common"):
    return {
        "text": text,
        "set": group,
        "color": color,
        "rarity": rarity,
        "desc": describe(text),
    }


def slot(cost="{2}{R}", colors=("R",), keywords=(), rarity="common"):
    return {
        "mana_cost": cost,
        "colors": list(colors),
        "keywords": list(keywords),
        "rarity_name": rarity,
    }


def stock(texts, groups=("AAA", "BBB", "CCC"), color="R"):
    rows = [printed(t, g, color) for t in texts for g in groups]
    found = list(bank.collect(rows))
    kept, dropped = bank.portable(found, TYPES)
    return rows, found, kept, dropped


@pytest.fixture(scope="module")
def saved():
    return json.loads((ROOT / "data/paragraph_bank_v1.json").read_bytes())


def test_lines_drop_reminders_and_keyword_lines():
    text = "Flying, haste\nMenace (It is hard to block.)\n" + BLOCK.capitalize()

    assert list(bank.lines(text)) == [BLOCK]


def test_split_finds_the_cost_the_trigger_and_the_condition():
    assert bank.split("activation", BOOST) == (
        "{1}{r}:",
        "this creature gets +1/+0 until end of turn.",
    )
    assert bank.split(
        "event", "whenever this creature attacks, it gains haste until end of turn."
    ) == ("whenever this creature attacks,", "it gains haste until end of turn.")
    assert bank.split(
        "other", "as long as you control an artifact, this creature has menace."
    ) == ("as long as you control an artifact,", "this creature has menace.")
    assert bank.split(
        "other", "this creature has menace as long as you control an artifact."
    ) == ("as long as you control an artifact,", "this creature has menace.")
    assert bank.split("other", "during your turn, this creature gets +2/+0.") == (
        "during your turn,",
        "this creature gets +2/+0.",
    )
    assert bank.split("other", BLOCK) == ("", BLOCK)


def test_split_ignores_an_ability_word():
    assert bank.split(
        "event", "raid — whenever this creature attacks, it gets +1/+0."
    ) == ("whenever this creature attacks,", "it gets +1/+0.")


def test_pattern_masks_keywords_boosts_and_numbers():
    assert (
        bank.pattern("it gets +2/+0 and gains first strike until end of turn.")
        == "this creature gets BOOST and gains KEYWORD until end of turn."
    )
    assert bank.pattern("this creature deals 2 damage to each opponent.") == (
        "this creature deals N damage to each opponent."
    )
    assert bank.pattern("target player mills two cards.") == (
        "target player mills N cards."
    )


def test_cost_pattern_masks_the_colour_only():
    assert bank.cost_pattern("{1}{r}:") == bank.cost_pattern("{1}{b}:") == "{1}{C}:"
    assert bank.cost_pattern("{2}:") == "{2}:"
    assert bank.cost_pattern("{r}, {t}:") == "{C}, {t}:"


def test_creature_type_in_the_singular_and_the_plural():
    assert bank.creature_type("other zombies you control get +1/+0.", TYPES)
    assert bank.creature_type("whenever another elf enters, untap it.", TYPES)
    assert bank.creature_type("other elves you control have reach.", TYPES)
    assert not bank.creature_type(BLOCK, TYPES)


def test_printed_case_writes_sentences_symbols_and_land_names():
    assert bank.printed_case(BOOST) == (
        "{1}{R}: This creature gets +1/+0 until end of turn."
    )
    assert bank.printed_case("{t}: untap target land. activate only as a sorcery.") == (
        "{T}: Untap target land. Activate only as a sorcery."
    )
    assert bank.printed_case(
        "this creature gets +1/+1 as long as you control a plains."
    ) == ("This creature gets +1/+1 as long as you control a Plains.")


def test_collect_labels_fill_paragraphs_and_skips_the_rest():
    rows = [
        printed("flying\nwhen this creature enters, you gain 2 life.\n" + BOOST, "AAA"),
        printed(BLOCK, "BBB", color="B"),
    ]

    found = list(bank.collect(rows))

    assert [(p.kind, p.does, p.text, p.group, p.color) for p in found] == [
        ("activation", (("activated", "pump itself"),), BOOST, "AAA", "R"),
        ("other", (("always", "cannot fight"),), BLOCK, "BBB", "B"),
    ]
    assert not any(p.word or p.unread for p in found)


def test_portable_keeps_what_recurs_and_names_why_the_rest_fails():
    _, found, kept, dropped = stock([BOOST, BLOCK])
    extra = [
        printed("{1}{r}: ~ gets +1/+0 until end of turn.", "AAA"),
        printed("threshold — " + BLOCK, "AAA"),
        printed("{e}: this creature gets +1/+0 until end of turn.", "AAA"),
        printed("{1}{r}: other zombies get +1/+0 until end of turn.", "AAA"),
        printed("{7}{r}{r}: this creature gets +1/+0 until end of turn.", "AAA"),
        printed("{1}{r}: this creature gets +1/+0 until your next turn.", "AAA"),
    ]

    kept, dropped = bank.portable(found + list(bank.collect(extra)), TYPES)

    assert Counter(p.text for p in kept) == {
        "{1}{R}: This creature gets +1/+0 until end of turn.": 3,
        "This creature can't block.": 3,
    }
    assert dropped == {
        "card name": 1,
        "ability word": 1,
        "other symbol": 1,
        "creature type": 1,
        "rare lead": 1,
        "rare clause": 1,
    }


def test_portable_needs_three_sets_for_a_lead_and_two_for_a_clause():
    _, _, kept, dropped = stock([BOOST], groups=("AAA", "BBB"))

    assert not kept
    assert dropped == {"rare lead": 2}

    rows = [printed(BOOST, g) for g in ("AAA", "BBB", "CCC")]
    rows.append(printed("{1}{r}: this creature gains haste until end of turn.", "AAA"))
    kept, dropped = bank.portable(list(bank.collect(rows)), TYPES)

    assert len(kept) == 3
    assert dropped == {"rare clause": 1}


def test_portable_drops_a_trigger_from_the_hand():
    text = "when you cycle this card, target creature can't block this turn."
    _, found, kept, dropped = stock([text])

    assert found[0].does == (("leaves hand", "team cannot be blocked"),)
    assert not kept
    assert dropped == {"trigger from the hand": 3}


def test_kept_paragraphs_read_back_as_labelled():
    _, _, kept, _ = stock([BOOST, HASTE, BLOCK])

    for p in kept:
        assert describe(p.text).kinds == (p.kind,)
        assert bank.does(p.text) == (p.does, False)


def test_coverage_counts_the_mix_a_kept_paragraph_can_write():
    _, found, kept, _ = stock([BOOST])
    found += list(bank.collect([printed(HASTE, "AAA")]))

    cover = bank.coverage(found, kept)["activation"]

    assert cover["paragraphs"] == 4
    assert cover["kept"] == 3
    assert cover["distinct"] == 1
    assert (cover["effects"], cover["effects_kept"]) == (2, 1)
    assert cover["mix_covered"] == 75.0
    assert cover["top"][0] == {
        "does": ["activated / pump itself"],
        "printed": 3,
        "share": 75.0,
        "kept": 3,
    }


def test_options_fit_the_colours_and_add_a_new_keyword():
    rows, found, kept, _ = stock([BOOST, HASTE])
    made = bank.Bank(rows, found, kept)
    boost, haste = bank.printed_case(BOOST), bank.printed_case(HASTE)

    assert made.options(slot(), "activation") == {
        (("activated", "gain keyword"),): [haste],
        (("activated", "pump itself"),): [boost],
    }
    assert made.options(slot("{2}{G}", ("G",)), "activation") == {
        (("activated", "gain keyword"),): [haste]
    }
    assert made.options(slot(keywords=("Haste",)), "activation") == {
        (("activated", "pump itself"),): [boost]
    }
    assert made.options(slot(), "event") == {}


def test_draw_is_repeatable_and_writes_a_kept_paragraph():
    rows, found, kept, _ = stock([BOOST, HASTE])
    made = bank.Bank(rows, found, kept)
    texts = {p.text for p in kept}

    first = [made.draw(slot(), set(), f"1:{i}") for i in range(30)]
    again = [made.draw(slot(), set(), f"1:{i}") for i in range(30)]

    assert first == again
    assert {kind for kind, _ in first} == {"activation"}
    assert {text for _, text in first} == texts
    assert made.status == {"drawn": 60}
    assert made.asked == {"R": 60}
    assert not made.borrowed


def test_draw_borrows_from_another_colour_and_counts_it():
    rows, found, kept, _ = stock([HASTE], color="R")
    made = bank.Bank(rows, found, kept)

    kind, text = made.draw(slot("{1}{G}", ("G",)), set(), "1:1")

    assert (kind, text) == ("activation", bank.printed_case(HASTE))
    assert made.asked == made.borrowed == {"G": 1}


def test_draw_keeps_the_template_when_nothing_fits():
    rows, found, kept, _ = stock([BOOST])
    made = bank.Bank(rows, found, kept)

    kind, text = made.draw(slot("{1}{G}", ("G",)), set(), "1:1")

    assert kind == "activation"
    assert text.startswith("{2}: This creature gets +0/+1")
    assert made.status == {"no paragraph fits": 1}


def row(seed, found, mv=2, pips="G", rarity="common"):
    return audit.record(seed, mv, pips, rarity, set(found))


def test_paired_change_counts_matched_slots_on_the_same_seeds():
    old = [row(1, {"a"}), row(1, {"a"}), row(2, set()), row(2, {"b"}, mv=5)]
    new = [row(1, {"b"}), row(1, {"a"}), row(2, {"b"}), row(2, set(), mv=5)]
    cells = {old[0][1]}

    change = audit.paired(old, new, cells, ["a", "b"])

    assert change["a"][0] == pytest.approx(-100 / 3, abs=1e-3)
    assert change["b"][0] == pytest.approx(200 / 3, abs=1e-3)
    assert all(low <= estimate <= high for estimate, low, high in change.values())


def kind(printed, old, new, change):
    return {
        "printed": printed,
        audit.OLD: old,
        f"{audit.OLD}_gap": [old - printed, old - printed - 1, old - printed + 1],
        audit.NEW: new,
        f"{audit.NEW}_gap": [new - printed, new - printed - 1, new - printed + 1],
        "change": change,
    }


def test_closer_and_listed():
    found = {
        "effect: a": kind(10, 0, 6, [6, 5, 7]),
        "effect: b": kind(1, 2, 3, [1, 0.5, 1.5]),
        "effect: c": kind(1, 9, 2, [-7, -8, -6]),
        "effect: any": kind(50, 50, 50, [0, 0, 0]),
    }

    assert audit.closer(found["effect: a"]) == 6
    assert audit.closer(found["effect: b"]) == -1
    assert audit.listed(found) == ["effect: a", "effect: c"]


def decided(extra=None, repeat=-1.0, read=True):
    found = {
        "effect: gain keyword": kind(10, 0, 6, [6, 5, 7]),
        "effect: pump itself": kind(8, 24, 7, [-17, -18, -16]),
        **(extra or {}),
    }
    repeats = {"change": [repeat, repeat - 0.5, repeat + 0.5]}
    return audit.decide(found, repeats, {"valid": True, "read back": read})


def test_decide_passes_when_every_criterion_holds():
    result = decided()

    assert result["useful"]
    assert all(result["criteria"].values())
    assert result["targets"]["effect: pump itself"]["closer"] == 15


def test_decide_names_a_kind_that_moved_away():
    result = decided({"effect: tap enemy": kind(3, 12, 15, [3, 2.5, 3.5])})

    assert result["moved_away"] == ["effect: tap enemy"]
    assert not result["criteria"]["no other kind moved away"]
    assert not result["useful"]


def test_decide_tolerates_a_small_or_unsettled_move():
    small = decided({"effect: tap enemy": kind(3, 12, 13.5, [1.5, 1.2, 1.8])})
    unsettled = decided({"effect: tap enemy": kind(3, 12, 15, [3, -0.5, 6])})

    assert small["useful"] and unsettled["useful"]


def test_decide_fails_on_a_settled_rise_in_repeats_or_unread_text():
    assert decided(repeat=0.2)["criteria"]["repeated text did not rise"]
    assert not decided(repeat=1.0)["criteria"]["repeated text did not rise"]
    assert not decided(read=False)["useful"]


def sample(seed, old, new, bodies=((2, 2), (2, 2))):
    return {
        "seed": seed,
        "cost": "{1}{G}",
        "text": {audit.OLD: old, audit.NEW: new},
        "body": {audit.OLD: list(bodies[0]), audit.NEW: list(bodies[1])},
    }


def test_repeated_text_counts_extra_copies_within_a_set():
    line = "When this creature dies, you gain 2 life."
    samples = [
        sample(1, line, line),
        sample(1, line, "Whenever this creature attacks, you gain 1 life."),
        sample(2, line, line),
    ]

    found = audit.repeated(samples)

    assert found[audit.OLD] == pytest.approx(100 / 3, abs=1e-3)
    assert found[audit.NEW] == 0
    assert found["change"][0] == pytest.approx(-100 / 3, abs=1e-3)


def test_bodies_compare_only_rewritten_creatures():
    samples = [
        sample(1, "a", "b", ((2, 2), (1, 2))),
        sample(1, "a", "a", ((5, 5), (5, 5))),
        sample(2, "a", "c", ((3, 3), (3, 3))),
    ]

    found = audit.bodies(samples)

    assert found["creatures"] == 2
    assert (found[audit.OLD], found[audit.NEW]) == (5.0, 4.5)
    assert found["change"][0] == -0.5


def test_examples_show_rewritten_creatures_only():
    samples = [sample(1, "a", "a"), sample(1, "a", "b")]

    assert audit.examples(samples) == [
        {
            "seed": 1,
            "cost": "{1}{G}",
            audit.OLD: "a",
            audit.NEW: "b",
            f"{audit.OLD}_body": [2, 2],
            f"{audit.NEW}_body": [2, 2],
        }
    ]


def test_saved_bank_counts_add_up(saved):
    made = saved["bank"]

    assert made["window"] == [bank.WINDOW, 2023]
    assert made["kept"] + sum(made["dropped"].values()) == made["collected"]
    assert set(made["coverage"]) == set(bank.KINDS)
    assert sum(v["kept"] for v in made["coverage"].values()) == made["kept"]
    assert (
        sum(v["paragraphs"] for v in made["coverage"].values()) == (made["collected"])
    )
    assert sum(v["distinct"] for v in made["coverage"].values()) >= made["distinct"]
    for cover in made["coverage"].values():
        assert cover["effects_kept"] <= cover["effects"]
        assert 0 < cover["mix_covered"] <= 100
        shares = [t["share"] for t in cover["top"]]
        assert shares == sorted(shares, reverse=True)
    assert "reads back differently" not in made["dropped"]
    assert "no paragraph fits" not in made["draws"]
    assert (
        sum(v["draws"] for v in made["by_colour"].values()) == (made["draws"]["drawn"])
    )
    assert all(v["borrowed"] <= v["draws"] for v in made["by_colour"].values())


def test_saved_rates_and_decision_follow_the_plan(saved):
    kinds = saved["kinds"]
    samples = saved["samples"]

    assert samples["generated"] == {"cards": 3915, "seeds": 40}
    assert samples["rewritten"] == saved["bodies"]["creatures"]
    assert saved["listed"] == audit.listed(kinds)
    for name, found in kinds.items():
        for method in audit.METHODS:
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
    assert set(saved["decision"]["targets"]) == set(audit.TARGETS)


def test_saved_examples_differ_between_the_variants(saved):
    assert 0 < len(saved["examples"]) <= audit.EXAMPLES
    for example in saved["examples"]:
        assert example[audit.OLD] != example[audit.NEW]


def test_figures_are_reproducible_from_saved_results(tmp_path):
    made = figures(tmp_path)

    assert [path.name for path in made] == [
        "paragraph-bank-kinds.png",
        "paragraph-bank-coverage.png",
    ]
    for path in made:
        assert (
            path.read_bytes() == (ROOT / "docs/distributions" / path.name).read_bytes()
        )
