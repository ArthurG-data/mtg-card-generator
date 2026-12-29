import json
from collections import Counter
from pathlib import Path

import pytest

from scripts import audit_trigger_mix as audit
from scripts import own_triggers as own
from scripts import paragraph_bank as bank
from scripts import trigger_mix as mix
from scripts.creature_ability_counts import describe
from scripts.trigger_mix_figures import figures

ROOT = Path(__file__).resolve().parents[1]
ENTERS = "when this creature enters, target creature can't block this turn."
ATTACKS = "whenever this creature attacks, it gets +2/+0 until end of turn."
DIES = "when this creature dies, target player mills two cards."
SPELL = "whenever you cast a noncreature spell, untap this creature."
COST = "{1}{r}: this creature gets +1/+0 until end of turn."
PUMP = "{2}: this creature gets +0/+1 until end of turn."
STATIC = "this creature can't block."
MENACE = "this creature can't be blocked except by two or more creatures."
UPKEEP = "at the beginning of your upkeep, you gain 1 life."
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
    return mix.Mix(rows, *collected(rows))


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
    return json.loads((ROOT / "data/trigger_mix_v1.json").read_bytes())


def test_roles_name_each_paragraph():
    text = f"{ENTERS}\n{STATIC}\n{COST}\n{ATTACKS}\n{DIES}\n{SPELL}"

    assert mix.roles(text) == [
        "enters",
        mix.STATIC,
        "activated",
        "attacks",
        "dies",
        "event",
    ]


def test_roles_skip_keyword_lines_and_leave_other_triggers_without_a_role():
    assert mix.roles("flying\n" + UPKEEP + "\n" + STATIC) == [None, mix.STATIC]
    assert mix.roles("") == []


def test_every_role_has_a_timing_in_the_collection():
    allowed = {at for timings in mix.TIMINGS.values() for at in timings}

    assert allowed == {mix.ENTERS, *mix.ROLES}
    assert mix.TAGS == {
        "enters": "self_etb",
        "attacks": "attack",
        "dies": "dies",
        "event": "other_etb",
        "activated": "activated",
    }


def test_table_counts_the_roles_beside_the_entry_trigger():
    rows = [
        printed(STATIC),
        printed(COST),
        printed(COST, color="G"),
        printed(ENTERS + "\n" + ATTACKS),
        printed(STATIC + "\n" + COST),
        printed(ENTERS),
        printed(""),
    ]

    table = mix.Table(rows)

    assert table.pool[1, False] == {(mix.STATIC,): 1, ("activated",): 2}
    assert table.local[(1, False), "G"] == {("activated",): 1}
    assert table.pool[2, True] == {("attacks",): 1}
    assert table.pool[2, False] == {(mix.STATIC, "activated"): 1}
    assert set(table.pool) == {(1, False), (2, True), (2, False)}
    assert not table.left_out


def test_table_leaves_out_what_it_cannot_name():
    rows = [
        printed(UPKEEP),
        printed(ENTERS + "\n" + ENTERS),
        printed(STATIC + "\n" + UPKEEP),
        printed(STATIC + "\n" + COST + "\n" + UPKEEP),
    ]

    table = mix.Table(rows)

    assert table.left_out == {
        "a paragraph without a role": 2,
        "too few paragraphs beside the entry trigger": 1,
    }
    assert table.pool[2, False] == {(mix.STATIC, "activated"): 1}


def test_table_shares_count_paragraphs():
    table = mix.Table([printed(STATIC + "\n" + COST), printed(STATIC + "\n" + MENACE)])

    found = table.shares((2, False))

    assert found[mix.STATIC] == 75
    assert found["activated"] == 25
    assert found["dies"] == 0
    assert mix.Table([]).shares((1, False))["attacks"] == 0


def test_table_draw_leans_to_the_colour_and_repeats():
    rows = [printed(STATIC, color="R")] * 200 + [printed(COST, color="G")] * 200
    table = mix.Table(rows)

    red = Counter(table.draw((1, False), "R", f"1:{i}") for i in range(200))
    again = Counter(table.draw((1, False), "R", f"1:{i}") for i in range(200))
    green = Counter(table.draw((1, False), "G", f"1:{i}") for i in range(200))

    assert red == again
    assert red[(mix.STATIC,)] > 170
    assert green[("activated",)] > 170
    assert 0 < red[("activated",)]


