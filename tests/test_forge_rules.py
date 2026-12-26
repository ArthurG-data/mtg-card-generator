"""Rule translation must be complete, independent of names, and opt-in."""

import json
import sys

import pytest

from generation import forge_draft, forge_rules
from generation.forge_adapter import SPICE, audit_draft, export, reviewed_cards
from scripts import run_forge


def creature(text, **updates):
    card = {
        "name": "Hill Scout",
        "type_line": "Creature — Human Scout",
        "mana_cost": "{1}{G}",
        "power": "2",
        "toughness": "1",
        "oracle_text": text,
        "rarity": "common",
    }
    return {**card, **updates}


def spell(text, kind="Instant"):
    return {
        "name": "Spring Torrent",
        "type_line": kind,
        "mana_cost": "{1}{U}",
        "oracle_text": text,
        "rarity": "common",
    }


def test_event_and_payload_are_composed_independently():
    lines = [
        "Flying, double strike",
        "When this creature enters, draw a card.",
        "Whenever this creature attacks, draw a card.",
        "When this creature dies, draw a card.",
    ]
    card = creature("\n".join(lines))
    script = forge_rules.translate(card)
    assert script == forge_rules.translate(
        {**card, "name": "Different Name", "power": "4"}
    )
    assert script[:2] == ["K:Flying", "K:Double strike"]
    assert len([line for line in script if "DB$ Draw" in line]) == 3
    assert "Mode$ Attacks" in script[4] and "TriggerZones$ Battlefield" in script[4]
    assert "Destination$ Graveyard" in script[6]
    assert forge_rules.translate(creature("")) == []


@pytest.mark.parametrize(
    "field,value",
    [
        ("name", "Scout\nOther"),
        ("name", "Forest"),
        ("mana_cost", None),
        ("type_line", 42),
        ("oracle_text", forge_rules.UPKEEP_LOOT),
        ("name", "Card|Other"),
        ("type_line", "Creature — Human Scout\nOther"),
        ("type_line", "Enchantment — Aura"),
        ("mana_cost", "{2}{Other}"),
        ("power", "2\nOther"),
        ("rarity", "unrecognized"),
        ("oracle_text", "Flying\nUnrecognized effect."),
        ("oracle_text", "Flying\r\nHaste"),
        ("oracle_text", "Flying\n"),
        ("oracle_text", "Flying\nFlying"),
        ("oracle_text", "Flying\nThis spell deals 3 damage to any target. Scry 1."),
        ("oracle_text", "Ward {1} | Other"),
        ("loyalty", "4"),
    ],
)
def test_reject_partial_or_malformed_designs(field, value):
    with pytest.raises(ValueError):
        forge_rules.translate({**creature("Flying"), field: value})


def test_multi_part_effects_keep_their_parameters():
    for n in (2, 3, 4):
        script = forge_rules.translate(
            spell(f"This spell deals {n} damage to any target. Scry 1.")
        )
        assert f"NumDmg$ {n}" in script[0] and "ValidTgts$ Any" in script[0]
        assert script[1] == "SVar:Look:DB$ Scry | ScryNum$ 1"
    loot = forge_rules.translate(
        spell("Draw two cards, then discard a card. Create a Spice token.", "Sorcery")
    )
    assert (
        "NumCards$ 2" in loot[0] and "DB$ Discard" in loot[1] and "@SPICE@" in loot[2]
    )
    for invalid in ("Flying", "This spell deals 20 damage to any target. Scry 1.", ""):
        with pytest.raises(ValueError):
            forge_rules.translate(spell(invalid))


def test_optional_cost_and_dependent_clauses():
    cost = "As an additional cost to cast this spell, you may sacrifice an artifact."
    effect = "Target creature gets -2/-2 until end of turn. If the additional cost was paid, it gets -4/-4 until end of turn instead."
    script = forge_rules.translate(spell(cost + "\n" + effect))
    assert "Sac<1/Artifact>" in script[0]
    assert "NumAtt$ -X | NumDef$ -X" in script[1]
    assert script[2].endswith("OptionalGenericCostPaid.4.2")
    for text in (cost, effect, effect + "\n" + cost):
        with pytest.raises(ValueError):
            forge_rules.translate(spell(text))


