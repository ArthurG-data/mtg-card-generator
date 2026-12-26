import csv
import json
from collections import Counter

import numpy as np
import pytest

from generation.arrakis import TEMPLATE, as_slot
from generation.draft_simulation import (
    GROUPS,
    Pool,
    build,
    can_pay,
    collate,
    draft,
    manabase,
    run,
)
from scripts.simulate_drafts import read_packs


@pytest.fixture(scope="module")
def pool():
    originals = json.loads(TEMPLATE.read_bytes())["cards"]
    # Include the mythic slot and fixed signposts without regenerating an entire set.
    originals.append({**originals[0], "name": "Test mythic", "rarity": "mythic"})
    return Pool(
        [
            {**c, **as_slot(c), "is_signpost": len(as_slot(c)["colors"]) == 2}
            for c in originals
        ]
    )


def test_pack_slots_pass_order_and_conservation(pool):
    rng = np.random.default_rng(27)
    packs = collate(pool, 3, rng)
    original = packs.copy()
    picks, contested = draft(pool, packs, rng)
    assert np.array_equal(original, packs)
    assert picks.shape == (24, 45)
    assert not contested[:, 14::15].any()
    for pod in range(3):
        totals = Counter()
        for r, direction in enumerate([1, -1, 1]):
            for seat in range(8):
                pack = packs[pod, r, seat]
                rarities = Counter(pool.cards[i]["rarity"] for i in pack)
                assert (
                    len(set(pack)) == 15
                    and rarities["common"] == 10
                    and rarities["uncommon"] == 4
                )
                totals.update(rarities)
                drafted = [
                    picks[pod * 8 + (seat + direction * j) % 8, 15 * r + j]
                    for j in range(15)
                ]
                assert sorted(drafted) == sorted(pack)
        assert totals == {"common": 240, "uncommon": 96, "rare": 21, "mythic": 3}


def test_color_assignment_and_deck_size(pool):
    rng = np.random.default_rng(31)
    picks, _ = draft(pool, collate(pool, 4, rng), rng)
    keep, base, group = build(pool, picks)
    lands, basics = manabase(pool, picks, keep, group)
    assert ((keep | lands).sum(1) + basics.sum(1) == 40).all()
    assert (keep.sum(1) <= 23).all() and not (keep & lands).any()
    for i, g in enumerate(group):
        assert set(GROUPS[base[i]]) <= set(GROUPS[g])
        assert pool.castable[picks[i, keep[i]], g].all()
        if g >= 10:
            assert lands[i].any()


def test_splash_requires_a_relevant_land(pool):
    index = {c["name"]: i for i, c in enumerate(pool.cards)}
    picks = np.array(
        [
            [index["Cistern Lookout"]] * 11
            + [index["Filter Salvager"]] * 11
            + [index["Refinery Director"]]
            + [index["Drumming Flats"]] * 22
        ]
        * 2
    )
    picks[1, -1] = index["Sifting Station"]
    keep, _, group = build(pool, picks)
    assert keep[0].sum() == 22
    assert keep[1].sum() == 23 and GROUPS[group[1]] == "UBR"


def test_one_dual_cannot_pay_two_pips():
    # WU dual + forest cannot pay WU. A second dual or plains can.
    mana = np.array(
        [[3, 16, 0], [3, 3, 0], [3, 1, 0], [1, 1, 0], [3, 0, 0], [3, 16, 16]]
    )
    pips = np.array([[1, 1, 0, 0, 0]] * 5 + [[1, 1, 0, 0, 1]])
    enough, paid = can_pay(mana, pips, np.array([2] * 5 + [3]))
    assert enough.tolist() == [True, True, True, True, False, True]
    assert paid.tolist() == [False, True, True, False, False, False]


def test_replay_same_deal_and_summary(pool, tmp_path):
    packs = collate(pool, 1, np.random.default_rng(11))[0]
    target = tmp_path / "packs.csv"
    with target.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["pack", "card", "name"])
        for i, pack in enumerate(packs.reshape(24, 15)):
            for j, c in enumerate(pack):
                w.writerow([i + 1, j + 1, pool.cards[c]["name"]])
    replay = read_packs(pool, target)
    assert np.array_equal(replay, packs)
    report = run(pool, 3, 5, trace=True, fixed_packs=replay)
    assert report == run(pool, 3, 5, trace=True, fixed_packs=replay)
    baseline = run(pool, 3, 5, synergy=False, fixed_packs=replay)
    assert [c["picked"] for c in report["cards"]] == [
        c["picked"] for c in baseline["cards"]
    ]
    assert sum(c["picked"] for c in report["cards"]) == 3 * 360
    assert sum(c["nonfinal"] for c in report["cards"]) == 3 * 8 * 42
    assert all(c["contested"] <= c["nonfinal"] for c in report["cards"])
    s = report["summary"]
    assert s["all"]["seats"] == sum(s[k]["seats"] for k in GROUPS[:10]) == 24
    assert sum(s[k]["seats"] for k in ("splash", "two_only", "three_main")) == 24
    assert s["all"]["has_plan"] >= s["all"]["independent_plan"]
    assert 0 <= s["all"]["mana_ready"] <= s["all"]["enough_lands"] <= 1
    for player in report["first_pod"]:
        assert len(player["picks"]) == 45
        assert (
            sum(c["main"] for c in player["picks"]) + sum(player["basics"].values())
            == 40
        )
    with target.open("a") as f:
        f.write("1,1,duplicate\n")
    with pytest.raises(ValueError, match="unique"):
        read_packs(pool, target)


def test_bad_inputs(pool):
    with pytest.raises(ValueError, match="positive"):
        run(pool, 0, 0)
    with pytest.raises(ValueError, match="distinct"):
        Pool(pool.cards + [pool.cards[0]])
    with pytest.raises(ValueError, match="mythic"):
        Pool(pool.cards[:-1])
