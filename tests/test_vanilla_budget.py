import json
import random
from pathlib import Path
from statistics import mean

import pytest

from models.vanilla_budget import (
    RARITIES,
    classify,
    contrast,
    mana,
    sample_budget,
    study,
)
from scripts.audit_vanilla import historical

ROOT = Path(__file__).resolve().parents[1]
DRAW = "when this creature enters, draw a card."


def card(name="Bear", *, family="expansion", year=2010, **changes):
    fields = {
        "cost": "{1}{G}",
        "text": "",
        "front": ["Creature"],
        "power": "2",
        "toughness": "2",
        "name": name,
        "code": name.upper(),
        "layout": "normal",
        "kw": [],
        "supers": [],
        "subs": [],
        "rarity": "common",
        "reprint": 0,
    }
    fields.update(changes)
    fields.setdefault("mv", (mana(fields["cost"]) or (0,))[0])
    return classify({"family": family, "release": str(year)}, fields)


@pytest.mark.parametrize(
    "params",
    [
        {"text": DRAW + "\nhaste"},
        {"text": DRAW + "\nunknown line"},
        {"text": "when this creature enters, you may draw a card."},
        {"text": "flying\n" + DRAW + "\nother", "kw": ["Flying"]},
        {"text": "flying", "kw": ["Flying", "Haste"]},
        {"kw": ["Defender"]},
        {"layout": "adventure"},
        {"reprint": 1},
        {"supers": ["Legendary"]},
        {"power": "*"},
        {"toughness": "0"},
        {"cost": "{0}"},
        {"cost": "{W/U}"},
        {"cost": "{X}{R}"},
        {"mv": 4},
        {"front": ["Sorcery"], "text": "draw two cards.", "subs": ["Arcane"]},
    ],
)
def test_exclude_incomplete_or_confounding_cards(params):
    assert card(**params) is None


def test_only_one_change_and_two_separate_payment_views():
    data = study(
        [
            card(),
            card("Visionary", text=DRAW, power="1", toughness="1"),
            card("Small", cost="{G}", power="1", toughness="1"),
            card("Bird", text="flying", kw=["Flying"], power="1"),
            card(
                "Bird draws",
                text="flying\n" + DRAW,
                kw=["Flying"],
                power="1",
                toughness="1",
            ),
            card(
                "Pays life",
                text="when this creature enters, you draw a card and you lose 1 life.",
                power="2",
                toughness="1",
            ),
        ]
    )
    r = data["comparisons"]
    draw = r["draw_stats"]["same_family"]
    assert draw["matched"] == 1 and draw["mean"] == 2
    assert draw["power_given_up"] == draw["toughness_given_up"] == 1
    assert r["draw_mana"]["same_family"]["mean"] == 1
    assert r["flying_draw_stats"]["same_family"]["mean"] == 1
    assert r["draw_loss_stats"]["same_family"]["mean"] == -1
    assert r["draw_loss_mana"]["same_family"]["mean"] is None


def test_matching_conditions_and_sensitivity():
    base = card(power="3", toughness="1")
    variants = [
        card(str(i), text="haste", kw=["Haste"], **changes)
        for i, changes in enumerate(
            [
                {"cost": "{G}{G}"},
                {"cost": "{1}{R}"},
                {"rarity": "rare"},
                {"front": ["Artifact", "Creature"]},
                {"family": "core"},
                {"year": 2016},
            ]
        )
    ]
    result = study([base, *variants])["comparisons"]
    assert result["haste_stats"]["same_family"]["matched"] == 1
    assert result["haste_stats"]["within_5_years"]["matched"] == 0
    assert result["haste_stats"]["all_families"]["matched"] == 2
    # Same sum is insufficient when comparing mana at fixed power and toughness.
    assert result["haste_mana"]["same_family"]["mean"] is None
    assert mana("{1}{G}{W}{G}") == mana("{1}{W}{G}{G}") == (4, "GGW")


def test_instant_timing_preserves_every_other_cost_and_rule():
    text = "as an additional cost to cast this spell, discard a card.\ndraw two cards."
    sorcery = card("Base", front=["Sorcery"], text=text)
    variants = [
        card("Instant", front=["Instant"], text=text, cost="{2}{G}"),
        card("Free", front=["Instant"], text="draw two cards."),
        card(
            "Targeted",
            front=["Instant"],
            text=text.replace("draw", "target player draws"),
        ),
        card("Off colour", front=["Instant"], text=text, cost="{1}{U}"),
        card("More pips", front=["Instant"], text=text, cost="{G}{G}"),
        card("Different rarity", front=["Instant"], text=text, rarity="rare"),
    ]
    r = study([sorcery, *variants])["comparisons"]["instant"]["same_family"]
    assert (r["eligible"], r["matched"], r["groups"], r["mean"]) == (6, 1, 1, 1)
    assert r["leave_one_set_out"] is None


def test_effect_groups_receive_equal_weight_and_allow_zero_and_negative():
    a = card("A", front=["Sorcery"], text="draw a card.")
    b = card("B", front=["Sorcery"], text="draw two cards.")
    variants = [
        card(str(i), front=["Instant"], text=a.rules, cost=cost)
        for i, cost in enumerate(["{1}{G}", "{3}{G}", "{2}{G}"])
    ]
    variants.append(card("D", front=["Instant"], text=b.rules, cost="{G}"))
    r = contrast([a, b], variants, "mana", details=True)
    assert r["group_means"] == [1, -1]
    assert r["mean"] == 0
    assert r["leave_one_set_out"] == [-1, 1]


