"""Offline eight-seat Limited drafts. Pick scores are heuristics, not win rates."""

from __future__ import annotations

import re
from collections import Counter

import numpy as np

from generation.archetype_planner import GUILD_PAIRS
from generation.arrakis_balance import traits
from models.synergy import TRIPLES

COLORS = "WUBRG"
GROUPS = (*GUILD_PAIRS, *TRIPLES)
SEATS = 8
ROUNDS = (1, -1, 1)
RECIPE = {"common": 10, "uncommon": 4, "rare": 1, "mythic": 1}
BASES = np.array([[c in group for c in COLORS] for group in GROUPS], dtype=int)
BITS = 1 << np.arange(5)


def _land_mask(text):
    # Only printed mana production counts. Exclude activation costs and other rules.
    match = re.search(r"\{T\}: Add ([^.]+)", text)
    if not match:
        return 0
    return sum(1 << i for i, c in enumerate(COLORS) if "{" + c + "}" in match[1])


class Pool:
    """Compile a generator JSON export once, with no access to future packs."""

    def __init__(self, cards):
        self.cards = cards
        self.n = len(cards)
        if len({c["name"] for c in cards}) != self.n:
            raise ValueError("Expected one row per distinct card name")
        self.by_rarity = {
            k: np.array([i for i, c in enumerate(cards) if c["rarity"] == k], int)
            for k in RECIPE
        }
        for k, n in RECIPE.items():
            if len(self.by_rarity[k]) < n:
                raise ValueError(f"Too few {k} cards for a draft pack")
        if sum(map(len, self.by_rarity.values())) != self.n:
            raise ValueError("Unexpected rarity in draft pool")
        self.mv = np.array([int(c["cmc"]) for c in cards])
        self.land = np.array(
            ["Land" in c["type_line"].split(" — ")[0].split() for c in cards]
        )
        self.pips = np.array(
            [[c["mana_cost"].count("{" + x + "}") for x in COLORS] for c in cards]
        )
        if any(
            set(c["colors"]) != {x for x, v in zip(COLORS, p, strict=True) if v}
            for c, p in zip(cards, self.pips, strict=True)
        ):
            raise ValueError("Simulation expects standard generated mana costs")
        self.colors = (self.pips > 0).astype(int)
        self.production = np.array(
            [
                _land_mask(c["oracle_text"]) if land else 0
                for c, land in zip(cards, self.land, strict=True)
            ]
        )
        self.fix = (self.production[:, None] & BITS) > 0
        self.castable = (self.colors @ (1 - BASES.T) == 0) & ~self.land[:, None]
        self.fix_count = self.fix @ BASES.T
        self.creature = np.array(
            ["Creature" in c["type_line"].split(" — ")[0].split() for c in cards]
        )
        flags = [
            traits({**c, "primary_type": "Land" if land else "Spell"})
            for c, land in zip(cards, self.land, strict=True)
        ]
        self.early = np.array([f["early_creature"] for f in flags])
        self.answer = np.array([f["interaction"] for f in flags]) & ~self.land
        self.enables, self.rewards = [
            np.array([[f[key][g] for g in GUILD_PAIRS] for f in flags])
            & self.castable[:, :10]
            for key in ("enabler", "payoff")
        ]
        self.source = np.array([f["source"] for f in flags])
        self.use = np.array([f["use"] for f in flags])
        self.ordinary = np.array(
            [
                c["rarity"] in ("common", "uncommon")
                and "Legendary" not in c["type_line"]
                and not c.get("is_signpost")
                for c in cards
            ]
        )
        self.sign = np.array([bool(c.get("is_signpost")) for c in cards])
        self.ratings = self._rates()

    def _rates(self):
        rarity = {"common": 0, "uncommon": 0.22, "rare": 0.47, "mythic": 0.6}
        value = np.array([2.0 + rarity[c["rarity"]] for c in self.cards])
        body = np.array(
            [
                int(c.get("power") or 0) + int(c.get("toughness") or 0)
                for c in self.cards
            ]
        )
        value += self.creature * (0.18 + np.clip(body - 2 * self.mv, -3, 3) * 0.11)
        value += (
            self.answer * 0.61
            + self.early * 0.21
            + self.source * 0.15
            + self.sign * 0.25
        )
        value += np.array(
            [
                0.1 * min(2, len(c.get("keywords", [])))
                + 0.23
                * bool(
                    re.search(
                        r"\bdraw (?:a|two|three) cards?", c["oracle_text"].lower()
                    )
                )
                for c in self.cards
            ]
        )
        value -= 0.19 * np.maximum(self.mv - 4, 0) + 0.13 * np.maximum(
            self.colors.sum(1) - 1, 0
        )
        value -= 0.12 * np.maximum(self.pips.sum(1) - self.colors.sum(1), 0)
        return np.where(self.land, 1.15, value)


