import json
from pathlib import Path

import pytest

from scripts import audit_pair_weights as audit
from scripts import effect_weights as single
from scripts import own_triggers as own
from scripts import pair_weights as paired
from scripts import paragraph_bank as bank
from scripts import trigger_mix as mix
from scripts.creature_ability_counts import describe
from scripts.pair_weights_figures import figures

ROOT = Path(__file__).resolve().parents[1]
COST = "{1}{r}: this creature gets +1/+0 until end of turn."
HASTE = "{r}: this creature gains haste until end of turn."
STATIC = "this creature can't block."
ATTACKS = "whenever this creature attacks, it gets +2/+0 until end of turn."
UPKEEP = "at the beginning of your upkeep, you gain 1 life."
BOOST = ("activated", "pump itself")
KEYWORD = ("activated", "gain keyword")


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


@pytest.fixture(scope="module")
def saved():
    return json.loads((ROOT / "data/pair_weights_v1.json").read_bytes())


def test_scale_prefers_the_weight_of_the_pair():
    weights = {BOOST: 0.25, "pump itself": 4.0, "gain keyword": 2.0}

    assert own.scale((BOOST,), weights) == 0.25
    assert own.scale((("attacks", "pump itself"),), weights) == 4.0
    assert own.scale((KEYWORD,), weights) == 2.0
    assert own.scale((BOOST, KEYWORD), weights) == pytest.approx(0.5**0.5)
    assert own.scale((("attacks", "mill"),), weights) == 1.0
    assert own.scale((), weights) == 1.0


def test_label_and_name_follow_the_census():
    assert paired.label(BOOST) == "activated / pump itself"
    assert paired.label((mix.STATIC, "gain keyword")) == "static / gain keyword"
    assert paired.label("pump itself") == "pump itself"
    assert paired.name(BOOST) == "pair: activated / pump itself"
    assert paired.name((mix.STATIC, "evasion")) == "pair: static / evasion"
    assert paired.name("mill") == "effect: mill"


def test_units_list_the_pairs_and_effects_of_kept_paragraphs_with_a_role():
    _, kept = collected(
        [printed(COST), printed(HASTE), printed(ATTACKS), printed(UPKEEP)]
    )

    found = paired.units(kept)

    assert {BOOST, KEYWORD, ("attacks", "pump itself")} <= found
    assert {"pump itself", "gain keyword"} <= found
    assert "gain life" not in found
    assert not any(isinstance(unit, tuple) and unit[0] == "each turn" for unit in found)


def rate(generated, hits=50, printed_=None, printed_hits=50):
    out = {"generated": generated, "hits": hits}
    if printed_ is not None:
        out.update(printed=printed_, printed_hits=printed_hits)
    return out


def test_update_aims_the_draw_at_what_the_other_creatures_leave():
    rates = {
        "pair: activated / pump itself": rate(5.0, printed_=3.0),
        "effect: gain life": rate(5.0, printed_=6.0),
        "effect: mill": rate(4.0, printed_=1.0),
        "effect: draw": rate(9.0, printed_=10.0),
        "effect: untap": rate(4.0, printed_=2.0, printed_hits=single.ENOUGH - 1),
        "effect: bounce": rate(3.0, printed_=2.0),
    }
    own_ = {
        "pair: activated / pump itself": rate(5.0),
        "effect: gain life": rate(1.0),
        "effect: mill": rate(1.0),
        "effect: draw": rate(0.2, hits=single.ENOUGH - 1),
        "effect: untap": rate(4.0),
    }
    found = {BOOST, "gain life", "mill", "draw", "untap", "bounce", "search"}

    step = paired.update(rates, own_, found)

    assert step == {BOOST: pytest.approx(0.6), "gain life": 2.0, "mill": 0.5}


