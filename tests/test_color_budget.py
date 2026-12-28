import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from generation.budget_trace import snapshot
from generation.color_budget import ColorBudget
from models.color_bodies import BodyAvailability, body_weights
from models.mana_layers import COLOR_POWER, MANA_BASELINE, forecast, power_query
from scripts.audit_power_prices import replay_fold

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def builder():
    return ColorBudget()


def card(cost="{4}{G}", text="", keys=(), abilities=(), rarity="common"):
    return {
        "card_name": "Test",
        "mana_cost": cost,
        "oracle_text": text,
        "rarity_name": rarity,
        "primary_type": "Creature",
        "type_line": "Creature — Elemental",
        "keywords": list(keys),
        "abilities": list(abilities),
        "power": 2,
        "toughness": 2,
        "stats": 4,
        "kit_stat_cost": 0.0,
        "_stat_trace": None,
    }


def test_availability_is_joint_and_independent_of_printed_price():
    def row(c, pt, year=2019):
        return {"year": year, "pips": c, "pt": pt, "rarity": "common"}

    rows = [row("G", (5, 3)), row("UU", (2, 4))] * 10
    rows += [row("G", (12, 8))] + [row("G", (8, 8), 2020)] * 10
    prior = BodyAvailability(rows, 2020)
    g = prior.probabilities("G", "common")
    u = prior.probabilities("U", "common")
    assert set(g) == {(5, 3), (2, 4)}
    assert g[(5, 3)] > u[(5, 3)] > 0
    assert g == prior.probabilities("GG", "common")
    assert u == prior.probabilities("UU", "common")
    assert sum(g.values()) == pytest.approx(1)
    assert prior.probabilities("GU", "common") == {(5, 3): 0.5, (2, 4): 0.5}
    assert not prior.probabilities("G", "uncommon")


def test_real_availability_supports_color_differences_and_preserves_correlations(
    builder,
):
    assert len(builder.train) == 8253
    g, u = [builder.availability.probabilities(c, "common") for c in "GU"]

    def high(dist, i):
        return sum(w for pt, w in dist.items() if pt[i] >= 5)

    assert high(g, 0) > high(u, 0)
    assert high(u, 1) > high(u, 0)
    assert (12, 8) not in g


def test_color_pricing_matches_tested_discount_without_changing_lower_bodies():
    def row(p, stage):
        return {
            "year": 2020,
            "stage": stage,
            "pt": (p, 3),
            "frame": "Creature",
            "family": "expansion",
            "rarity": "common",
            "pips": "G",
            "keys": ["flying"] if stage == 1 else [],
            "facts": {"draw": 1} if stage == 2 else {},
            "words": 2,
        }

    train = [dict(row(p, s), mv=p + s) for s in range(3) for p in range(1, 8)]
    test = [row(p, s) for s in range(3) for p in (3, 4, 5, 6)]
    low = [r["pt"][0] <= 4 for r in test]
    actual = forecast(COLOR_POWER, train, test)
    ref = forecast(MANA_BASELINE, train, test)
    np.testing.assert_allclose(actual, replay_fold(train, test, "locked", query_knot=4))
    np.testing.assert_array_equal(actual[:, low], ref[:, low])
    assert not np.allclose(actual, ref)
    powers = [power_query(row(p, 0))["pt"][0] for p in range(4, 9)]
    assert (np.diff(powers) > 0).all() and (np.diff(powers, 2) < 0).all()
    assert test[-1]["pt"] == (6, 3)
    with pytest.raises(ValueError):
        forecast(COLOR_POWER, train, test, body="equal")


def test_normalized_product_handles_empty_and_unsupported_slots(monkeypatch):
    def price(model, train, queries):
        assert model == COLOR_POWER
        assert [q["pt"] for q in queries] == [(3, 2), (1, 1)] * 2
        return np.array([[[0.1, 0.9, 0], [0.6, 0.4, 0]] * 2])

    monkeypatch.setattr("models.color_bodies.forecast", price)
    prior = {(3, 2): 0.4, (1, 1): 0.6}
    a, b, c = body_weights(
        [], [({"mv": 2}, prior), ({"mv": 1}, {}), ({"mv": 3}, prior)]
    )
    assert a[(3, 2)]["probability"] == pytest.approx(0.6)
    assert a[(3, 2)]["availability"] == 0.4
    assert a[(1, 1)]["mana_probability"] == 0.4
    assert b == c == {}


@pytest.mark.parametrize("keys,tags", [(["Trample"], []), ([], ["attack"])])
def test_combat_needs_power(builder, keys, tags):
    _, prior, _ = builder._prepare(card(keys=keys, abilities=tags))
    assert prior and min(p for p, t in prior) >= 1


def test_builder_is_seeded_and_traces_effective_body_once(builder):
    df = pd.DataFrame(
        [
            card(),
            card("{3}{U}", "Flying", ["Flying"]),
            card("{3}{G}", "This creature enters with two +1/+1 counters on it."),
            card("{3}{B}", "This creature enters with two -1/-1 counters on it."),
            card(rarity="mythic"),
            card("{X}{G}"),
            card("{10}{B}"),
        ]
    )
    built = builder.apply(df, 123, trace=True)
    again = builder.apply(df, 123)
    pd.testing.assert_frame_equal(
        built.drop(columns="_stat_trace"), again.drop(columns="_stat_trace")
    )
    pd.testing.assert_frame_equal(df.iloc[4:], built.iloc[4:])
    assert built.attrs["creature_budget"] == {
        "built": 4,
        "no_budget": 1,
        "unsupported_cost": 1,
        "too_few_printed": 1,
    }
    assert (built.power + built.toughness == built.stats).all()
    for i, delta in enumerate((0, 0, 2, -2)):
        state = snapshot(built.iloc[i])
        assert state["toughness"] + delta > 0
        trace = state["stat_model"]
        assert trace["entry_counters"] == delta
        assert trace["starting_body"] == [
            state["power"] + delta,
            state["toughness"] + delta,
        ]
        assert trace["model"] == COLOR_POWER
    with pytest.raises(ValueError, match="Color budget"):
        snapshot({**built.iloc[0], "power": 100})
    wrong = dict(built.iloc[0]["_stat_trace"], normalizer=0)
    with pytest.raises(ValueError, match="Color budget"):
        snapshot({**built.iloc[0], "_stat_trace": wrong})


def test_cli_generates_offline_with_color_budget(tmp_path):
    path = tmp_path / "budget.json"
    command = [
        sys.executable,
        "scripts/run_poc.py",
        "--seed",
        "42",
        "--size",
        "60",
        "--color-budget",
        "--budget-out",
        str(path),
    ]
    subprocess.run(command, check=True, cwd=ROOT, capture_output=True)
    data = json.loads(path.read_text())
    count = data["settings"]["creature_budget"]["outcomes"]["built"]
    assert count > 0
    assert count == sum(
        (c["history"][0]["design"]["stat_model"] or {}).get("model") == COLOR_POWER
        for c in data["cards"]
    )
    conflict = subprocess.run(
        [*command, "--rules-budget"],
        check=False,
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    assert conflict.returncode == 2 and "--color-budget replaces" in conflict.stderr
