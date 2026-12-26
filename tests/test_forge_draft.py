"""Exercise the draft bridge with the existing drafter, without requiring Java."""

import json
import sys
from collections import Counter

import pytest

from generation import forge_draft
from generation.arrakis import as_slot
from generation.forge_adapter import (
    BASICS,
    PAIR_SCRIPTS,
    SCRIPTS,
    SPICE,
    draft_coverage,
    export,
    reviewed_cards,
)
from generation.forge_pairs import LANDS
from scripts import run_forge


@pytest.fixture
def pool_files(tmp_path):
    rows = list(reviewed_cards("draft").values())
    # Include one unreviewed design to distinguish picks from main-deck cards.
    rows.append({**rows[0], "name": "Untranslated", "rarity": "mythic"})
    for i, card in enumerate(rows, 1):
        slot = as_slot(card)
        card.update(
            collector_number=f"{i:03}",
            colors=slot["colors"],
            cmc=slot["cmc"],
            is_signpost=len(slot["colors"]) == 2,
        )
    cards = tmp_path / "cards.json"
    cards.write_text(json.dumps({"data": rows}))
    profile = tmp_path / "profile.json"
    profile.write_text(json.dumps({"arrakis": {"spice": SPICE}}))
    return cards, profile, tmp_path / "draft"


def test_draft_export_preserves_picks_and_mana(pool_files, monkeypatch):
    cards, profile, out = pool_files
    pod = forge_draft.pod(json.loads(cards.read_text())["data"], 42)
    # Use a pair with different mana bases, and keep the requested order.
    seats = [
        s["seat"]
        for s in pod
        if not any(p["main"] and p["name"] == "Untranslated" for p in s["picks"])
    ]
    seats = seats[-2:][::-1]
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "run_forge",
            str(cards),
            "--profile",
            str(profile),
            "--out",
            str(out),
            "--suite",
            "draft",
            "--draft-seed",
            "42",
            "--seats",
            *map(str, seats),
        ],
    )
    run_forge.main()
    m = json.loads((out / "manifest.json").read_text())
    assert m["matchups"] == [[f"Seat{i}" for i in seats]]
    assert m["draft"]["seed"] == 42
    assert m["cards"].keys() == set().union(*m["decks"].values()) - BASICS
    assert set(m["supported"]) == reviewed_cards("draft").keys()
    assert not (out / "matches.json").exists()
    for i in seats:
        label = f"Seat{i}"
        original = pod[i - 1]
        assert m["draft"]["seats"][label] == original
        expected = Counter(p["name"] for p in original["picks"] if p["main"])
        expected.update({LANDS[c]: n for c, n in original["basics"].items()})
        assert expected.total() == 40 and m["decks"][label] == expected
        deck = (
            (out / ".forge/decks/constructed" / f"{label}.dck")
            .read_text()
            .splitlines()[3:]
        )
        assert sorted(deck) == sorted(
            f"{n} {name}"
            if name in BASICS
            else f"{n} {name} {m['edition']}|{m['edition']}"
            for name, n in expected.items()
        )
    audit = json.loads((out / "draft-coverage.json").read_text())
    assert audit == draft_coverage(cards, m, 42)
    assert set(audit["missing_copies"]) <= {"Untranslated"}
    assert all(not audit["seats"][i - 1]["missing"] for i in seats)


@pytest.mark.parametrize(
    "seats,seed",
    [
        (None, 42),
        ([1, 1], 42),
        ([0, 8], 42),
        ([1, 9], 42),
        ([6, 8], None),
        ([6, 8], -1),
    ],
)
def test_invalid_draft_request_does_not_export(pool_files, seats, seed):
    with pytest.raises(ValueError, match="draft seed"):
        export(*pool_files, suite="draft", draft_seed=seed, seats=seats)
    assert not pool_files[2].exists()