def test_table_draw_leaves_out_barred_roles():
    rows = [printed(ATTACKS)] * 50 + [printed(STATIC), printed(STATIC + "\n" + ATTACKS)]
    table = mix.Table(rows)

    free = {table.draw((1, False), "R", f"1:{i}") for i in range(40)}
    held = {table.draw((1, False), "R", f"1:{i}", {"attacks"}) for i in range(40)}

    assert ("attacks",) in free
    assert held == {(mix.STATIC,)}


def test_barred_follows_the_generators_keyword_rule():
    assert mix.barred(slot(keywords=("Defender", "Flying"))) == {"attacks"}
    assert mix.barred(slot(keywords=("Flying",))) == set()


def test_rewrite_gives_a_defender_no_attack_trigger():
    source = made([printed(ATTACKS)] * 50 + [printed(STATIC)])
    card = slot("Defender", keywords=("Defender",))
    changed = dict(card, oracle_text="Defender\n" + bank.printed_case(COST))

    for i in range(20):
        result = source.rewrite(card, changed, (1, False), f"1:{i}")
        assert result["oracle_text"].splitlines() == [
            "Defender",
            bank.printed_case(STATIC),
        ]
    assert source.status["creatures with a barred role"] == 20
    assert made([printed(ATTACKS)]).rewrite(card, changed, (1, False), "1:1") == changed


def test_pick_skips_a_paragraph_the_card_already_has():
    source = own.Own(*collected([printed(COST), printed(PUMP)]))
    first, second = bank.printed_case(COST), bank.printed_case(PUMP)

    assert {source.pick(slot(), "activated", f"1:{i}") for i in range(30)} == {
        first,
        second,
    }
    assert {source.pick(slot(), "activated", f"1:{i}", [first]) for i in range(30)} == {
        second
    }
    assert source.pick(slot(), "activated", "1:1", [first, second]) is None


def test_pick_draws_static_rules_with_the_wider_timings():
    found, kept = collected([printed(STATIC)])

    assert own.Own(found, kept).pick(slot(), mix.STATIC, "1:1") is None
    assert own.Own(found, kept, mix.TIMINGS).pick(
        slot(), mix.STATIC, "1:1"
    ) == bank.printed_case(STATIC)


def test_rewrite_leaves_a_creature_without_paragraphs_alone():
    source = made([printed(STATIC)])
    card = slot()

    assert source.rewrite(card, card, (0, False), "1:1") is card
    assert not source.status


def test_rewrite_draws_the_roles_and_then_the_paragraphs():
    source = made([printed(STATIC)])
    line = "Whenever this creature attacks, each opponent loses 1 life."
    card = slot("Haste\n" + line, keywords=("Haste",), abilities=("attack",))

    result = source.rewrite(card, card, (1, False), "1:1")

    assert result["oracle_text"].splitlines() == ["Haste", bank.printed_case(STATIC)]
    assert result["abilities"] == []
    assert source.status == {
        "creatures": 1,
        "tags dropped": 0,
        "creatures with a barred role": 0,
    }
    assert source.drawn[1, False] == {mix.STATIC: 1}


def test_rewrite_writes_the_entry_trigger_the_redraw_writes():
    rows = [printed(ENTERS), printed(ENTERS + "\n" + COST), printed(MENACE, mv=3)]
    source = made(rows)
    card = slot(PING, abilities=("self_etb",))
    changed = dict(card, oracle_text=PING + "\n" + bank.printed_case(MENACE))

    result = source.rewrite(card, changed, (2, True), "1:1")
    redrawn = own.Own(*collected(rows)).redraw(card, changed, (2, True), "1:1")

    assert result["oracle_text"].splitlines() == [
        bank.printed_case(ENTERS),
        bank.printed_case(COST),
    ]
    assert redrawn["oracle_text"].splitlines()[0] == bank.printed_case(ENTERS)
    assert result["abilities"] == ["self_etb", "activated"]


def test_rewrite_does_not_write_one_paragraph_twice():
    rows = [printed(COST + "\n" + PUMP)]
    source = made(rows)
    card = slot()

    result = source.rewrite(card, card, (2, False), "1:1")

    assert sorted(result["oracle_text"].splitlines()) == sorted(
        (bank.printed_case(COST), bank.printed_case(PUMP))
    )
    assert result["abilities"] == ["activated"]
    assert source.status["tags dropped"] == 0