def collate(pool, n, rng):
    """Independent packs, sampling without replacement inside each rarity slot group."""
    packs = []
    for k in ("common", "uncommon"):
        ids = pool.by_rarity[k]
        size = RECIPE[k]
        order = np.argpartition(rng.random((n, 24, len(ids))), size - 1, axis=2)[
            :, :, :size
        ]
        packs.append(ids[order])
    mythic = np.argsort(rng.random((n, 24)), axis=1) < 3
    top = np.where(
        mythic,
        rng.choice(pool.by_rarity["mythic"], (n, 24)),
        rng.choice(pool.by_rarity["rare"], (n, 24)),
    )
    return np.concatenate([*packs, top[:, :, None]], axis=2).reshape(n, 3, 8, 15)


def _score(
    pool, hand, s, pair, commitment, off, fixing, needs, enablers, rewards, synergy
):
    lane = pair[s, None]
    missing = off[hand, lane]
    cost = commitment * (1.75 * (missing > 0) + 0.45 * (missing > 1))
    # A splash is plausible if the player already has a land producing it.
    available = (fixing[s] > 0) | (BASES[pair[s]] > 0)
    fixed = (pool.colors[hand] * (~available[:, None, :])).sum(2) == 0
    cost -= 0.82 * commitment * fixed * (missing == 1)
    scores = pool.ratings[hand] - cost
    scores += 0.33 * needs[s, None] * pool.early[hand]
    if synergy:
        scores += (
            0.65
            * pool.rewards[hand, lane]
            * np.minimum(1, enablers[s, pair[s], None] / 3)
        )
        scores += (
            0.35 * pool.enables[hand, lane] * np.minimum(1, rewards[s, pair[s], None])
        )
    relevance = pool.fix_count[hand, lane]
    return np.where(
        pool.land[hand],
        0.45 + 0.62 * relevance + 0.37 * (pool.fix[hand].sum(2) >= 2),
        scores,
    )


def draft(pool, packs, rng, synergy=True):
    """Return picks in seat order and whether the next seat would also pick each card."""
    n = len(packs)
    seats = n * SEATS
    idx = np.arange(seats)
    picked = np.empty((seats, 45), int)
    contested = np.zeros_like(picked, bool)
    affinities = rng.normal(0, 0.42, (seats, 10))
    enablers = np.zeros((seats, 10))
    rewards = np.zeros_like(enablers)
    cheap = np.zeros(seats)
    fixing = np.zeros((seats, 5))
    basefit = pool.colors @ BASES[:10].T
    off = pool.colors.sum(1)[:, None] - basefit
    for rnd, direction in enumerate(ROUNDS):
        hand = packs[:, rnd].reshape(seats, 15).copy()
        previous = np.roll(idx.reshape(n, 8), direction, axis=1).ravel()
        for turn in range(15):
            pick = 15 * rnd + turn
            pair = affinities.argmax(1)
            commitment = min(1, pick / 12)
            state = (
                pair,
                commitment,
                off,
                fixing,
                cheap < pick * 0.14,
                enablers,
                rewards,
                synergy,
            )
            # Compute the counterfactual before either player picks. No neighbor data
            # enters the actual choice. Compare with the same noisy valuation.
            noise = rng.normal(0, 0.32, hand.shape)
            choice = (_score(pool, hand, idx, *state) + noise).argmax(1)
            winner = hand[idx, choice]
            picked[:, pick] = winner
            if turn < 14:
                following = np.roll(idx.reshape(n, 8), -direction, axis=1).ravel()
                alternate = (
                    _score(pool, hand, following, *state) + noise[following]
                ).argmax(1)
                contested[:, pick] = choice == alternate
            affinities += basefit[winner] * (0.4 + 0.25 * pool.ratings[winner, None])
            affinities += 0.28 * pool.fix_count[winner, :10]
            enablers += pool.enables[winner]
            rewards += pool.rewards[winner]
            cheap += pool.early[winner]
            fixing += pool.fix[winner]
            hand[idx, choice] = hand[:, -1]
            hand = hand[previous, :-1]
    return picked, contested


