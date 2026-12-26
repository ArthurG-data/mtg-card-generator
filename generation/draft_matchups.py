"""Round-robin expedition tests on the actual decks from each draft pod."""

from collections import Counter, defaultdict
from itertools import combinations
from math import sqrt

import numpy as np

from generation.archetype_planner import GUILD_PAIRS
from generation.draft_simulation import GROUPS, build, draft_batches, manabase
from generation.expedition import BASICS, GOAL, LIMIT, compile_card, play


def tables(pool, cards, pods, seed):
    for offset, picks, _, _ in draft_batches(pool, pods, seed):
        keep, base, group = build(pool, picks)
        lands, basics = manabase(pool, picks, keep, group)
        for start in range(0, len(picks), 8):
            table = []
            for i in range(start, start + 8):
                deck = [cards[j] for j in picks[i][keep[i] | lands[i]]]
                for c, n in zip(BASICS, basics[i], strict=True):
                    deck.extend([c] * int(n))
                table.append((GUILD_PAIRS[base[i]], GROUPS[group[i]], deck))
            yield offset + start // 8, table


def summarize(records):
    """Cluster scores by table because the same deck faces seven opponents."""
    counts = sum(records.values(), Counter())
    total = counts.total()
    result = {
        "games": total,
        "pods": len(records),
        "wins": counts[1],
        "losses": counts[-1],
        "draws": counts[0],
        "score": None,
        "interval": None,
    }
    if total:
        rate = (counts[1] + 0.5 * counts[0]) / total
        result["score"] = round(rate, 5)
        n = len(records)
        if n >= 30:
            residuals = [r[1] + 0.5 * r[0] - rate * r.total() for r in records.values()]
            margin = 1.96 * sqrt(n / (n - 1) * sum(x * x for x in residuals)) / total
            result["interval"] = [
                round(max(0, rate - margin), 5),
                round(min(1, rate + margin), 5),
            ]
    return result


def run(pool, pods, seed, compare=False):
    cards = [
        compile_card(c, int(m))
        for c, m in zip(pool.cards, pool.production, strict=True)
    ]
    policies = ["keep", "replace"] if compare else ["keep"]
    scores = {p: defaultdict(lambda: defaultdict(Counter)) for p in policies}
    coverage = defaultdict(Counter)
    unseen = defaultdict(Counter)
    samples = {}
    duration = Counter()
    for pod, table in tables(pool, cards, pods, seed):
        rng = np.random.default_rng(np.random.SeedSequence(seed, spawn_key=(1, pod, 8)))
        for pair, _, deck in table:
            spells = [c for c in deck if not c.source]
            unseen[pair].update(c.name for c in spells if c.inert)
            coverage[pair].update(
                seats=1,
                spells=len(spells),
                inert=sum(c.inert for c in spells),
                partial=sum(bool(c.skipped) and not c.inert for c in spells),
            )
        for i, j in combinations(range(8), 2):
            a, b = (table[k][0] for k in (i, j))
            decks = [rng.permutation(table[k][2]).tolist() for k in (i, j)]
            for policy in policies:
                tested = (
                    decks
                    if policy == "keep"
                    else [[c for c in d if not c.inert] for d in decks]
                )
                for first in (0, 1):
                    trace = [] if policy not in samples else None
                    result, turns = play(*tested, first=first, trace=trace)
                    if trace is not None:
                        samples[policy] = {
                            "pairs": [a, b],
                            "colors": [table[k][1] for k in (i, j)],
                            "draw_order": [
                                [c.name for c in reversed(d)] for d in tested
                            ],
                            "rounds": trace,
                            "result": result,
                        }
                    duration[policy] += turns
                    stats = scores[policy]
                    stats["initiative"][pod][result if first == 0 else -result] += 1
                    for pair, opponent, outcome in ((a, b, result), (b, a, -result)):
                        stats[pair][pod][outcome] += 1
                        stats[pair + "/" + opponent][pod][outcome] += 1
    report = {
        "model": "expedition-v1",
        "goal": GOAL,
        "round_limit": LIMIT,
        "pods": pods,
        "seed": seed,
        "games_per_policy": 56 * pods,
        "coverage": {
            pair: {**tally, "inert_copies": dict(unseen[pair].most_common())}
            for pair, tally in coverage.items()
        },
        "skipped": {c.name: list(c.skipped) for c in cards if c.skipped or c.inert},
        "inert": [c.name for c in cards if c.inert],
    }
    for policy, stats in scores.items():
        report[policy] = {
            "mean_rounds": round(duration[policy] / (56 * pods), 3),
            "initiative": summarize(stats["initiative"]),
            "pairs": {p: summarize(stats[p]) for p in GUILD_PAIRS},
            "matchups": {k: summarize(v) for k, v in stats.items() if "/" in k},
            "example": samples[policy],
        }
    return report
