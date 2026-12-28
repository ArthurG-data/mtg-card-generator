import json
from collections import Counter
from pathlib import Path

import numpy as np
import pytest

from scripts import audit_set_mechanics as audit
from scripts.companion_mechanics import reading
from scripts.linked_creature_effects import instructions
from scripts.set_mechanics import (
    DESIGNS,
    MINIMUM,
    VOCABULARY,
    Design,
    apply,
    assign,
    check,
    design,
    host,
    keyword,
    surcharge,
)
from scripts.set_mechanics_figures import figures

ROOT = Path(__file__).resolve().parents[1]
DRAW = "When this creature enters, draw a card."
EXTRA = 0.4


def card(text, abilities=(), keywords=(), cost="{2}{U}", colors=("U",)):
    return {
        "oracle_text": text,
        "abilities": list(abilities),
        "keywords": list(keywords),
        "mana_cost": cost,
        "colors": list(colors),
    }


def use(name, *args, **kwargs):
    return apply(card(*args, **kwargs), VOCABULARY[name], EXTRA)


def test_each_design_names_known_mechanics_and_gets_five_seeds():
    assert Counter(design(s).name for s in audit.SEEDS) == {d.name: 5 for d in DESIGNS}
    for d in DESIGNS:
        assert 0 <= d.rate <= 1
        assert set(d.weights) <= set(VOCABULARY)
        assert bool(d.weights) == bool(d.rate)
    assert {n for d in DESIGNS for n in d.weights} == set(VOCABULARY)


def test_every_mechanic_has_a_domain_a_delivery_and_a_relation():
    for e in VOCABULARY.values():
        assert e.domain != "other"
        assert e.relations
        assert e.delivery == ("own line" if e.uses is None else f"{e.uses} paragraph")
        # Only a mechanic that uses a paragraph can be tied to one or hold it.
        assert (e.uses is None) == (e.relations == ("apart",))


def test_the_set_share_alone_decides_who_gets_a_mechanic():
    assert all(assign(DESIGNS[0], f"1:{i}") is None for i in range(200))
    always = Design("all", 1.0, {"plot": 3, "saddle": 2})
    names = Counter(assign(always, f"1:{i}") for i in range(2000))
    assert set(names) == {"plot", "saddle"}
    assert 0.55 < names["plot"] / 2000 < 0.65
    some = Design("some", 0.3, {"cycling": 1})
    share = sum(assign(some, f"2:{i}") is not None for i in range(4000)) / 4000
    assert 0.27 < share < 0.33
    # The same slot gets the same answer, whatever the card holds.
    assert assign(some, "2:7") == assign(some, "2:7")


def test_a_mechanic_that_stands_apart_adds_one_line_and_leaves_the_rest():
    made = use("plot", "Flying\n" + DRAW, ["self_etb", "draw"], ["Flying"])
    assert made.relation == "apart"
    assert made.card["oracle_text"] == "Flying\n" + DRAW + "\nPlot {2}{U}"
    assert made.card["abilities"] == ["self_etb", "draw"]


def test_an_unseen_mechanic_is_priced_from_the_text_before_it():
    old = "Flying\n" + DRAW
    apart = use("offspring", old, ["self_etb", "draw"], ["Flying"])
    assert (apart.priced, apart.surcharge) == (old, EXTRA)
    tied = use("disguise", old, ["self_etb", "draw"], ["Flying"])
    assert (tied.relation, tied.priced, tied.surcharge) == ("tied", old, 0.0)


def test_a_mechanic_with_earlier_designs_keeps_the_price_of_its_own_text():
    for name in ("cycling", "kicker"):
        made = use(name, DRAW, ["self_etb", "draw"])
        assert made.priced == made.card["oracle_text"]
        assert made.surcharge == 0.0
    assert {e.name for e in VOCABULARY.values() if e.known} == {"cycling", "kicker"}


def test_kicker_puts_its_condition_on_the_entry_trigger_and_keeps_the_effect():
    made = use("kicker", "Flying\n" + DRAW, ["self_etb", "draw"], ["Flying"])
    text = made.card["oracle_text"]
    assert text == (
        "Flying\nKicker {1}{U}\nWhen this creature enters, if it was kicked, draw a card."
    )
    assert made.relation == "tied"
    assert made.card["abilities"] == ["self_etb", "draw"]
    [(effect, rule)] = instructions(text)
    assert (effect, rule.when, rule.gate, rule.amount) == (
        "draw",
        "self_etb",
        "paid",
        "1",
    )
    assert reading(text).mechanics[0].relation == "linked"