def build(pool, picks):
    """Compare all pairs and triples. Keep at most 23 spells and fill with lands."""
    n = len(picks)
    best = np.full(n, -np.inf)
    selected = np.zeros_like(picks, bool)
    base = np.zeros(n, int)
    fit = np.zeros(n, int)
    for g, group in enumerate(GROUPS):
        compatible = pool.castable[picks, g]
        values = pool.ratings[picks] + 0.12 * pool.creature[picks]
        pair_ids = [j for j, pair in enumerate(GUILD_PAIRS) if set(pair) <= set(group)]
        for j in pair_ids:
            e = pool.enables[picks, j]
            p = pool.rewards[picks, j]
            values = (
                values
                + 0.35 * p * (e.sum(1, keepdims=True) - e >= 2)
                + 0.16 * e * p.any(1, keepdims=True)
            )
        order = np.argsort(-np.where(compatible, values, -100), axis=1, kind="stable")[
            :, :23
        ]
        keep = np.zeros_like(compatible)
        np.put_along_axis(keep, order, True, axis=1)
        keep &= compatible
        score = (values * keep).sum(1)
        score -= 0.38 * np.maximum(0, 12 - (pool.creature[picks] * keep).sum(1))
        score -= 0.32 * np.maximum(0, 4 - (pool.early[picks] * keep).sum(1))
        score -= 0.36 * np.maximum(0, 3 - (pool.answer[picks] * keep).sum(1))
        if g < 10:
            primary = np.full(n, g)
        else:
            # The least used color must be supported by drafted fixing.
            demand = (pool.colors[picks] * keep[:, :, None]).sum(1)
            third = np.argmin(demand + 100 * (1 - BASES[g]), axis=1)
            count = demand[np.arange(n), third]
            lands = pool.fix_count[picks, g] >= 2
            fixing = (pool.fix[picks, third[:, None]] & lands).sum(1)
            splash = count <= 2
            pips = pool.pips[picks, third[:, None]]
            allowed = (count > 0) & (fixing >= 1) & (splash | (lands.sum(1) >= 2))
            allowed &= ~splash | ~((pips > 1) & keep).any(1)
            score -= np.where(splash, 0.85, 1.85)
            score[~allowed] = -np.inf
            primary = np.array(pair_ids)[
                np.argmax(1 - BASES[pair_ids][:, third].T, axis=1)
            ]
        better = score > best
        selected[better] = keep[better]
        fit[better] = g
        base[better] = primary[better]
        best[better] = score[better]
    return selected, base, fit


def manabase(pool, picks, keep, group):
    """Keep on-color duals, then distribute unlimited basics against pip demand."""
    n = len(picks)
    count = 40 - keep.sum(1)
    lands = pool.fix_count[picks, group[:, None]] >= 2
    lands &= np.cumsum(lands, axis=1) <= count[:, None]
    sources = (pool.fix[picks] * lands[:, :, None]).sum(1)
    demand = (pool.pips[picks] * keep[:, :, None]).sum(1)
    # Square root softens the penalty for the lighter color.
    weight = np.sqrt(demand) + 0.2 * BASES[group]
    target = weight / weight.sum(1, keepdims=True) * (count + lands.sum(1))[:, None]
    basics = np.zeros_like(demand)
    needed = count - lands.sum(1)
    for i in range(int(needed.max())):
        choice = np.argmax(
            np.where(BASES[group], target - sources - basics, -np.inf), axis=1
        )
        basics[np.arange(n), choice] += needed > i
    return lands, basics