def test_saved_weights_load_back():
    weights = {BOOST: 0.5, (mix.STATIC, "gain keyword"): 1.7, "mill": 0.6}

    kept = paired.saved(weights)

    assert kept == {
        "mill": 0.6,
        "activated / pump itself": 0.5,
        "static / gain keyword": 1.7,
    }
    assert paired.loaded(kept) == weights
    assert paired.loaded(json.loads(json.dumps(kept))) == weights


def test_fitting_reports_pairs_and_effects():
    def seen(printed_, generated, part, weight):
        return {
            "printed": printed_,
            "generated": generated,
            "own": part,
            "weight": weight,
        }

    history = [
        {BOOST: seen(3, 5, 5, 1.0), "gain life": seen(6, 5, 1, 1.0)},
        {BOOST: seen(3, 3.5, 3.5, 0.6)},
    ]

    found = audit.fitting({BOOST: 0.51, "gain life": 2.0}, history)

    assert found["activated / pump itself"] == {
        "pair": True,
        "printed": 3,
        "before": 5,
        "after": 3.5,
        "own_before": 5,
        "own_after": 3.5,
        "weight": 0.51,
        "rounds": [1.0, 0.6],
    }
    assert not found["gain life"]["pair"]
    assert found["gain life"]["own_before"] == 1


def test_the_last_study_weights_are_read_from_its_results():
    last = json.loads((ROOT / "data/effect_weights_v1.json").read_bytes())

    found = audit.last_weights()

    assert found["pump itself"] == last["weights"]["effects"]["pump itself"]["weight"]
    assert set(found) == set(last["weights"]["effects"])
    assert not set(audit.FIT_SEEDS) & set(audit.SEEDS)
    assert audit.PAIR == ("bank", "paired")


def test_saved_weights_stay_within_their_limits(saved):
    made = saved["weights"]
    low, high = made["total_limits"]

    assert made["seeds"] == [audit.FIT_SEEDS.start, audit.FIT_SEEDS.stop - 1]
    assert (made["rounds"], made["enough"]) == (single.ROUNDS, single.ENOUGH)
    assert set(made["fitted"]) == set(made["values"])
    assert any(found["pair"] for found in made["fitted"].values())
    assert any(not found["pair"] for found in made["fitted"].values())
    for key, found in made["fitted"].items():
        assert found["weight"] == made["values"][key]
        assert low <= found["weight"] <= high
        assert found["rounds"][0] == 1.0
        assert found["own_before"] <= found["before"] + 0.001
    assert paired.saved(paired.loaded(made["values"])) == made["values"]


def test_saved_rates_match_the_last_study(saved):
    last = json.loads((ROOT / "data/effect_weights_v1.json").read_bytes())

    assert saved["samples"]["matched"] == last["samples"]["matched"]
    assert saved["draws"]["fitted"]["by_role"] == last["draws"]["fitted"]["by_role"]
    for name, found in last["kinds"].items():
        now = saved["kinds"][name]
        assert now["printed"] == found["printed"], name
        assert now["earlier"] == found["earlier"], name
        for m in (audit.BANK, audit.FITTED):
            assert now[m] == found[m], name
            assert now[f"{m}_gap"] == found[f"{m}_gap"], name


def test_saved_decision_follows_the_saved_rates(saved):
    status = {"valid": True, "read back": saved["unread"][audit.PAIRED] == 0}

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
    assert saved["unread"][audit.PAIRED] == 0


def test_saved_draws_and_examples_add_up(saved):
    made = saved["draws"]

    assert made["paired"]["creatures"] == made["fitted"]["creatures"]
    assert made["paired"]["kept_the_redraw"] == 0
    assert set(saved["written"]) == {"earlier", "printed", *audit.TRIO}
    assert saved["examples"]
    for found in saved["examples"]:
        assert found["fitted"] != found["paired"]
        assert describe(found["fitted"]).state == describe(found["paired"]).state


def test_figures_rebuild_from_the_saved_results(tmp_path):
    for made in figures(tmp_path):
        assert (
            made.read_bytes() == (ROOT / "docs/distributions" / made.name).read_bytes()
        )
