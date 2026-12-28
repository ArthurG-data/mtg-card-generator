import json
from pathlib import Path

import pandas as pd
import pytest

from scripts import audit_ability_census as audit
from scripts.ability_census_figures import figures

ROOT = Path(__file__).resolve().parents[1]


def card(name, text, year=2024, group="AAA"):
    return {"name": name, "text": text, "year": year, "set": group}


def row(group, found, mv=2, pips="G", rarity="common"):
    return audit.record(group, mv, pips, rarity, set(found))


@pytest.fixture(scope="module")
def saved():
    return json.loads((ROOT / "data/ability_census_v1.json").read_bytes())


def test_kinds_of_a_blank_and_a_keyword_creature():
    assert audit.kinds("") == {"card: blank", "card: no ability beside keywords"}
    assert audit.kinds("Flying, vigilance (It flies.)") == {
        "card: no ability beside keywords",
        "keyword: any",
        "keyword: flying",
        "keyword: vigilance",
    }


def test_kinds_name_the_timing_the_effect_and_their_pair():
    found = audit.kinds("When this creature enters, draw a card.")

    assert found == {
        "card: one ability",
        "timing: enters",
        "effect: draw",
        "pair: enters / draw",
    }


def test_kinds_call_a_rule_without_a_trigger_or_cost_static():
    found = audit.kinds(
        "Reach\nThis creature gets +1/+1 as long as you control an artifact."
    )

    assert {"timing: static", "effect: pump itself", "keyword: reach"} <= found
    assert "pair: static / pump itself" in found
    assert not any("always" in k for k in found)


def test_kinds_keep_named_mechanics_and_ability_words_apart():
    found = audit.kinds(
        "Cycling {2}\n"
        "Landfall — Whenever a land you control enters, you gain 1 life.\n"
        "{T}: Add {G}."
    )

    assert {"mechanic: cycling", "mechanic: any"} <= found
    assert {"word: landfall", "word: any"} <= found
    assert "keyword: any" not in found
    assert "card: two or more abilities" in found
    assert {"timing: event", "timing: activated", "effect: make mana"} <= found


def test_drafted_keeps_common_and_uncommon_creatures():
    frame = pd.DataFrame(
        [
            {
                "rarity_name": rarity,
                "type_line": kind,
                "mana_cost": "{1}{G}",
                "oracle_text": text,
            }
            for rarity, kind, text in [
                ("common", "Creature — Elf", "Reach"),
                ("uncommon", "Artifact Creature — Golem", None),
                ("rare", "Creature — Elf", "Reach"),
                ("common", "Instant", "Draw a card."),
            ]
        ]
    )

    found = list(audit.drafted(7, frame))

    assert [g for g, _, _ in found] == [7, 7]
    assert "keyword: reach" in found[0][2]
    assert "card: blank" in found[1][2]


def test_table_gives_every_creature_the_same_fields():
    rows = [row("AAA", {"a"}), row("BBB", {"b"})]

    found = audit.table(rows, ["a", "b", "c"])

    assert [v for _, _, v in found] == [
        {"a": True, "b": False, "c": False},
        {"a": False, "b": True, "c": False},
    ]
    assert audit.rate(rows, "a") == 50.0


def test_census_compares_matched_rates_for_every_kind():
    reference = [row(g, {"x"} if i < 3 else {"y"}) for i, g in enumerate("AAABBB")]
    earlier = [row("OLD", {"x"}), row("OLD", set())]
    shipped = [row(seed, {"y"}) for seed in (1, 1, 2, 2)]
    variant = [row(seed, {"x", "z"}) for seed in (1, 1, 2, 2)]

    found, matched = audit.census(reference, earlier, shipped, variant)

    assert matched == {"cells": 1, "printed": 6, "generated": 4}
    assert set(found) == {"x", "y", "z"}
    assert found["x"]["printed"] == 50.0
    assert found["x"]["generated"] == 0.0
    assert found["x"]["gap"][0] == -50.0
    assert found["x"]["earlier"] == 50.0
    assert found["x"][audit.VARIANT] == 100.0
    assert found["y"]["gap"][0] == 50.0
    assert found["z"]["printed"] == 0.0
    assert found["z"][f"{audit.VARIANT}_gap"][0] == 100.0


def kind(family, printed, generated, low, high):
    return {
        "family": family,
        "printed": printed,
        "generated": generated,
        "gap": [generated - printed, low, high],
    }