def can_pay(mana, pips, mv):
    """One mana per land. Each color subset needs enough distinct sources."""
    enough = (mana != 0).sum(1) >= mv
    colored = enough.copy()
    # At most three colors are present in any candidate deck.
    for mask in BASES.tolist() + np.eye(5, dtype=int).tolist():
        use = np.array(mask, dtype=bool)
        relevant = (pips[:, use] > 0).all(1)
        if relevant.any():
            available = ((mana[relevant] & (BITS @ mask)) != 0).sum(1)
            colored[relevant] &= available >= pips[relevant][:, use].sum(1)
    return enough, colored


def mana_trials(pool, picks, keep, lands, basics, rng, trials=48):
    """Condition on a selected spell by its mana-value turn, on the play."""
    n = len(picks)
    # Given one known spell, the other 39 positions are exchangeable.
    deck = np.zeros((n, 39), int)
    rows, cols = np.where(lands)
    deck[rows, lands.cumsum(1)[rows, cols] - 1] = pool.production[picks[rows, cols]]
    end = lands.sum(1)
    for j, bit in enumerate(BITS):
        r, c = np.where(np.arange(39) < basics[:, j, None])
        deck[r, end[r] + c] = bit
        end += basics[:, j]
    # Use independent draws over all nonland cards including repeated copies.
    selected = np.nonzero(keep)[1]
    sizes = keep.sum(1)
    if not sizes.all():
        raise ValueError("A seat drafted no playable spells")
    offsets = sizes.cumsum() - sizes
    draw = offsets[:, None] + (rng.random((n, trials)) * sizes[:, None]).astype(int)
    spell = picks[np.arange(n)[:, None], selected[draw]].ravel()
    turn = np.maximum(1, pool.mv[spell])
    order = np.argsort(rng.random((n * trials, 39)), axis=1)
    mana = np.where(order < (5 + turn[:, None]), np.repeat(deck, trials, axis=0), 0)
    enough, paid = can_pay(mana, pool.pips[spell], pool.mv[spell])
    return tuple(x.reshape(n, trials).mean(1) for x in (enough, paid))


def evaluate(pool, picks, contested, rng):
    keep, base, group = build(pool, picks)
    lands, basics = manabase(pool, picks, keep, group)
    enough, cast = mana_trials(pool, picks, keep, lands, basics, rng)
    spells = keep.sum(1)
    early = (keep & pool.early[picks]).sum(1)
    interaction = (keep & pool.answer[picks]).sum(1)
    enabled = keep & pool.enables[picks, base[:, None]]
    rewards = keep & pool.rewards[picks, base[:, None]]
    supported = rewards & ((enabled.sum(1, keepdims=True) - enabled) >= 2)
    stranded = (rewards & ~supported).sum(1)
    ordinary = pool.ordinary[picks]
    core = enabled & ordinary
    signature = (rewards & ordinary & (core.sum(1, keepdims=True) - core >= 2)).any(1)
    same = (base.reshape(-1, 8, 1) == base.reshape(-1, 1, 8)).sum(2).ravel() > 1
    third_color = BASES[group] - BASES[base]
    third = (keep & ((pool.colors[picks] * third_color[:, None, :]).sum(2) > 0)).sum(1)
    first = (np.arange(45) % 15) < 3
    off = ~pool.castable[picks, group[:, None]] & ~pool.land[picks]
    metrics = {
        "short_pool": spells < 23,
        "spells": spells,
        "early_creatures": early,
        "interaction": interaction,
        "has_plan": supported.any(1),
        "independent_plan": signature,
        "no_payoff": ~rewards.any(1),
        "no_enabler": ~enabled.any(1),
        "payoffs": rewards.sum(1),
        "enablers": enabled.sum(1),
        "stranded_payoffs": stranded,
        "stranded_deck": stranded > 0,
        "early_off_color": (off & first).sum(1),
        "contested_rate": contested.sum(1) / 42,
        "shared_pair": same,
        "splash": (third > 0) & (third <= 2),
        "three_main": third >= 3,
        "duals": lands.sum(1),
        "enough_lands": enough,
        "mana_ready": cast,
        "color_miss": enough - cast,
        "spice_sources": (pool.source[picks] & keep).sum(1),
        "spice_uses": (pool.use[picks] & keep).sum(1),
        "use_without_source": (pool.use[picks] & keep).any(1)
        & ~(pool.source[picks] & keep).any(1),
    }
    return metrics, base, group, keep, lands, basics