@pytest.mark.parametrize("mode", ["unknown", "variant", "short", "sideboard"])
def test_never_substitute_for_missing_cards(pool_files, monkeypatch, mode):
    cards, _, out = pool_files
    data = json.loads(cards.read_text())
    if mode == "variant":
        next(c for c in data["data"] if c["name"] == "Ivory Angel")["oracle_text"] = (
            "Draw a card."
        )
        cards.write_text(json.dumps(data))

    def draft(rows, seed):
        return [
            {
                "seat": i,
                "basics": {"W": 16 if mode == "short" else 17},
                "picks": [{"name": "Ivory Angel", "main": True}] * 22
                + [
                    {"name": "Untranslated", "main": mode == "unknown"},
                    {"name": "Fell Fiend", "main": mode != "unknown"},
                ],
            }
            for i in (6, 8)
        ]

    monkeypatch.setattr(forge_draft, "pod", draft)
    if mode == "sideboard":
        m = export(*pool_files, suite="draft", draft_seed=42, seats=[6, 8])
        assert "Untranslated" not in m["cards"]
        soldier = m["edition"].lower() + "_soldier"
        assert (
            out / ".forge/custom/tokens" / f"{soldier}.txt"
        ).read_text() == forge_draft.SOLDIER
        assert (
            soldier
            in (out / ".forge/custom/editions" / (m["edition"] + ".txt")).read_text()
        )
        assert any(
            soldier in f.read_text()
            for f in (out / ".forge/custom/cards").glob("*.txt")
        )
        return
    with pytest.raises(
        ValueError,
        match={
            "unknown": "Untranslated",
            "variant": "Ivory Angel",
            "short": "Incomplete",
        }[mode],
    ):
        export(*pool_files, suite="draft", draft_seed=42, seats=[6, 8])
    assert not out.exists()


def test_new_design_lines_and_shared_effects():
    designs = reviewed_cards("draft")
    scripts = {
        k: forge_draft.translate(c)
        for k, c in designs.items()
        if k not in SCRIPTS and k not in PAIR_SCRIPTS
    }
    assert len(scripts) == 72
    assert sum(line.startswith("T:") for line in scripts["Ivory Angel"]) == 2
    assert sum("SubAbility$ Stun" in line for line in scripts["Frost Weaver"]) == 2
    assert scripts["Frost Weaver"].count(forge_draft.STUN) == 1
    assert "K:Ward:1" in scripts["Arcane Invoker"]
    with pytest.raises(ValueError, match="Unsupported Forge ability"):
        forge_draft.translate(
            {"name": "Changed", "oracle_text": "Flying\nDraw seven cards."}
        )


def test_results_cannot_swap_numbered_seats():
    log = "Game Result: Game 1 ended in 712 ms. Ai(2)-Seat8 has won!"
    assert run_forge.parse_results(log, ["Seat6", "Seat8"], 1) == ["Seat8"]
    with pytest.raises(ValueError, match="Unexpected"):
        run_forge.parse_results(log, ["Seat8", "Seat6"], 1)


def test_full_pod_preserves_eight_decks_and_schedule(pool_files, monkeypatch):
    cards, profile, out = pool_files
    rows = json.loads(cards.read_text())["data"]
    rows = [c for c in rows if c["name"] != "Untranslated"]
    cards.write_text(json.dumps({"data": rows}))
    original = forge_draft.pod(rows, 42)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "run_forge",
            str(cards),
            "--profile",
            str(profile),
            "--out",
            str(out),
            "--suite",
            "draft",
            "--draft-seed",
            "42",
            "--all-seats",
        ],
    )
    run_forge.main()
    m = json.loads((out / "manifest.json").read_text())
    assert m["matchups"] == [[f"Seat{i}", f"Seat{i + 1}"] for i in range(1, 9, 2)]
    assert len(m["decks"]) == 8
    for seat in original:
        label = f"Seat{seat['seat']}"
        assert m["draft"]["seats"][label] == seat
        counts = Counter(p["name"] for p in seat["picks"] if p["main"])
        counts.update({LANDS[c]: n for c, n in seat["basics"].items()})
        assert counts.total() == 40 and m["decks"][label] == counts
    audit = json.loads((out / "draft-coverage.json").read_text())
    assert audit["fully_covered_decks"] == 8 and not audit["missing_copies"]
    run_forge.verify(out, m)
    assert not (out / "matches.json").exists()


