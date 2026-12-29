import json
from collections import Counter
from pathlib import Path

import pytest

from scripts import audit_effect_weights as audit
from scripts import effect_weights as fitted
from scripts import own_triggers as own
from scripts import paragraph_bank as bank
from scripts import trigger_mix as mix
from scripts.creature_ability_counts import describe
from scripts.effect_weights_figures import figures

ROOT = Path(__file__).resolve().parents[1]
ENTERS = "when this creature enters, target creature can't block this turn."
COST = "{1}{r}: this creature gets +1/+0 until end of turn."
HASTE = "{r}: this creature gains haste until end of turn."
BOTH = "{2}{r}: this creature gets +2/+0 and gains trample until end of turn."
STATIC = "this creature can't block."
UPKEEP = "at the beginning of your upkeep, you gain 1 life."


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
    return json.loads((ROOT / "data/effect_weights_v1.json").read_bytes())


def test_scale_is_the_geometric_mean_of_the_effects():
    weights = {"pump itself": 0.25, "gain keyword": 4.0, "mill": 0.5}

    assert own.scale((("activated", "pump itself"),), weights) == 0.25
    assert own.scale(
        (("activated", "gain keyword"), ("activated", "pump itself")), weights
    ) == pytest.approx(1.0)
    assert own.scale(
        (("activated", "pump itself"), ("activated", "untap")), weights
    ) == pytest.approx(0.5)
    assert own.scale((("attacks", "mill"), ("dies", "mill")), weights) == 0.5
    assert own.scale((("activated", "untap"),), weights) == 1.0
    assert own.scale((), weights) == 1.0
    assert own.scale((("activated", "pump itself"),), {}) == 1.0


def test_pick_follows_the_weights():
    found, kept = collected([printed(COST), printed(HASTE)])
    plain = own.Own(found, kept)
    heavy = own.Own(found, kept)
    heavy.weights = {"pump itself": 0.01}
    boost, haste = bank.printed_case(COST), bank.printed_case(HASTE)

    even = Counter(plain.pick(slot(), "activated", f"1:{i}") for i in range(200))
    tilted = Counter(heavy.pick(slot(), "activated", f"1:{i}") for i in range(200))

    assert 60 < even[boost] < 140
    assert tilted[haste] > 190
    assert tilted[boost] + tilted[haste] == 200


def test_pick_without_weights_draws_as_before():
    found, kept = collected([printed(COST), printed(HASTE), printed(BOTH)])
    plain = own.Own(found, kept)
    unit = own.Own(found, kept)
    unit.weights = {"pump itself": 1.0, "gain keyword": 1.0}

    assert [plain.pick(slot(), "activated", f"1:{i}") for i in range(60)] == [
        unit.pick(slot(), "activated", f"1:{i}") for i in range(60)
    ]


def test_mix_weights_its_draw_and_not_the_spare_redraw():
    rows = [printed(COST), printed(HASTE)]
    source = mix.Mix(rows, *collected(rows), {"pump itself": 0.01})
    card = slot()

    texts = Counter(
        source.rewrite(card, card, (1, False), f"1:{i}")["oracle_text"]
        for i in range(100)
    )

    assert texts[bank.printed_case(HASTE)] > 95
    assert source.own.weights == {"pump itself": 0.01}
    assert source.spare.weights == {}
    assert mix.Mix(rows, *collected(rows)).own.weights == {}


def test_clip_keeps_a_value_within_its_limits():
    assert fitted.clip(3.0, fitted.STEP) == 2.0
    assert fitted.clip(0.1, fitted.STEP) == 0.5
    assert fitted.clip(1.3, fitted.STEP) == 1.3


def test_writable_lists_the_effects_of_kept_paragraphs_with_a_role():
    _, kept = collected(
        [printed(COST), printed(HASTE), printed(ENTERS), printed(UPKEEP)]
    )

    found = fitted.writable(kept)

    assert {"pump itself", "gain keyword"} <= found
    assert "gain life" not in found


def rate(printed_, generated, printed_hits=50, hits=50):
    return {
        "printed": printed_,
        "generated": generated,
        "printed_hits": printed_hits,
        "hits": hits,
    }


def test_update_divides_print_by_the_draw_where_both_are_well_seen():
    rates = {
        "effect: pump itself": rate(10.0, 14.0),
        "effect: gain keyword": rate(10.0, 2.0),
        "effect: mill": rate(2.0, 4.0, printed_hits=fitted.ENOUGH - 1),
        "effect: untap": rate(2.0, 4.0, hits=fitted.ENOUGH - 1),
        "effect: draw": rate(10.0, 5.0),
        "effect: bounce": {"generated": 3.0, "hits": 60},
        "timing: activated": rate(20.0, 30.0),
    }
    effects = {"pump itself", "gain keyword", "mill", "untap", "bounce", "search"}

    found = fitted.update(rates, effects)

    assert found == {"pump itself": pytest.approx(10 / 14), "gain keyword": 2.0}