def draft_batches(pool, pods, seed, synergy=True, fixed_packs=None):
    """Share identical deals and picks between draft reports and matchup runs."""
    if pods < 1 or seed < 0:
        raise ValueError("Choose a positive number of pods and a nonnegative seed")
    for offset in range(0, pods, 64):
        n = min(64, pods - offset)
        deal_rng, pick_rng, draw_rng = map(
            np.random.default_rng,
            np.random.SeedSequence(seed, spawn_key=(offset,)).spawn(3),
        )
        packs = (
            collate(pool, n, deal_rng)
            if fixed_packs is None
            else np.broadcast_to(fixed_packs, (n, 3, 8, 15))
        )
        picks, contested = draft(pool, packs, pick_rng, synergy)
        yield offset, picks, contested, draw_rng


def run(pool, pods, seed, synergy=True, trace=False, fixed_packs=None):
    groups = (
        *GUILD_PAIRS,
        "all",
        "two_only",
        "splash",
        "three_main",
        "open_pair",
        "shared_pair",
    )
    totals = {k: Counter() for k in groups}
    seats = Counter()
    picked = np.zeros((pool.n, 6), int)
    group_counts = Counter()
    sample = []
    for offset, picks, contested, draw_rng in draft_batches(
        pool, pods, seed, synergy, fixed_packs
    ):
        metrics, base, group, keep, lands, basics = evaluate(
            pool, picks, contested, draw_rng
        )
        subsets = {k: base == i for i, k in enumerate(GUILD_PAIRS)}
        subsets.update(
            all=np.ones(len(base), bool),
            two_only=group < 10,
            splash=metrics["splash"],
            three_main=metrics["three_main"],
            open_pair=~metrics["shared_pair"],
            shared_pair=metrics["shared_pair"],
        )
        for k, mask in subsets.items():
            seats[k] += int(mask.sum())
            totals[k].update({m: float(v[mask].sum()) for m, v in metrics.items()})
        for j, key in enumerate(GROUPS[10:], 10):
            group_counts[key] += int(((group == j) & metrics["three_main"]).sum())
        for i, values in enumerate(
            (
                np.ones_like(picks),
                contested,
                keep | lands,
                np.broadcast_to(np.arange(45) % 15 + 1, picks.shape),
                np.broadcast_to(np.arange(45) % 15 < 14, picks.shape),
                ((np.arange(45) % 15 < 3) & ~(keep | lands)),
            )
        ):
            np.add.at(picked[:, i], picks, values)
        if trace and not offset:
            for i in range(8):
                sample.append(
                    {
                        "seat": i + 1,
                        "base": GUILD_PAIRS[base[i]],
                        "colors": GROUPS[group[i]],
                        "basics": {
                            k: int(v)
                            for k, v in zip(COLORS, basics[i], strict=True)
                            if v
                        },
                        "picks": [
                            {
                                "name": pool.cards[c]["name"],
                                "main": bool(keep[i, j] or lands[i, j]),
                                "contested": bool(contested[i, j]),
                            }
                            for j, c in enumerate(picks[i])
                        ],
                    }
                )
    summary = {
        k: {
            "seats": seats[k],
            **{m: round(v / seats[k], 6) if seats[k] else None for m, v in row.items()},
        }
        for k, row in totals.items()
    }
    return {
        "pods": pods,
        "seed": seed,
        "synergy": synergy,
        "fixed_packs": fixed_packs is not None,
        "summary": summary,
        "three_main_decks": dict(group_counts),
        "cards": [
            {
                "name": c["name"],
                "picked": int(n),
                "contested": int(overlap),
                "nonfinal": int(nonfinal),
                "early_cuts": int(early_cuts),
                "played": int(played),
                "avg_pick": round(pos / n, 3) if n else None,
            }
            for c, (n, overlap, played, pos, nonfinal, early_cuts) in zip(
                pool.cards, picked, strict=True
            )
        ],
        "first_pod": sample,
    }