def test_disguise_moves_the_trigger_and_drops_the_entry_tag():
    made = use(
        "disguise",
        "When this creature enters, you gain 3 life.",
        ["self_etb", "lifegain"],
    )
    assert made.card["oracle_text"] == (
        "Disguise {3}{U}\nWhen this creature is turned face up, you gain 3 life."
    )
    assert made.card["abilities"] == ["lifegain"]
    two = use(
        "disguise",
        DRAW + "\nWhen this creature enters, you gain 2 life.",
        ["self_etb", "draw", "lifegain"],
    )
    assert two.card["abilities"] == ["self_etb", "draw", "lifegain"]
    assert two.card["oracle_text"].count("turned face up") == 1


def test_disguise_stands_apart_when_no_entry_trigger_exists():
    made = use("disguise", "", cost="{4}", colors=())
    assert (made.relation, made.card["oracle_text"]) == ("apart", "Disguise {5}")
    assert made.surcharge == EXTRA


def test_saddle_needs_an_attack_trigger_and_keeps_its_once_a_turn_limit():
    assert use("saddle", DRAW, ["self_etb", "draw"]) == "no attack paragraph"
    old = "Whenever this creature attacks, draw a card. This ability triggers only once each turn."
    made = use("saddle", old, ["attack", "draw"])
    assert made.card["oracle_text"] == (
        "Saddle 2\nWhenever this creature attacks while saddled, draw a card. "
        "This ability triggers only once each turn."
    )
    assert made.card["abilities"] == ["attack", "draw"]


def test_exhaust_holds_an_activated_known_effect_and_drops_the_tap():
    old = "{1}{G}, {T}: Put a +1/+1 counter on this creature."
    made = use("exhaust", old, ["activated", "counters"], cost="{1}{G}", colors=["G"])
    assert made.card["oracle_text"] == (
        "Exhaust — {1}{G}: Put a +1/+1 counter on this creature."
    )
    assert (made.relation, made.priced, made.surcharge) == ("held", old, 0.0)
    assert made.card["abilities"] == ["activated", "counters"]
    assert reading(made.card["oracle_text"]).mechanics[0].relation == "carrier"


@pytest.mark.parametrize(
    "text",
    [
        "{1}{U}, {T}: Tap target creature an opponent controls.",
        "{1}{U}, {T}, Pay 1 life: Draw a card.",
        "{1}{U}, {T}: Draw a card. Activate only if you control another creature.",
        "{T}: Add {G}.",
        DRAW,
    ],
)
def test_exhaust_is_unsupported_without_a_plain_activated_known_effect(text):
    assert use("exhaust", text, ["activated"]) == "no activated paragraph"


@pytest.mark.parametrize(
    "text",
    [
        "When this creature enters, if you control another creature, draw a card.",
        "When this creature enters, you may pay {1}. If you do, draw a card.",
        "When this creature enters, you may discard a card. If you do, draw a card.",
        "When this creature dies, draw a card.",
        "",
    ],
)
def test_a_paragraph_with_its_own_prerequisite_is_not_tied(text):
    assert host(text.splitlines(), 0, "entry") is None
    assert use("kicker", text, ["draw"]) == "no entry paragraph"


def test_the_first_plain_paragraph_after_the_keyword_line_is_used():
    lines = [
        "Flying",
        "When this creature enters, if you attacked this turn, scry 1.",
        DRAW,
    ]
    assert host(lines, 1, "entry") == 2


def test_mobilize_is_unsupported_on_a_defender():
    assert use("mobilize", "Defender", keywords=["Defender"]) == "cannot attack"
    assert use("mobilize", "").card["oracle_text"] == "Mobilize 1"


def test_costs_follow_the_card():
    blue = card("", cost="{3}{U}")
    assert keyword("kicker", blue) == "Kicker {2}{U}"
    assert keyword("disguise", blue) == "Disguise {4}{U}"
    assert keyword("plot", blue) == "Plot {3}{U}"
    assert keyword("saddle", blue) == "Saddle 3"
    assert keyword("mobilize", blue) == "Mobilize 2"
    assert keyword("offspring", blue) == "Offspring {2}"
    assert keyword("disguise", card("", cost="{9}", colors=())) == "Disguise {7}"
    assert keyword("kicker", card("", cost="{U}")) == "Kicker {1}{U}"


