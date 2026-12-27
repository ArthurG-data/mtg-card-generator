import numpy as np
import pytest

from scripts.audit_flex_cost import choose, difference, matched, prepare, quotes


def card(text="", keywords=(), pips="GG", mv=6):
    product = {"family": "expansion", "release": "2020-01-01"}
    c = {
        "text": text,
        "kw": keywords,
        "cost": "{" + str(mv - len(pips)) + "}" + "".join("{" + k + "}" for k in pips),
        "mv": mv,
        "code": "SET",
        "name": "Test",
        "power": 4,
        "toughness": 5,
        "front": ["Creature"],
        "rarity": "common",
        "layout": "normal",
        "reprint": False,
        "supers": [],
    }
    return prepare(product, c)


def test_landing_mechanism_is_not_counted_as_a_second_rule():
    row = card(
        "Flying\nForestcycling {2}",
        ["Flying", "Cycling", "Forestcycling", "Landcycling", "Typecycling"],
    )
    assert row["group"] == "landcycling"
    assert row["keys"] == ["flying"] and row["stage"] == 1 and not row["facts"]
    assert row["pt"] == (4, 5)
    affinity = card(
        "Affinity for artifacts\nWhen this creature enters, draw a card.", ["Affinity"]
    )
    assert affinity["group"] == "affinity" and "draw" in affinity["facts"]
    assert "keyword: affinity" not in affinity["facts"]


def test_exclude_overlaps_and_cheaper_routes_from_the_control():
    assert (
        card(
            "Affinity for artifacts\nArtifact landcycling {2}",
            ["Affinity", "Cycling", "Landcycling"],
        )
        is None
    )
    assert card("Cycling {1}", ["Cycling"]) is None
    assert card("Convoke", ["Convoke"]) is None
    assert card("This spell costs {2} less to cast if you control a Giant.") is None
    assert card()["group"] == "control"


def test_exact_symbols_and_weight_each_target_once():
    target = card("Forestcycling {2}", ["Cycling", "Landcycling"])
    peer = card()
    rows = [
        target,
        dict(target, pips="B"),
        dict(target, pips="U"),
        dict(peer, pt=(5, 5)),
        dict(peer, pt=(6, 6)),
        dict(peer, pips="B", pt=(2, 3)),
        dict(peer, pips="G"),
    ]
    result = matched(rows)
    assert result["covered"] == 2 and result["targets"] == 3
    assert result["gap"] == pytest.approx(1)


def test_recover_known_stat_cost_after_adjustment():
    rows = []
    for i in range(5):
        for m in (5, 6):
            for g in ("control", "affinity"):
                rows.append(
                    dict(
                        card(),
                        set=str(i),
                        mv=m,
                        group=g,
                        pt=(m + i - (g == "affinity"), m),
                    )
                )
    fit = difference(rows)
    assert fit["total"]["estimate"] == pytest.approx(-1)
    assert fit["power"]["estimate"] == pytest.approx(-1)
    assert fit["toughness"]["estimate"] == pytest.approx(0)


def test_shift_only_generic_cost_and_freeze_selection_on_earlier_cards():
    r = card(mv=4, pips="GG")
    options = quotes([r])
    assert [q["mv"] for q in options] == [4, 3, 2, 2]
    assert all(q["pips"] == "GG" and "pt" not in q for q in options)
    assert r["mv"] == 4
    assert choose(np.array([[2, 0, 0, 4], [1, 0, 0, -1]])) == 1
    assert choose(np.array([[0, 0, 1, 2]])) == 0


def test_freeze_choice_when_every_later_card_prefers_printed():
    from scripts.audit_flex_cost import evaluate_offsets

    past = np.array([[1, 0, 2, 3], [2, 0, 1, 2]])
    later = np.array([[0, 1, 2, 3], [0, 2, 3, 4], [0, 3, 4, 5]])
    result = evaluate_offsets(past, later, ["A", "B", "B"])
    assert result["selected"] == 1 and result["worse"] == 3
    assert result["one_lower_vs_printed"]["omit_later_set"] == {"A": 6.5, "B": 1.0}


def test_counter_body_survives_removal_and_counts_once():
    product = {"family": "expansion", "release": "2020-01-01"}
    c = {
        "text": "Affinity for artifacts\nThis creature enters with two +1/+1 counters on it.",
        "kw": ["Affinity"],
        "cost": "{5}{U}",
        "mv": 6,
        "code": "SET",
        "name": "Test",
        "power": 0,
        "toughness": 0,
        "front": ["Creature"],
        "rarity": "common",
        "layout": "normal",
        "reprint": False,
        "supers": [],
    }
    assert prepare(product, c)["pt"] == (2, 2)