def test_ranking_lists_common_kinds_and_orders_settled_gaps():
    found = {
        "effect: big": kind("effect", 20.0, 2.0, -20.0, -15.0),
        "effect: small": kind("effect", 6.0, 5.0, -2.0, 1.0),
        "effect: rare": kind("effect", 1.0, 0.0, -2.0, -0.5),
        "effect: extra": kind("effect", 1.0, 9.0, 6.0, 10.0),
        "timing: enters": kind("timing", 30.0, 60.0, 20.0, 40.0),
        "mechanic: any": kind("mechanic", 20.0, 0.0, -25.0, -15.0),
    }

    ranked = audit.ranking(found)

    assert ranked["common"]["effect"] == ["effect: big", "effect: small"]
    assert ranked["common"]["timing"] == ["timing: enters"]
    assert ranked["common"]["mechanic"] == []
    assert ranked["generated_only"] == ["effect: extra"]
    assert ranked["order"] == ["timing: enters", "effect: big", "effect: extra"]
    assert not audit.settled(found["effect: small"])


def test_mechanics_count_creatures_sets_and_years():
    rows = [
        card("a", "Cycling {2}", 2012, "AAA"),
        card("b", "Cycling {1}", 2021, "BBB"),
        card("c", "Raid — When this creature enters, draw a card.", 2021, "BBB"),
        card("d", "Flying", 2021, "BBB"),
    ]

    found = audit.mechanics(rows)

    assert found == [
        {
            "name": "cycling",
            "kind": "mechanic",
            "creatures": 2,
            "sets": 2,
            "first": 2012,
            "last": 2021,
            "since_2020": 1,
        },
        {
            "name": "raid",
            "kind": "word",
            "creatures": 1,
            "sets": 1,
            "first": 2021,
            "last": 2021,
            "since_2020": 1,
        },
    ]


def test_examples_are_the_first_names_in_order():
    rows = [card(name, "Flying") for name in ("d", "b", "a", "c")]

    found = audit.examples(rows, ["keyword: flying", "keyword: reach"])

    assert found == {"keyword: flying": ["a", "b", "c"]}


def test_saved_ranking_follows_the_planned_rules(saved):
    kinds = saved["kinds"]
    floor = saved["common_from"]

    assert floor == audit.COMMON
    assert set(saved["common"]) == set(audit.FAMILIES)
    for family, names in saved["common"].items():
        rates = [kinds[k]["printed"] for k in names]
        assert rates == sorted(rates, reverse=True)
        assert all(r >= floor for r in rates)
        assert all(kinds[k]["family"] == family for k in names)
    for name in saved["generated_only"]:
        assert kinds[name]["generated"] >= floor > kinds[name]["printed"]
    gaps = [abs(kinds[k]["gap"][0]) for k in saved["order"]]
    assert gaps == sorted(gaps, reverse=True)
    for name in saved["order"]:
        assert audit.settled(kinds[name])
        assert max(kinds[name]["printed"], kinds[name]["generated"]) >= floor
    assert audit.ranking(kinds) == {
        k: saved[k] for k in ("common", "generated_only", "order")
    }


def test_saved_rates_are_consistent(saved):
    samples = saved["samples"]

    assert samples["matched"]["printed"] <= samples["printed"]["cards"]
    assert samples["matched"]["generated"] <= samples["generated"]["cards"]
    assert samples["generated"]["cards"] == samples[audit.VARIANT]["cards"]
    assert samples["generated"]["seeds"] == 40
    for name, found in saved["kinds"].items():
        assert found["family"] in audit.FAMILIES, name
        estimate, low, high = found["gap"]
        assert estimate == pytest.approx(
            found["generated"] - found["printed"], abs=2e-3
        )
        assert low <= estimate <= high
        assert 0 <= found["printed"] <= 100
        assert (found["generated_hits"] == 0) == (found["generated"] == 0)
    # The readers put every creature in exactly one of these.
    for column in ("printed", "generated", audit.VARIANT):
        total = sum(
            saved["kinds"][k][column]
            for k in (
                "card: no ability beside keywords",
                "card: one ability",
                "card: two or more abilities",
            )
        )
        assert total == pytest.approx(100, abs=0.01)


def test_saved_mechanics_and_examples_match_the_census(saved):
    mechanics = saved["mechanics"]
    counts = [m["creatures"] for m in mechanics]

    assert counts == sorted(counts, reverse=True)
    assert len({(m["kind"], m["name"]) for m in mechanics}) == len(mechanics)
    for m in mechanics:
        assert m["kind"] in ("mechanic", "word")
        assert m["since_2020"] <= m["creatures"]
        assert m["sets"] <= m["creatures"]
        assert 2010 <= m["first"] <= m["last"]
    listed = {k for v in saved["common"].values() for k in v} | set(saved["order"])
    assert set(saved["examples"]) <= listed
    for name, names in saved["examples"].items():
        assert 0 < len(names) <= audit.EXAMPLES
        assert names == sorted(names)
        assert saved["kinds"][name]["printed_hits"] >= 0


def test_figures_are_reproducible_from_saved_results(tmp_path):
    made = figures(tmp_path)

    assert [path.name for path in made] == [
        "ability-census-shape.png",
        "ability-census-effects.png",
    ]
    for path in made:
        assert (
            path.read_bytes() == (ROOT / "docs/distributions" / path.name).read_bytes()
        )
