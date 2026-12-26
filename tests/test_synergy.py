import csv
import json
import sys
from itertools import combinations

import pytest

from generation.archetype_planner import GUILD_PAIRS
from generation.draft_refinement import load_plan
from models.synergy import TRIPLES, color_weights, connections, load_graph, roles
from scripts import run_poc
from scripts.build_synergy import routes, signatures
from scripts.build_synergy import test_home as compare_home


def test_all_combinations_and_absence_of_game_data():
    graph = load_graph()
    assert set(TRIPLES) == {"".join(c) for c in combinations("WUBRG", 3)}
    assert len(graph) == 150
    assert all(set(product["triples"]) == set(TRIPLES) for product in graph.values())
    assert graph["HOU"]["triples"]["WBG"]["decks"] is None
    assert graph["HOU"]["triples"]["WBG"]["splash_bases"] is None
    observed = [
        r
        for product in graph.values()
        for r in product["triples"].values()
        if r["decks"] is not None
    ]
    assert sum(r["decks"] for r in observed) == 324371
    assert sum(sum(r["splash_bases"].values()) for r in observed) == 606547
    assert "Outlast" in {
        r["marker"] for r in graph["KTK"]["triples"]["WBG"]["signatures"]
    }
    _, quality = load_plan("arrakis")
    assert quality["metrics"]["triples_saved"] == 3
    assert quality["metrics"]["discounted"] == 175


def test_splash_routes_and_incomplete_samples(tmp_path):
    path = tmp_path / "routes.csv"
    path.write_text(
        "pair,splash,fold,decks\nWB,G,0,5\nWB,,1,9\nWBG,,0,7\nWBG,U,1,3\nBG,W,0,10\nWB,UG,0,20\n"
    )
    pure, base = routes(path)
    assert pure == {"WB": 9, "WBG": 7}
    assert base == {"WBG": {"WB": 5, "BG": 10}}
    path.write_text("pair,fold,decks\nWBG,0,100\nWBG,1,100\nWUR,0,200\nWUR,1,200\n")
    counts = {("WBG", 0): (100, 60), ("WBG", 1): (100, 70), ("WUR", 1): (200, 130)}
    assert signatures([(counts, ["Outlast"])], path)["WBG"] == []
    counts["WUR", 1] = (200, 20)
    assert signatures([(counts, ["Outlast"])], path)["WBG"][0]["per_deck"] == 0.7


def test_compare_every_castable_constituent_pair():
    counts = {
        (k, 0): (500, y)
        for k, y in [("WBG", 400), ("WB", 110), ("WG", 375), ("BG", 125)]
    }
    assert not compare_home(counts, "W", "WBG", 0)["passed"]
    assert compare_home(counts, "WB", "WBG", 0)["passed"]
    assert compare_home(counts, "WBG", "WBG", 0)["kind"] == "gold"
    counts["WG", 0] = (49, 0)
    assert compare_home(counts, "W", "WBG", 0) is None
    assert compare_home(counts, "", "WBG", 0) is None
    assert compare_home(counts, "WBG", "WBG", 1) is None


def test_directional_paths_exclude_self_and_inherited_links():
    nodes = [
        ["Both", "W", ["Scry"], ["Scry"]],
        ["Payoff", "B", [], ["Scry"]],
        ["Source", "WG", ["Scry"], []],
    ]
    assert not connections(nodes, "WU")
    assert connections(nodes, "WB")["Scry"]["paths"] == 1
    link = connections(nodes, "WBG")["Scry"]
    assert link["all_colors_paths"] == 1 and link["paths"] == 3
    assert link["example"] == ["Source", "Payoff"]
    assert roles("Whenever you scry, draw a card.", [], ["Creature"], 2) == (
        [],
        ["Scry"],
    )


def test_weighting_canonicalizes_and_validates():
    graph = load_graph()
    profile = {"product_weights": {"KTK": 1.0}}
    weights = color_weights(graph, profile, ["gbw", "wub"])
    assert weights == {"WBG": 0.8, "WUB": 0.2}
    for bad in [["WBG", "BGW"], ["WB"], ["BBG"], ["XRB"]]:
        with pytest.raises(ValueError):
            color_weights(graph, profile, bad)


def test_profile_and_generated_three_color_cards(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "run_poc",
            "--draft-plan",
            "arrakis",
            "--references",
            "KTK",
            "SNC",
            "TDM",
            "--three-color",
            "BGW",
            "--profile-seed",
            "17",
            "--seed",
            "42",
            "--profile-out",
            "profile.json",
            "--export-json",
            "cards.json",
            "--show-cards",
            "0",
        ],
    )
    assert run_poc.main() == 0
    p = json.loads((tmp_path / "profile.json").read_text())
    assert p["valid"] and p["three_color_probabilities"] == {"WBG": 1.0}
    assert set(p["generated_synergy"]["mechanics"]) == set(GUILD_PAIRS) | set(TRIPLES)
    assert p["synergy"]["KTK"]["mechanics"]["WBG"]["Counters"]["all_colors_paths"] > 0
    cards = json.loads((tmp_path / "cards.json").read_text())["data"]
    triples = [
        r for r in cards if len(r["colors"]) == 3 and "Land" not in r["type_line"]
    ]
    assert triples
    for card in triples:
        assert set(card["colors"]) == set("WBG")
        assert card["archetype_tag"] == "WBG: Abzan"
        assert all("{" + c + "}" in card["mana_cost"] for c in "WBG")


def test_optional_duckdb_splash_filter(tmp_path):
    duckdb = pytest.importorskip("duckdb")
    from scripts.aggregate_draft_pools import aggregate

    with duckdb.connect() as db:
        g, c, o = [tmp_path / f for f in ("g.parquet", "c.parquet", "test.csv")]
        db.sql("""select *,1 match_number,1 game_number,0 build_index,8 num_turns,true won
            from (values (1,'WBG',NULL),(2,'WB','G'),(3,'WB',NULL),(4,'WBG','R'),(5,'WBG',NULL))
            t(draft_id, main_colors, splash_colors)""").write_parquet(str(g))
        db.sql("""select unnest([1,2,3,4,5]) draft_id,1 match_number,1 game_number,0 build_index,
            'Card' card,unnest([40,40,40,40,39]) deck,0 sideboard,0 opening_hand""").write_parquet(
            str(c)
        )
        assert aggregate(db, g, c, o, exact_colors=True)
        assert routes(tmp_path / "test.routes.csv") == (
            {"WBG": 1, "WB": 1},
            {"WBG": {"WB": 1}},
        )
        assert sum(int(r["owned"]) for r in csv.DictReader(o.open())) == 2
        assert aggregate(db, g, c, o)
        assert sum(int(r["owned"]) for r in csv.DictReader(o.open())) == 2
