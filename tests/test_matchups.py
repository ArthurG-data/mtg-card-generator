import json
import sys
from collections import Counter

import pytest

from generation.arrakis import TEMPLATE, as_slot
from generation.draft_feedback import EXTRA
from generation.draft_matchups import run, summarize, tables
from generation.draft_simulation import Pool
from generation.draft_simulation import run as draft_report
from generation.expedition import (
    BASICS,
    LIMIT,
    Card,
    Side,
    Unit,
    clash,
    compile_card,
    pay,
    play,
)
from scripts import simulate_matchups


@pytest.fixture(scope="module")
def pool():
    designs = json.loads(TEMPLATE.read_bytes())["cards"]
    designs.extend(json.loads(EXTRA.read_bytes()))
    designs.append({**designs[0], "name": "Test mythic", "rarity": "mythic"})
    return Pool(
        [
            {**c, **as_slot(c), "is_signpost": len(as_slot(c)["colors"]) == 2}
            for c in designs
        ]
    )


def spell(text):
    return compile_card(
        {
            "name": "Test",
            "mana_cost": "{1}",
            "cmc": 1,
            "type_line": "Sorcery",
            "oracle_text": text,
        }
    )


def test_color_costs_and_tapped_sources():
    assert pay((3, 16), (1, 2), 2) is None
    assert pay((3, 5), (1, 2), 2) == ()
    assert pay((1, 2, 3), (1,), 2) == (3,)
    dual = Card("dual", source=3, tapped=True)
    unit = Card("Scout", cost=1, pips=(1,), power=2, health=1)
    a, b = Side([], hand=[dual, unit]), Side([])
    a.deploy(b)
    assert not a.board and a.lands == [3]
    a.deploy(b)
    assert a.board[0].card == unit and not a.hand


def test_exact_entry_rules_and_no_free_activated_effects(pool):
    signs = [compile_card(c) for c in pool.cards if c["is_signpost"]]
    assert len(signs) == 10
    assert all((c.triggers or c.effects) and not c.skipped for c in signs)
    for text in [
        "{T}: Draw a card.",
        "Whenever this creature dies, draw two cards.",
        "If you control a permanent named Spice, draw a card.",
        "At the beginning of your upkeep, draw a card.",
    ]:
        c = spell(text)
        assert c.inert and c.skipped
    assert spell(
        "Draw two cards, then discard a card. Create a Spice token."
    ).effects == (("draw", 2, 0), ("discard", 1, 0), ("supply", 1, 0))


def test_land_payoffs_and_survey_conserve_cards(pool):
    named = {c["name"]: compile_card(c) for c in pool.cards}
    a, b = (
        Side([BASICS[1], Card("other"), BASICS[2], Card("one"), Card("two")]),
        Side([]),
    )
    a.resolve(named["Dew Basin Planner"], b)
    a.land(BASICS[4])
    a.resolve(named["Floodplain Ranger"], b)
    assert a.lands == [16, 4] and a.land_count == 2 and a.library[-1] == BASICS[1]
    assert sum(u.growth for u in a.board) == 1
    assert len(a.library) == 4


def test_temporary_guard_and_simultaneous_attrition():
    unit = Card("scout", power=2, health=2)
    a, b = Side([], board=[Unit(unit, guard=1)]), Side([], board=[Unit(unit)])
    clash(a, b)
    assert not b.board and b.discard == [unit]
    assert a.board[0].hp == 1 and a.board[0].guard == 0
    clash(a, b)
    assert (a.progress, b.progress) == (2, 0)


def test_flight_reach_and_death():
    bird = Card(
        "bird",
        power=2,
        health=1,
        keywords=frozenset(["flying"]),
        triggers=frozenset(["death_spice"]),
    )
    scout = Card("scout", power=1, health=2)
    guard = Card("guard", power=1, health=2, keywords=frozenset(["reach"]))
    a, b = Side([], board=[Unit(bird)]), Side([], board=[Unit(scout)])
    clash(a, b)
    assert (a.progress, b.progress) == (2, 1)
    b.board = [Unit(guard)]
    clash(a, b)
    assert not a.board and not b.board and a.spice == 1


def test_spell_targets_and_recursion():
    a, b = Side([]), Side([])
    giant = Card("large", cost=6, power=6, health=6)
    small = Card("small", cost=2, power=2, health=2)
    b.board = [Unit(giant), Unit(small)]
    a.resolve(spell("Exile target creature with mana value 2 or less."), b)
    assert [u.card for u in b.board] == [giant]
    a.resolve(
        spell("This spell deals 4 damage to target creature. Create a Spice token."), b
    )
    assert b.board[0].hp == 2 and a.spice == 1
    b.discard.append(giant)
    b.resolve(
        spell(
            "Return a permanent card with mana value 2 or less from your graveyard to your hand."
        ),
        a,
    )
    assert b.hand == [small]