def test_combine_multiplies_within_the_limits_of_the_product():
    weights = {"pump itself": 0.5, "gain keyword": 3.0, "mill": 1.2}

    found = fitted.combine(weights, {"pump itself": 0.4, "gain keyword": 2.0})

    assert found == {"pump itself": 0.25, "gain keyword": 4.0, "mill": 1.2}
    assert fitted.combine({}, {"untap": 0.7777}) == {"untap": 0.778}
    assert weights["pump itself"] == 0.5


def row(seed, key, *names):
    return (seed, key, set(names))


def test_measure_matches_slots_to_printed_creatures():
    cell = ("R", 2, "common")
    reference = [row("AAA", cell, "effect: x") for _ in range(3)] + [
        row("BBB", cell) for _ in range(3)
    ]
    rows = [row(1, cell, "effect: x"), row(1, cell, "effect: y"), row(2, cell)]

    found = audit.measure(reference, rows)

    assert found["effect: x"]["printed"] == 50
    assert found["effect: x"]["generated"] == pytest.approx(33.333, abs=0.01)
    assert (found["effect: x"]["printed_hits"], found["effect: x"]["hits"]) == (3, 1)
    assert found["effect: y"]["printed"] == 0


def test_fitting_reports_each_effect_from_its_first_round_to_its_last():
    def seen(printed_, generated, weight):
        return {"printed": printed_, "generated": generated, "weight": weight}

    history = [
        {"pump itself": seen(10, 14, 1.0)},
        {"pump itself": seen(10, 12, 0.714), "mill": seen(2, 4, 1.0)},
        {"pump itself": seen(10, 10.5, 0.6)},
    ]

    found = audit.fitting({"pump itself": 0.57, "mill": 0.5}, history)

    assert found["pump itself"] == {
        "printed": 10,
        "before": 14,
        "after": 10.5,
        "weight": 0.57,
        "rounds": [1.0, 0.714, 0.6],
    }
    assert found["mill"]["before"] == found["mill"]["after"] == 4
    assert found["mill"]["rounds"] == [1.0]


def test_the_fit_uses_other_seeds_than_the_evaluation():
    assert not set(audit.FIT_SEEDS) & set(audit.SEEDS)
    assert len(audit.FIT_SEEDS) == len(audit.SEEDS) == 40
    assert audit.PAIR == ("bank", "fitted")


def test_saved_weights_stay_within_their_limits(saved):
    made = saved["weights"]
    low, high = made["total_limits"]

    assert made["seeds"] == [audit.FIT_SEEDS.start, audit.FIT_SEEDS.stop - 1]
    assert made["window"] == [bank.WINDOW, 2023]
    assert (made["rounds"], made["enough"]) == (fitted.ROUNDS, fitted.ENOUGH)
    assert made["effects"]
    for found in made["effects"].values():
        assert low <= found["weight"] <= high
        assert found["rounds"][0] == 1.0
        assert len(found["rounds"]) <= fitted.ROUNDS + 1
        for a, b in zip(found["rounds"], found["rounds"][1:], strict=False):
            assert (
                made["step_limits"][0] - 0.001
                <= b / a
                <= (made["step_limits"][1] + 0.001)
            )


def test_saved_rates_match_the_last_study(saved):
    last = json.loads((ROOT / "data/trigger_mix_v1.json").read_bytes())

    assert saved["samples"]["matched"] == last["samples"]["matched"]
    assert saved["draws"]["mix"]["by_role"] == last["mix"]["draws"]
    for name, found in last["kinds"].items():
        now = saved["kinds"][name]
        assert now["printed"] == found["printed"], name
        assert now["earlier"] == found["earlier"], name
        for m in (audit.BANK, audit.MIX):
            assert now[m] == found[m], name
            assert now[f"{m}_gap"] == found[f"{m}_gap"], name


def test_saved_decision_follows_the_saved_rates(saved):
    status = {"valid": True, "read back": saved["unread"][audit.FITTED] == 0}

    again = audit.owned.decide(
        saved["kinds"],
        saved["repeated_text"]["change"],
        status,
        audit.PAIR,
        audit.TARGETS,
    )

    assert again == saved["decision"]
    assert saved["listed"] == audit.mixed.listed(saved["kinds"], audit.TRIO)
    assert set(saved["decision"]["targets"]) == set(audit.TARGETS)
    assert saved["unread"][audit.FITTED] == 0


def test_saved_draws_and_examples_add_up(saved):
    made = saved["draws"]

    assert made["fitted"]["creatures"] == made["mix"]["creatures"]
    assert made["fitted"]["kept_the_redraw"] == 0
    assert set(saved["written"]) == {"earlier", "printed", *audit.TRIO}
    assert saved["examples"]
    for found in saved["examples"]:
        assert found["mix"] != found["fitted"]
        assert describe(found["mix"]).state == describe(found["fitted"]).state


def test_figures_rebuild_from_the_saved_results(tmp_path):
    for made in figures(tmp_path):
        assert (
            made.read_bytes() == (ROOT / "docs/distributions" / made.name).read_bytes()
        )