def test_sample_exact_reference_or_separate_explicit_rarity_policy():
    data = study(
        [
            card(),
            card("Big", power="3", rarity="uncommon"),
            card("Pips", cost="{G}{G}", toughness="4"),
            card("Other", family="core"),
        ]
    )

    def quote(rarity, premiums=None):
        return sample_budget(
            data, "{1}{G}", rarity, "expansion", random.Random(0), premiums=premiums
        )

    assert quote("rare") is None
    assert quote("uncommon")["budget_pt"] == 5
    assert quote("common")["support"] == 1
    premiums = {r: i / 2 for i, r in enumerate(RARITIES)}
    assert [quote(r, premiums)["budget_pt"] for r in RARITIES] == [4, 4.5, 5, 5.5]
    assert quote("uncommon", premiums)["reference_rarity"] == "common"
    assert data["comparisons"]["second_pip"]["same_family"]["mean"] == 2
    assert data["comparisons"]["uncommon"]["same_family"]["mean"] == 1
    with pytest.raises(ValueError):
        quote("mythic", {**premiums, "rare": 0})
    with pytest.raises(ValueError):
        sample_budget(data, "{X}", "common", "expansion", random.Random(0))


def test_snapshot_pairs_reconcile_without_holdouts():
    data = json.loads((ROOT / "data/vanilla_budget_v1.json").read_bytes())
    baseline = json.loads((ROOT / "data/component_audit_v1.json").read_bytes())
    assert data["source"] == baseline["source"]
    assert data["development"] == baseline["split"]["development"]
    assert {c["code"] for c in data["cards"].values()} <= set(data["development"])
    assert data["counts"]["vanilla"] == sum(data["vanilla_rarity"].values()) == 218
    for name, report in data["comparisons"].items():
        r = report["same_family"]
        assert len(r["matches"]) == r["groups"]
        assert r["matched"] == len({b for group in r["matches"] for _, b, _ in group})
        if not r["groups"]:
            assert r["mean"] is None
            continue
        assert r["mean"] == pytest.approx(
            mean(mean(d for a, b, d in g) for g in r["matches"])
        )
        for group in r["matches"]:
            for a, b, d in group:
                left, right = data["cards"][a], data["cards"][b]
                assert left["family"] == right["family"]
                if name == "instant":
                    assert left["rules"] == right["rules"]
                    assert left["pips"] == right["pips"]
                    assert d == right["mv"] - left["mv"]
    assert data["comparisons"]["instant"]["same_family"]["groups"] == 29
    assert data["comparisons"]["draw_loss_stats"]["same_family"]["mean"] is None
    args = (data, "{1}{W}", "common", "expansion")
    assert sample_budget(*args, random.Random(13)) == sample_budget(
        *args, random.Random(13)
    )


def test_reject_unpinned_catalog(tmp_path):
    path = tmp_path / "catalog.json"
    path.write_text("{}")
    with pytest.raises(ValueError, match="catalog pinned"):
        historical(path)


def test_period_filters_both_sides_and_the_sampler():
    data = study(
        [
            card(year=2009),
            card("Old", year=2010, text=DRAW),
            card("Modern", year=2020, power="3"),
        ]
    )
    results = data["comparisons"]["draw_stats"]
    assert results["same_family"]["matched"] == 1
    assert results["by_era"]["2010s"]["eligible"] == 1
    assert results["by_era"]["2010s"]["matched"] == 0
    args = (data, "{1}{G}", "common", "expansion", random.Random(0))
    assert sample_budget(*args, period="2010s") is None
    assert sample_budget(*args, period="2020_onward")["budget_pt"] == 5


def test_reprint_panel_filters_before_pairing_and_preserves_directions():
    from models.rarity_history import DESIGN, rarity_history

    def printing(year, code, family, rarity, **kwargs):
        return (
            {"family": family, "release": f"{year}-01-01"},
            {
                **dict.fromkeys(DESIGN, ""),
                "code": code,
                "name": "Bear",
                "reprint": year > 2000,
                "rarity": rarity,
                **kwargs,
            },
        )

    first = printing(2000, "A", "expansion", "rare")
    special = printing(2010, "B", "masters", "common")
    last = printing(2020, "C", "expansion", "uncommon")
    panel = rarity_history([last, first, special])
    assert sum(r["down"] for r in panel["all"]) == 1
    assert sum(r["up"] for r in panel["all"]) == 1
    assert panel["regular"][0]["era"] == "2020_onward"
    assert panel["regular"][0]["matrix"]["rare"]["uncommon"] == 1
    with pytest.raises(ValueError, match="identity"):
        rarity_history([first, printing(2020, "D", "core", "common", text="new rules")])
    with pytest.raises(ValueError, match="distinct"):
        rarity_history([last, printing(2020, "D", "core", "common")])


def test_all_reprint_transitions_can_be_replayed():
    from models.rarity_history import transitions

    data = json.loads((ROOT / "data/vanilla_budget_v1.json").read_bytes())
    panel = data["reprints"]
    histories = panel["histories"]
    assert set(panel["products"]) <= set(data["development"])
    assert panel["all"] == transitions(histories, panel["products"])
    assert panel["regular"] == transitions(
        histories, panel["products"], {"core", "expansion"}
    )
    assert (
        sum(len(h) - 1 for h in histories.values())
        == sum(r["total"] for r in panel["all"])
        == 8742
    )
    for r in panel["all"]:
        assert r["down"] + r["same"] + r["up"] == r["total"]
    assert sum(r["matrix"]["rare"]["common"] for r in panel["all"]) == 12