def test_rewrite_keeps_the_redraw_when_a_role_has_no_paragraph():
    rows = [printed(STATIC + "\n" + MENACE), printed(ENTERS)]
    source = mix.Mix(rows, *collected([printed(STATIC), printed(ENTERS)]))
    card = slot(PING, abilities=("self_etb",))
    changed = dict(card, oracle_text=PING + "\n" + bank.printed_case(COST))
    plain = slot()
    fills = "\n".join((bank.printed_case(COST), bank.printed_case(PUMP)))

    kept = source.rewrite(plain, dict(plain, oracle_text=fills), (2, False), "1:1")

    assert kept["oracle_text"] == fills
    assert source.status["kept the redraw"] == 1
    assert source.status["creatures"] == 0
    assert source.rewrite(card, changed, (1, True), "1:2")["oracle_text"] == (
        bank.printed_case(ENTERS)
    )


def test_rewrite_drops_a_tag_the_text_no_longer_shows():
    upkeep_like = "whenever you gain life, untap this creature."
    source = made([printed(upkeep_like)])
    card = slot()

    result = source.rewrite(card, card, (1, False), "1:1")

    assert result["oracle_text"] == bank.printed_case(upkeep_like)
    assert result["abilities"] == []
    assert source.status["tags dropped"] == 1


def row(seed, key, *names):
    return (seed, key, set(names))


def test_census_reports_three_variants_and_two_changes():
    cell = ("R", 2, "common")
    reference = [row("AAA", cell, "x") for _ in range(3)] + [
        row("BBB", cell) for _ in range(3)
    ]
    rows = {
        audit.BANK: [row(1, cell, "x"), row(1, cell, "x"), row(2, cell, "x")],
        audit.OWN: [row(1, cell, "x"), row(1, cell), row(2, cell, "x")],
        audit.MIX: [row(1, cell), row(1, cell), row(2, cell, "x")],
    }

    found, matched = audit.census(reference, rows)

    assert matched["generated"] == 3
    assert found["x"]["printed"] == 50
    assert [round(found["x"][m], 1) for m in audit.TRIO] == [100, 66.7, 33.3]
    assert found["x"]["change"][0] == pytest.approx(-66.667, abs=0.01)
    assert found["x"]["step"][0] == pytest.approx(-33.333, abs=0.01)
    assert found["x"]["mix_gap"][0] == pytest.approx(-16.667, abs=0.01)


def test_unmatched_counts_every_printed_creature():
    reference = [
        row("AAA", 1, "x", "y"),
        row("AAA", 2, "x"),
        row("BBB", 3),
        row("BBB", 4),
    ]

    assert audit.unmatched(reference, ["x", "y", "z"]) == {"x": 50, "y": 25, "z": 0}


def test_selection_compares_kept_paragraphs_with_all_printed_ones():
    haste = "{r}: this creature gains haste until end of turn."
    found, kept = collected(
        [printed(COST), printed(PUMP), printed(haste), printed(DIES)]
    )
    source = own.Own(found, kept[:1] + kept[3:], mix.TIMINGS)

    result = audit.selection(source)

    assert set(result) == {"enters", "static", "activated", "attacks", "dies", "event"}
    assert result["activated"] == {
        "collected": 3,
        "kept": 1,
        "boost_collected": pytest.approx(66.7),
        "boost_kept": 100,
        "keyword_collected": pytest.approx(33.3),
        "keyword_kept": 0,
    }
    assert result["dies"]["boost_kept"] == 0
    assert result["static"] == {
        "collected": 0,
        "kept": 0,
        "boost_collected": 0,
        "boost_kept": 0,
        "keyword_collected": 0,
        "keyword_kept": 0,
    }


def test_listed_takes_kinds_common_anywhere():
    def kind(printed_, *rates):
        return {"printed": printed_, **dict(zip(audit.TRIO, rates, strict=True))}

    found = {
        "effect: a": kind(1, 1, 1, 6),
        "effect: b": kind(9, 0, 0, 0),
        "effect: c": kind(1, 1, 1, 1),
        "effect: any": kind(50, 50, 50, 50),
    }

    assert audit.listed(found) == ["effect: b", "effect: a"]


def test_shares_count_the_paragraphs_beside_the_entry_trigger():
    texts = [ENTERS + "\n" + STATIC, COST, UPKEEP, "flying"]

    found = audit.shares(texts)

    assert found["paragraphs"] == 3
    assert found["static"] == pytest.approx(33.3)
    assert found["activated"] == pytest.approx(33.3)
    assert found["none"] == pytest.approx(33.3)
    assert found["attacks"] == 0
    assert audit.shares([])["paragraphs"] == 1