def test_spice_reservation_and_spending(pool):
    named = {c["name"]: compile_card(c) for c in pool.cards}
    a = Side([BASICS[0]] * 4, spice=1)
    b = Side([])
    a.resolve(named["Vault Listener"], b)
    a.deploy(b)
    assert a.spice == 1 and len(a.discard) == 1
    a.resolve(named["Quota Overseer"], b)
    a.deploy(b)
    assert a.spice == 0 and sum(u.attack for u in a.board) == 1


def test_symmetric_time_limit_and_replay():
    assert play([], []) == (0, LIMIT)
    deck = [Card("Runner", power=1, health=1)] * 10
    trace = []
    result, n = play(deck, [], trace=trace)
    assert (
        result == 1
        and len(trace) == n
        and [r["initiative"] for r in trace[:2]] == [0, 1]
    )
    assert play([], deck, first=1) == (-result, n)
    assert len(deck) == 10


def test_intervals_use_pods_and_draws_count_half():
    assert summarize({})["score"] is None
    assert summarize({1: Counter({1: 100})})["interval"] is None
    result = summarize({i: Counter({1: i % 2, -1: 1 - i % 2, 0: 1}) for i in range(40)})
    assert result["score"] == 0.5 and result["games"] == 80
    assert result["interval"][0] < 0.5 < result["interval"][1]


def test_reconstruct_same_decks_and_deals(pool):
    cards = [
        compile_card(c, int(m))
        for c, m in zip(pool.cards, pool.production, strict=True)
    ]
    _, table = next(tables(pool, cards, 2, 74))
    original = draft_report(pool, 2, 74, trace=True)["first_pod"]
    for (pair, colors, deck), seat in zip(table, original, strict=True):
        assert pair == seat["base"] and colors == seat["colors"]
        expected = Counter(c["name"] for c in seat["picks"] if c["main"])
        expected.update(seat["basics"])
        assert len(deck) == 40 and Counter(c.name for c in deck) == expected


def test_round_robin_accounting_and_cli(pool, tmp_path, monkeypatch):
    data = tmp_path / "input.json"
    out = tmp_path / "reports" / "results.json"
    data.write_text(json.dumps({"data": pool.cards}))
    monkeypatch.setattr(
        sys,
        "argv",
        ["matchups", str(data), "--pods", "2", "--compare", "--out", str(out)],
    )
    simulate_matchups.main()
    report = json.loads(out.read_text())
    assert report["keep"] == run(pool, 2, 42)["keep"]
    assert sum(c["seats"] for c in report["coverage"].values()) == 16
    for row in report["coverage"].values():
        assert sum(row["inert_copies"].values()) == row["inert"]
        assert row["inert"] + row["partial"] <= row["spells"]
    for mode in ("keep", "replace"):
        row = report[mode]
        assert row["initiative"]["games"] == 112
        assert sum(s["games"] for s in row["pairs"].values()) == 224
        assert sum(s["wins"] - s["losses"] for s in row["pairs"].values()) == 0
        for key, s in row["matchups"].items():
            reverse = "/".join(reversed(key.split("/")))
            assert s["wins"] == row["matchups"][reverse]["losses"]
    for n in (0, 1):
        kept = report["keep"]["example"]["draw_order"][n]
        assert [c for c in kept if c not in report["inert"]] == report["replace"][
            "example"
        ]["draw_order"][n]
    with pytest.raises(ValueError):
        run(pool, 0, 42)


def test_fight_requires_both_sides_and_exchanges_wounds():
    fight = spell(
        "Target creature you control fights target creature you don't control."
    )
    assert not fight.inert
    a = Side([], hand=[fight], lands=[1])
    b = Side([], board=[Unit(Card("guard", power=2, health=3))])
    a.deploy(b)
    assert a.hand == [fight]
    a.board.append(Unit(Card("ranger", power=4, health=3)))
    a.deploy(b)
    assert not a.hand and a.board[0].hp == 1 and not b.board


def test_continuous_effects_only_reward_future_events():
    a, b = Side([BASICS[1]]), Side([])
    a.land(BASICS[0])
    a.resolve(spell("Whenever a land enters under your control, you gain 2 life."), b)
    assert not a.progress
    a.land(BASICS[1])
    assert a.progress == 2
    a.resolve(
        spell(
            "Whenever a creature with power 4 or greater enters under your control, draw a card."
        ),
        b,
    )
    a.recruit(Card("Scout", power=2, health=1), b)
    assert not a.hand
    a.recruit(Card("Ranger", power=4, health=3), b)
    assert a.hand == [BASICS[1]]