def test_all_seats_require_every_main_deck_and_register_tokens(pool_files, monkeypatch):
    def draft(rows, seed):
        return [
            {
                "seat": i,
                "basics": {"W": 17},
                "picks": [{"name": "Shelter Detail", "main": True}] * 22
                + [
                    {
                        "name": "Volcanic Astrolabe"
                        if i < 8 or seed == 1
                        else "Untranslated",
                        "main": True,
                    }
                ],
            }
            for i in range(1, 9)
        ]

    monkeypatch.setattr(forge_draft, "pod", draft)
    with pytest.raises(ValueError, match="Untranslated"):
        export(*pool_files, suite="draft", draft_seed=0, seats=range(1, 9))
    out = pool_files[2]
    assert not out.exists()
    m = export(*pool_files, suite="draft", draft_seed=1, seats=range(1, 9))
    custom = out / ".forge/custom"
    edition = (custom / "editions" / (m["edition"] + ".txt")).read_text()
    scripts = "\n".join(f.read_text() for f in (custom / "cards").glob("*.txt"))
    for kind in ("thopter", "soldier"):
        key = m["edition"].lower() + "_" + kind
        assert key in edition and key in scripts
        assert (custom / "tokens" / (key + ".txt")).is_file()
    assert "@" not in scripts


def test_audit_variants_without_export_or_java(pool_files, monkeypatch):
    cards, profile, out = pool_files
    data = json.loads(cards.read_text())
    next(row for row in data["data"] if row["name"] == "Mist Current")[
        "oracle_text"
    ] = "Draw a card."
    cards.write_text(json.dumps(data))
    monkeypatch.setattr(run_forge, "run", lambda *args: pytest.fail("launched engine"))
    monkeypatch.setattr(
        run_forge, "export", lambda *args, **kwargs: pytest.fail("exported decks")
    )
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "run_forge",
            str(cards),
            "--profile",
            str(profile),
            "--out",
            str(out),
            "--suite",
            "draft",
            "--draft-seed",
            "0",
            "--audit-only",
        ],
    )
    run_forge.main()
    report = json.loads((out / "draft-coverage.json").read_text())
    assert report["variants"] == ["Mist Current"]
    assert set(report["missing_copies"]) <= {"Mist Current", "Untranslated"}
    assert not (out / ".forge").exists()


@pytest.mark.parametrize(
    "extra",
    [
        ["--seats", "1", "2", "--all-seats"],
        ["--audit-only", "--all-seats"],
        ["--audit-only", "--jar", "fake.jar", "--jdk", "fake"],
    ],
)
def test_reject_conflicting_draft_modes(pool_files, monkeypatch, extra):
    cards, profile, out = pool_files
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "run_forge",
            str(cards),
            "--profile",
            str(profile),
            "--out",
            str(out),
            "--suite",
            "draft",
            "--draft-seed",
            "42",
            *extra,
        ],
    )
    with pytest.raises(SystemExit) as exc:
        run_forge.main()
    assert exc.value.code == 2 and not out.exists()


def test_composed_effects_resolve_references():
    translated = {
        name: forge_draft.translate(card)
        for name, card in reviewed_cards("draft").items()
        if name not in SCRIPTS and name not in PAIR_SCRIPTS
    }
    assert {name for name, script in translated.items() if not script} == {
        "Aegis Warden",
        "Pyre Outrider",
    }
    assert translated["Azure Scourge"][:2] == ["K:Flying", "K:Deathtouch"]
    assert translated["Azure Scourge"].count(forge_draft.STUN) == 1
    for name, script in translated.items():
        defined = [s.split(":")[1] for s in script if s.startswith("SVar:")]
        assert len(defined) == len(set(defined)), name
        for line in script:
            for part in line.split(" | "):
                if part.startswith(
                    ("SubAbility$ ", "Execute$ ", "CheckSVar$ ", "StaticAbilities$ ")
                ):
                    assert part.split("$ ")[1] in defined, (name, part)