def test_the_check_rejects_a_rule_that_does_not_read_back():
    old = card(DRAW, ["self_etb", "draw"])
    entry = VOCABULARY["kicker"]
    lost = dict(
        old,
        oracle_text="Kicker {1}{U}\nWhen this creature enters, if it was kicked, scry 1.",
    )
    with pytest.raises(ValueError, match="effects"):
        check(old, lost, entry, "tied")
    more = dict(
        old,
        oracle_text="Kicker {1}{U}\nWhen this creature enters, if it was kicked, draw two cards.",
    )
    with pytest.raises(ValueError, match="timing"):
        check(old, more, entry, "tied")
    unlinked = dict(old, oracle_text="Kicker {1}{U}\n" + DRAW)
    with pytest.raises(ValueError, match="mechanic"):
        check(old, unlinked, entry, "tied")


def test_the_surcharge_is_the_price_fitted_before_2024():
    saved = json.loads((ROOT / "data/ability_domains_v1.json").read_text())
    assert surcharge() == saved["before_2024"]["relation_only"]["apart"]
    assert 0.3 < surcharge() < 0.5


def test_a_surcharge_shifts_weight_to_bodies_that_fit_one_mana_less(monkeypatch):
    bodies = {(1, 1): 0.5, (2, 2): 0.25, (3, 3): 0.25}
    table = np.zeros((3, 20))
    table[:, 1] = [0.6, 0.3, 0.1]
    table[:, 2] = [0.1, 0.3, 0.6]
    monkeypatch.setattr(audit, "forecast", lambda *_: [None, table])

    def weights(mv, extra):
        [found] = audit.body_options([], [({"mv": mv}, bodies, 0, extra)])
        return found

    plain = weights(3, 0.0)
    assert plain == pytest.approx({(1, 1): 2 / 11, (2, 2): 3 / 11, (3, 3): 6 / 11})
    raised = weights(3, 0.5)
    assert raised[(1, 1)] > plain[(1, 1)]
    assert raised[(3, 3)] < plain[(3, 3)]
    assert sum(raised.values()) == pytest.approx(1)
    assert weights(3, 1.0) == pytest.approx(weights(2, 0.0))


def test_a_surcharge_cannot_move_a_one_mana_creature(monkeypatch):
    table = np.zeros((2, 20))
    table[:, 0] = [0.7, 0.2]
    monkeypatch.setattr(audit, "forecast", lambda *_: [None, table])
    bodies = {(1, 1): 0.5, (2, 1): 0.5}
    plain, raised = (
        audit.body_options([], [({"mv": 1}, bodies, 0, extra)])[0]
        for extra in (0.0, 0.4)
    )
    assert raised == pytest.approx(plain)


def test_a_body_with_no_weight_gives_no_options(monkeypatch):
    monkeypatch.setattr(audit, "forecast", lambda *_: [None, np.zeros((1, 20))])
    assert audit.body_options([], [({"mv": 2}, {(1, 1): 1.0}, 0, 0.0)]) == [{}]
    assert audit.body_options([], []) == []


def sample(seed, recent, vocabulary, note=None, bodies=((2, 2), (2, 2))):
    rules = {
        "recent": dict.fromkeys(audit.PAIRED, False) | recent,
        "vocabulary": dict.fromkeys(audit.PAIRED, False) | vocabulary,
    }
    return {
        "seed": seed,
        "rules": rules,
        "text": {"recent": "Cycling {2}", "vocabulary": f"Plot {{{seed}}}"},
        "note": note,
        "paragraphs": bodies[0],
        "vocabulary": bodies[1],
    }


def test_paired_rates_compare_variants_on_the_same_seeds():
    samples = [
        sample(s, {"cycling": i < 2}, {"mechanic": i < 1})
        for s in (1, 2, 3)
        for i in range(4)
    ]
    found = audit.paired(samples, "recent", "vocabulary")
    assert found["cycling"] == [-50.0, -50.0, -50.0]
    assert found["mechanic"] == [25.0, 25.0, 25.0]
    assert found["blank"] == [0.0, 0.0, 0.0]


def test_repeated_text_is_counted_inside_each_set():
    samples = [sample(s, {}, {}) for s in (1, 2) for _ in range(4)]
    # Four copies of one text per set in both variants.
    assert audit.repeats(samples, "recent", "vocabulary") == [0.0, 0.0, 0.0]
    for i, r in enumerate(samples):
        r["text"]["vocabulary"] = f"Plot {{{i}}}"
    assert audit.repeats(samples, "recent", "vocabulary")[0] == -75.0