def test_draws_report_each_role():
    status = Counter(
        {
            f"{mix.STATIC}: drawn": 5,
            f"{mix.STATIC}: printed in another colour": 2,
            "dies: no paragraph fits": 3,
        }
    )

    found = audit.draws(status)

    assert set(found) == {"enters", "static", "activated", "attacks", "dies", "event"}
    assert found["static"] == {
        "paragraphs": 5,
        "drawn": 5,
        "no paragraph fits": 0,
        "no paragraph near the mana value": 0,
        "printed in another colour": 2,
    }
    assert found["dies"]["paragraphs"] == 3


def test_roles_report_what_print_has_and_what_was_drawn():
    source = made([printed(STATIC), printed(COST), printed(COST)])
    card = slot()
    for i in range(20):
        source.rewrite(card, card, (1, False), f"1:{i}")

    found = audit.roles(source)

    assert set(found) == set(audit.STATES.values())
    one = found["one paragraph"]
    assert one["printed_creatures"] == 3
    assert one["printed"]["activated"] == pytest.approx(66.7)
    assert one["drawn_paragraphs"] == 20
    assert one["drawn"]["static"] + one["drawn"]["activated"] == pytest.approx(100)
    assert one["top"][0] == {"roles": ["activated"], "creatures": 2}
    assert found["two or more paragraphs"]["printed_creatures"] == 0


def test_examples_show_what_the_draw_changed():
    def sample(seed, own_, mix_):
        texts = {audit.BANK: "a", audit.OWN: own_, audit.MIX: mix_}
        return {
            "seed": seed,
            "cost": "{R}",
            "text": texts,
            "body": {m: [1, 1] for m in texts},
        }

    found = audit.examples(
        [sample(1, "b", "b"), sample(2, "b", "c")]
        + [sample(3, "b", "d")] * audit.EXAMPLES
    )

    assert len(found) == audit.EXAMPLES
    assert found[0]["seed"] == 2
    assert (found[0]["bank"], found[0]["own"], found[0]["mix"]) == ("a", "b", "c")
    assert found[0]["mix_body"] == [1, 1]


def test_saved_table_and_draws_add_up(saved):
    table = saved["table"]

    assert table["window"] == [bank.WINDOW, 2023]
    assert set(table["states"]) == set(audit.STATES.values())
    for state in table["states"].values():
        assert sum(state["printed"].values()) == pytest.approx(100, abs=0.3)
        assert sum(state["drawn"].values()) == pytest.approx(100, abs=0.3)
        assert state["top"][0]["creatures"] <= state["printed_creatures"]
    drawn = sum(v["drawn_paragraphs"] for v in table["states"].values())
    made_ = saved["mix"]
    beside = sum(v["drawn"] for k, v in made_["draws"].items() if k != "enters")
    assert drawn <= beside
    assert (
        made_["creatures"] + made_["kept_the_redraw"]
        >= (saved["samples"]["rewritten"]["from_own"])
    )
    assert set(saved["written"]) == {"earlier", "printed", *audit.TRIO}
    assert set(saved["selection"]) == set(made_["draws"])
    for found in saved["kinds"].values():
        assert 0 <= found["earlier"] <= 100
        assert 0 <= found["later"] <= 100


def test_saved_rates_match_the_last_study(saved):
    last = json.loads((ROOT / "data/own_triggers_v1.json").read_bytes())

    assert saved["samples"]["matched"] == last["samples"]["matched"]
    assert saved["own"]["paragraphs"] == last["own"]["paragraphs"]
    for name, found in last["kinds"].items():
        now = saved["kinds"][name]
        assert now["printed"] == found["printed"], name
        for m in (audit.BANK, audit.OWN):
            assert now[m] == found[m], name
            assert now[f"{m}_gap"] == found[f"{m}_gap"], name


def test_saved_decision_follows_the_saved_rates(saved):
    status = {"valid": True, "read back": saved["unread"][audit.MIX] == 0}

    again = audit.owned.decide(
        saved["kinds"],
        saved["repeated_text"]["change"],
        status,
        audit.PAIR,
        audit.TARGETS,
    )

    assert again == saved["decision"]
    assert saved["listed"] == audit.listed(saved["kinds"])
    assert set(saved["decision"]["targets"]) == set(audit.TARGETS)
    assert saved["unread"][audit.MIX] == 0


def test_saved_examples_differ_from_the_redraw(saved):
    assert saved["examples"]
    for found in saved["examples"]:
        assert found["own"] != found["mix"]
        assert describe(found["own"]).state == describe(found["mix"]).state


def test_figures_rebuild_from_the_saved_results(tmp_path):
    for made_ in figures(tmp_path):
        assert (
            made_.read_bytes()
            == (ROOT / "docs/distributions" / made_.name).read_bytes()
        )