def test_land_vehicle_and_aura_frames():
    land = spell(
        "This land enters tapped unless you pay 2 life.\n{T}: Add {B} or {R}.", "Land"
    )
    land["mana_cost"] = ""
    script = forge_rules.translate(land)
    assert "PayLife<2>" in script[1] and "Combo B R" in script[2]
    with pytest.raises(ValueError):
        forge_rules.translate(
            {**land, "oracle_text": land["oracle_text"] + "\nUnknown."}
        )
    vehicle = creature("Trample\nCrew 2", type_line="Artifact — Vehicle")
    assert forge_rules.translate(vehicle) == ["K:Trample", "K:Crew:2"]
    aura = spell(
        "Enchant creature\nEnchanted creature loses all abilities and can't attack or block.",
        "Enchantment — Aura",
    )
    script = forge_rules.translate(aura)
    assert "K:Enchant:Creature" in script and any("CantAttack" in s for s in script)
    with pytest.raises(ValueError):
        forge_rules.translate({**aura, "type_line": "Instant"})


def test_reused_name_uses_new_effect_and_fails_closed_on_unknown_line(
    tmp_path, monkeypatch
):
    cards = tmp_path / "cards.json"
    profile = tmp_path / "profile.json"
    profile.write_text(json.dumps({"arrakis": {"spice": SPICE}}))
    rows = [
        dict(
            spell(
                "At the beginning of your upkeep, draw a card, then discard a card.",
                "Enchantment",
            ),
            name="Mist Current",
            collector_number="067",
        ),
        creature(
            "When this creature enters, create a 1/1 red Goblin creature token.",
            collector_number="085",
        ),
        dict(reviewed_cards()["Check the Bearings"], collector_number="002"),
    ]
    cards.write_text(json.dumps({"data": rows}))

    def pod(source, seed):
        return [
            {
                "seat": n,
                "colors": "UG",
                "basics": {"U": 17},
                "picks": [
                    {"name": c["name"], "main": True}
                    for c in source
                    for _ in range(7 if c["name"] == "Hill Scout" else 8)
                ],
            }
            for n in range(1, 9)
        ]

    monkeypatch.setattr(forge_draft, "pod", pod)
    out = tmp_path / "export"
    args = {"suite": "draft", "draft_seed": 42, "seats": [1, 2]}
    with pytest.raises(ValueError):
        export(cards, profile, out, **args)
    assert not out.exists()
    assert audit_draft(cards, profile, 42)["fully_covered_decks"] == 0
    m = export(cards, profile, out, translate=True, **args)
    assert m["translated"] == ["Hill Scout", "Mist Current"]
    assert m["translation"]["variants"] == ["Mist Current"]
    assert m["translation"]["pinned"] == ["Check the Bearings"]
    script = next((out / ".forge/custom/cards").glob("*_067.txt")).read_text()
    assert (
        "Types:Enchantment" in script
        and "Phase$ Upkeep" in script
        and "SP$ Counter" not in script
    )
    assert (
        next((out / ".forge/custom/tokens").glob("*_goblin.txt")).read_text()
        == forge_rules.GOBLIN
    )
    assert run_forge.draft_coverage(cards, m, 42) == audit_draft(
        cards, profile, 42, translate=True
    )
    rows[0]["oracle_text"] += "\nUnknown effect."
    cards.write_text(json.dumps({"data": rows}))
    with pytest.raises(ValueError, match="Unsupported draft designs.*Mist Current"):
        export(cards, profile, tmp_path / "variant", translate=True, **args)
    rows[0]["oracle_text"] = forge_rules.UPKEEP_LOOT
    rows[1]["oracle_text"] += "\nThis clause has no translation."
    cards.write_text(json.dumps({"data": rows}))
    blocked = tmp_path / "blocked"
    with pytest.raises(ValueError, match="Hill Scout"):
        export(cards, profile, blocked, translate=True, **args)
    assert not blocked.exists()
    audit = tmp_path / "audit"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "run_forge",
            str(cards),
            "--profile",
            str(profile),
            "--out",
            str(audit),
            "--suite",
            "draft",
            "--draft-seed",
            "42",
            "--audit-only",
            "--translate",
        ],
    )
    run_forge.main()
    report = json.loads((audit / "draft-coverage.json").read_text())
    assert report["missing_copies"] == {"Hill Scout": 56}
    assert "Hill Scout" in report["translation"]["unsupported"]
    assert not (audit / ".forge").exists()