def test_body_change_covers_only_slots_that_received_a_mechanic():
    note = {"mechanic": "plot", "relation": "apart", "price": "relation"}
    missed = {"mechanic": "saddle", "unsupported": "no attack paragraph"}
    samples = [
        sample(1, {}, {}, note, ((3, 3), (2, 3))),
        sample(2, {}, {}, note, ((2, 2), (2, 2))),
        sample(2, {}, {}, missed, ((2, 2), (5, 5))),
        sample(3, {}, {}, None, ((2, 2), (5, 5))),
    ]
    found = audit.body_shift(samples, lambda n: n["relation"])
    assert list(found) == ["apart"]
    assert found["apart"]["cards"] == 2
    assert found["apart"]["mean_change"][0] == -0.5


def test_paragraph_counts_leave_named_mechanics_out():
    from scripts.creature_ability_counts import describe

    rows = [{"desc": describe("Cycling {2}\n" + DRAW)}, {"desc": describe("Plot {2}")}]
    assert [r["desc"].state for r in rows] == [(2, True), (1, False)]
    assert [r["desc"].state for r in audit.paragraphs_only(rows)] == [
        (1, True),
        (0, False),
    ]


def test_measures_add_relations_and_repeatable_effects():
    tied = audit.measures(
        "Saddle 1\nWhenever this creature attacks while saddled, draw a card."
    )
    assert (tied["tied"], tied["apart"], tied["held"]) == (True, False, False)
    assert tied["repeatable"] and tied["repeat_draw"]
    held = audit.measures("Exhaust — {3}: Draw a card.")
    assert held["held"] and not held["repeatable"]
    once = audit.measures(
        "Disguise {3}\nWhen this creature is turned face up, draw a card."
    )
    assert once["tied"] and not once["repeatable"] and not once["entry"]


@pytest.fixture(scope="module")
def saved():
    return json.loads((ROOT / "data/set_mechanics_v1.json").read_text())


def test_saved_vocabulary_matches_the_labels_and_earlier_support(saved):
    assert set(saved["vocabulary"]) == set(VOCABULARY)
    for name, v in saved["vocabulary"].items():
        e = VOCABULARY[name]
        assert (v["domain"], v["delivery"], v["relations"]) == (
            e.domain,
            e.delivery,
            list(e.relations),
        )
        assert (v["earlier_designs"] >= MINIMUM) == e.known
        assert v["price"] == ("earlier years" if e.known else "relation")


def test_saved_designs_account_for_every_assigned_slot(saved):
    drafts = saved["drafts"]
    assert drafts["seeds"] == [audit.SEEDS.start, audit.SEEDS.stop - 1]
    designs = drafts["designs"]
    assert set(designs) == {d.name for d in DESIGNS}
    assert sum(d["slots"] for d in designs.values()) == drafts["cards"]
    for d in designs.values():
        assert d["sets"] == 5
        assert d["assigned"] == d["achieved"] + d["unsupported"]
        for m in d["mechanics"].values():
            done = sum(m["relations"].values()) + sum(m["unsupported"].values())
            assert m["assigned"] == done
    assert designs["none"]["assigned"] == 0
    total = sum(d["achieved"] for d in designs.values())
    assert total == drafts["variants"]["vocabulary"]["raw"]["mechanic"]
    assert sum(v["cards"] for v in drafts["body_change"]["by_price"].values()) == total


def test_saved_variants_share_slots_and_only_the_baseline_uses_a_placeholder(saved):
    variants = saved["drafts"]["variants"]
    assert set(variants) == set(audit.METHODS)
    assert variants["linked"]["raw"]["mechanic"] == 0
    assert variants["paragraphs"]["raw"]["mechanic"] == 0
    assert variants["recent"]["raw"]["cycling"] == variants["recent"]["raw"]["mechanic"]
    for v in variants.values():
        assert v["raw"]["blank"] <= saved["drafts"]["cards"]
    assert variants["linked"]["new_text"] == 0


def test_figures_are_reproducible_from_saved_results(tmp_path):
    made = figures(tmp_path)
    assert {p.name for p in made} == {
        "set-mechanics-rates.png",
        "set-mechanics-sets.png",
        "set-mechanics-bodies.png",
    }
    for path in made:
        assert (
            path.read_bytes() == (ROOT / "docs/distributions" / path.name).read_bytes()
        )
