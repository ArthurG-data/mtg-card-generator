import json
import sys
from collections import Counter

import pytest

from generation.archetype_planner import GUILD_PAIRS
from generation.arrakis import describe, load_template
from models.rarity_model import RarityModel
from scripts import run_poc


def test_faction_routes_are_balanced_and_reachable():
    plan = load_template(RarityModel().calculate_rarity_counts(249))
    routes = describe(plan)
    assert set(routes["pairs"]) == set(GUILD_PAIRS)
    assert Counter("".join(routes["factions"])) == dict.fromkeys("WUBRG", 3)
    for key, group in routes["factions"].items():
        assert len(group["pairs"]) == len(set(group["fixing"])) == 3
        assert group["base"] in group["pairs"]
        assert all(set(pair) < set(key) for pair in group["pairs"])
    for pair, row in routes["pairs"].items():
        assert 1 <= len(row["factions"]) <= 2
        assert len(row["shared_commons"]) >= 2
        for card in plan["cards"]:
            if pair in card["pairs"]:
                assert set(card["mana_cost"]).intersection("WUBRG") <= set(pair)


def test_selected_faction_and_invalid_configuration():
    totals = RarityModel().calculate_rarity_counts(249)
    plan = load_template(totals, ["rbu"])
    assert list(plan["factions"]) == ["UBR"]
    assert len(describe(plan)["pairs"]) == 10
    assert [c["name"] for c in plan["cards"] if c.get("faction")] == [
        "Refinery Director"
    ]
    for invalid in (["WUR"], ["WUB", "BUW"]):
        with pytest.raises(ValueError):
            load_template(totals, invalid)
    with pytest.raises(ValueError, match="Increase --size"):
        load_template({"common": 10})


@pytest.mark.parametrize("seed", [11, 42])
def test_arrakis_exports_every_reserved_design(tmp_path, monkeypatch, seed):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "run_poc",
            "--theme",
            "arrakis",
            "--seed",
            str(seed),
            "--profile-out",
            "profile.json",
            "--export-json",
            "cards.json",
            "--show-cards",
            "0",
        ],
    )
    assert run_poc.main() == 0
    profile = json.loads((tmp_path / "profile.json").read_text())
    deck = json.loads((tmp_path / "cards.json").read_text())
    assert profile["valid"] and deck["set_code"] == "ARX"
    cards = {r["name"]: r for r in deck["data"]}
    assert len(cards) == 249
    plan = load_template(profile["rarities"])
    for c in plan["cards"]:
        row = cards[c["name"]]
        for key in ["mana_cost", "oracle_text", "type_line", "rarity"]:
            assert row[key] == c[key]
        assert c["art_prompt"] in row["art_prompt"]
    routes = profile["arrakis"]
    assert routes["reserved"] == 51
    assert {r["name"] for r in cards.values() if r["is_signpost"]} == {
        p["signpost"] for p in routes["pairs"].values()
    }
    assert {r["name"] for r in cards.values() if len(r["colors"]) >= 3} == {
        f["rare"] for f in routes["factions"].values()
    }
    for key, group in routes["factions"].items():
        row = cards[group["rare"]]
        assert set(row["colors"]) == set(key) and row["rarity"] == "rare"
        assert group["name"] in row["archetype_tag"]
    for pair, info in routes["pairs"].items():
        land = cards[info["fixing"]]
        assert land["rarity"] == "common" and land["type_line"] == "Land — Desert"
        assert all("{" + c + "}" in land["oracle_text"] for c in pair)
    # Audit all three roles from the exported rules and check original slots survive.
    summary = routes["balance"]
    after = summary["after"]
    assert not after["shortages"] and not after["spice_deviation"]
    assert after["by_rarity"] == summary["targets"]
    assert after["per_pack"] == {"source": 2.01, "use": 0.8204, "both": 0.2155}
    assert {c["added"] for c in summary["changes"]} <= cards.keys()
    assert not {c["removed"] for c in summary["changes"]} & cards.keys()
    assert all(r["card"] in cards for r in profile["draft_quality"]["review"])
    assert (
        sum("create a spice token" in c["oracle_text"].lower() for c in cards.values())
        == 32
    )
    for pair, roles in after["pairs"].items():
        for role, result in roles.items():
            assert (
                len(result["cards"])
                == result["count"]
                >= summary["minimum"].get(role, 1)
            )
            for name in result["cards"]:
                row = cards[name]
                assert (
                    row["rarity"] in ("common", "uncommon") and not row["is_signpost"]
                )
                assert "Legendary" not in row["type_line"] and set(
                    row["colors"]
                ) <= set(pair)
        for color in pair:
            assert all(
                cards[n]["colors"] == [color] for n in roles["payoff_" + color]["cards"]
            )


def test_count_roles_from_effects_and_do_not_double_count():
    from generation.arrakis_balance import traits

    def check(text):
        return traits(
            {
                "oracle_text": text,
                "primary_type": "Artifact",
                "type_line": "Artifact",
                "cmc": 2,
            }
        )

    assert not check("Sacrifice this artifact: Draw a card.")["use"]
    assert not check("If you control no permanents named Spice, create a Spice token.")[
        "use"
    ]
    assert not check("As long as you control an artifact, this creature has menace.")[
        "use"
    ]
    assert not check("Return target creature you control to its owner’s hand.")[
        "interaction"
    ]
    assert not check("Return target creature card from your graveyard to your hand.")[
        "interaction"
    ]
    assert check(
        "When this artifact enters, create a Spice token. Whenever you sacrifice an artifact, draw a card."
    )["both"]
    assert check("Sacrifice another artifact: Draw a card.")["use"]


def test_infeasible_goals_reported_and_pod_absence():
    from generation.arrakis import as_slot
    from generation.arrakis_balance import LIBRARY, audit, choose

    cfg = json.loads(LIBRARY.read_text())
    plan = load_template(RarityModel().calculate_rarity_counts(249))
    rows = [dict(as_slot(c), rarity_name=c["rarity"]) for c in plan["cards"]]
    signs = {s["signpost"] for s in describe(plan)["pairs"].values()}
    assert choose(rows, [], signs, cfg, 42, []).all()
    report = audit(rows, signs, cfg)
    assert report["shortages"]["UR/payoff"] == 2
    assert report["pairs"]["UR"]["payoff"]["absent_from_pod"] == 1
    assert report["spice_deviation"]["common/source"] == -7
    land = report["pairs"]["WU"]["fixing"]
    commons = sum(r["rarity_name"] == "common" for r in rows)
    assert land["count"] == 1 and land["absent_from_pod"] == round(
        (1 - 10 / commons) ** 24, 6
    )


def test_all_balance_candidates_have_valid_costs_and_pairs():
    from generation.arrakis import as_slot
    from generation.arrakis_balance import LIBRARY

    options = json.loads(LIBRARY.read_text())["cards"]
    assert len({r["name"] for r in options}) == len(options)
    for card in options:
        row = as_slot(card)
        assert row["cmc"] > 0 and row["oracle_text"]
        for pair in card["pairs"]:
            assert pair in GUILD_PAIRS and set(row["colors"]) <= set(pair)
