"""Test whether a spell price forecasts the printed cost of a kicked effect."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from scipy.stats import spearmanr

from generation.color_budget import ColorBudget
from scripts import audit_color_generation as audit
from scripts.audit_effect_distributions import catalogue
from scripts.audit_generator_budget import generate
from scripts.audit_kicker_price import designs, interval, scores
from scripts.audit_mana_layers import FOLDS
from scripts.audit_rules_gap import Capture
from scripts.audit_set_mechanics import SEEDS, alternatives, rebuild, seed_draws
from scripts.creature_ability_counts import set_draws
from scripts.kicker_price import mana, plain_text, spell_price, spell_text
from scripts.set_mechanics import TIES, VOCABULARY, check, design, paid
from scripts.spell_price import METHODS, SPEEDS, Price, as_spell, paragraphs

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = "mean"
# The exact spell where one exists, the chosen price elsewhere.
EXACT = "exact first"
# The merged replay's rule: two mana on a creature of three or less, three above.
HAND = "hand"


def spells(eligible):
    """One-paragraph instants and sorceries, and how many spells there were."""
    found = [r for r in eligible if r["host"] in SPEEDS]
    kept = [r for r in found if len(paragraphs(r["text"])) == 1]
    return kept, {
        "instants_and_sorceries": len(found),
        "one_paragraph": len(kept),
        "by_speed": dict(Counter(r["host"] for r in kept)),
    }


def selection(rows):
    """Forecast later spells from earlier ones and choose the lowest squared error."""
    names = (REFERENCE, *METHODS)
    errors, groups, folds = [], [], {}
    for start, end in FOLDS:
        train = [r for r in rows if r["year"] < start]
        test = [r for r in rows if start <= r["year"] < end]
        actual = np.array([r["mv"] for r in test], float)
        made = np.column_stack(
            [
                np.full(len(test), np.mean([r["mv"] for r in train])),
                *(Price(m, train).predict(test) for m in METHODS),
            ]
        )
        fold = (made - actual[:, None]) ** 2
        folds[str(start)] = {
            "train": len(train),
            "spells": len(test),
            "squared_error": {
                m: round(float(v), 4) for m, v in zip(names, fold.mean(0), strict=True)
            },
        }
        errors.append(fold)
        groups += [r["set"] for r in test]
    errors = np.concatenate(errors)
    means, draws = set_draws(errors, groups)
    gaps = draws - draws[:, :1]
    error = {m: round(float(v), 4) for m, v in zip(names, means, strict=True)}
    return {
        "spells": len(errors),
        "sets": len(set(groups)),
        "squared_error": error,
        "vs_mean": {
            m: interval(means - means[0], gaps, i) for i, m in enumerate(names) if i
        },
        "by_period": folds,
        "chosen": min(METHODS, key=error.get),
    }


def forecasts(found, rows):
    """Each kicked effect priced as a spell by fits on spells from earlier years."""
    made = {}
    for year in sorted({d["year"] for d in found}):
        batch = [d for d in found if d["year"] == year]
        train = [r for r in rows if r["year"] < year]
        asked = [
            {
                "text": as_spell(d["effect"]),
                "host": "Instant" if "flash" in d["plain"]["keys"] else "Sorcery",
                "pips": d["plain"]["pips"],
                "year": year,
            }
            for d in batch
        ]
        prices = {m: Price(m, train).predict(asked) for m in METHODS}
        for i, (d, ask) in enumerate(zip(batch, asked, strict=True)):
            made[d["name"]] = {
                "spell_text": ask["text"],
                "speed": ask["host"],
                "earlier_spells": len(train),
                **{m: float(prices[m][i]) for m in METHODS},
            }
    return made


def fit(rows, name):
    """How one forecast sits against the printed costs."""
    cost = np.array([r["cost"] for r in rows], float)
    price = np.array([r["forecast"][name] for r in rows], float)
    rounded = np.maximum(1, np.rint(price))
    means, draws = set_draws((cost - price)[:, None], [r["set"] for r in rows])
    return {
        "mean_price": round(float(price.mean()), 4),
        "cost_minus_price": interval(means, draws, 0),
        "pearson": round(float(np.corrcoef(price, cost)[0, 1]), 4),
        "spearman": round(float(spearmanr(price, cost)[0]), 4),
        "rounded_exact": int((rounded == cost).sum()),
        "rounded_within_one": int((abs(rounded - cost) <= 1).sum()),
    }


def by_cost(rows, name):
    """Mean forecast at each printed cost, to show how far the forecast spreads."""
    return {
        str(cost): {
            "designs": sum(r["cost"] == cost for r in rows),
            "mean_price": round(
                float(
                    np.mean([r["forecast"][name] for r in rows if r["cost"] == cost])
                ),
                3,
            ),
        }
        for cost in sorted({r["cost"] for r in rows})
    }


def others(rows, everyone):
    """Mean kicker cost of the designs in every other set."""
    return {
        r["name"]: float(np.mean([d["cost"] for d in everyone if d["set"] != r["set"]]))
        for r in rows
    }


def tested(saved, prices, chosen):
    """Effect designs with every forecast of their kicker cost."""
    rows = []
    apart = others(saved, saved)
    for d in saved:
        if d["kind"] != "effect":
            continue
        price = prices[d["name"]]
        exact = d["spell_price"]
        made = {
            "others": apart[d["name"]],
            **{m: price[m] for m in METHODS},
            "creature": d["effect_price"],
            EXACT: price[chosen] if exact is None else exact,
            HAND: 2.0 if d["mv"] <= 3 else 3.0,
        }
        if d["scored"]:
            made["one"] = d["forecast"]["one"]
        if exact is not None:
            made["exact"] = exact
        rows.append(
            {
                **{
                    k: d[k] for k in ("name", "set", "year", "cost", "effect", "scored")
                },
                "spell_text": price["spell_text"],
                "speed": price["speed"],
                "earlier_spells": price["earlier_spells"],
                "forecast": made,
            }
        )
    return rows


def kicked(text):
    """The kicker line's place, its cost in mana and the paragraph it buys."""
    lines = text.splitlines()
    [i] = [i for i, x in enumerate(lines) if x.startswith("Kicker ")]
    return i, mana(lines[i].lower()), lines[i + 1][len(TIES["kicker"]) :]


def shares(costs):
    return {str(k): v for k, v in sorted(Counter(costs).items())}


def replay(cards, known, chosen, printed):
    """Give generated kicker creatures the spell price of their kicked paragraph."""
    seeds = [s for s in SEEDS if design(s).name == "kicker"]
    capture = Capture()
    _, status, _ = generate(seeds, builders={"current": capture})
    if status["current_valid"] != len(seeds):
        raise ValueError(status)
    budget = ColorBudget(audit.YEAR)
    price = Price(chosen, [r for r in known if r["year"] < audit.YEAR])
    cache = {}
    rows = []
    for seed, draw_seed, variants, notes, _ in alternatives(
        capture.frames, cards, seeds=seeds
    ):
        tied = [i for i, n in notes.items() if n.get("relation") == "tied"]
        hand = variants["vocabulary"]
        spell = hand.copy()
        before = dict(
            zip(hand.index, variants["paragraphs"].to_dict("records"), strict=True)
        )
        made = dict(zip(hand.index, hand.to_dict("records"), strict=True))
        asked = [
            {
                "text": as_spell(kicked(made[i]["oracle_text"])[2].lower()),
                "host": "Instant" if "Flash" in made[i]["keywords"] else "Sorcery",
                "pips": "".join(made[i]["colors"]),
                "year": audit.YEAR,
            }
            for i in tied
        ]
        for i, ask, value in zip(tied, asked, price.predict(asked), strict=True):
            card = made[i]
            lines = card["oracle_text"].splitlines()
            at, old, effect = kicked(card["oracle_text"])
            cost = max(1, int(np.rint(value)))
            lines[at] = "Kicker " + paid(cost, card)
            new = dict(card, oracle_text="\n".join(lines))
            check(before[i], new, VOCABULARY["kicker"], "tied")
            spell.at[i, "oracle_text"] = new["oracle_text"]
            rows.append(
                {
                    "seed": seed,
                    "idx": i,
                    "mana_cost": card["mana_cost"],
                    "effect": effect,
                    "spell_text": ask["text"],
                    "speed": ask["host"],
                    "price": round(float(value), 3),
                    "hand": old,
                    "spell": cost,
                    "text": new["oracle_text"],
                }
            )
        frames = {"hand": hand, "spell": spell}
        plain = {
            m: {i: (plain_text(f.at[i, "oracle_text"]), 0.0) for i in tied}
            for m, f in frames.items()
        }
        # Raises unless both sets validate.
        rebuild(budget, draw_seed, frames, cache, plain)
        for r in rows:
            if r["seed"] == seed:
                body = audit.starting(spell.loc[r["idx"]])
                if body != audit.starting(hand.loc[r["idx"]]):
                    raise ValueError("The kicker cost moved a body")
                r["body"] = list(body)
    place = {s: i for i, s in enumerate(seeds)}
    totals = np.zeros((len(seeds), 3))
    for r in rows:
        totals[place[r["seed"]]] += [1, r["hand"], r["spell"]]
    draws = seed_draws(totals)
    gap = (draws[:, 2] - draws[:, 1]) / draws[:, 0]
    low, high = np.quantile(gap, [0.05, 0.95])
    effects = Counter(r["effect"] for r in rows)
    index = defaultdict(list)
    for r in known:
        index[spell_text(r["text"])].append(r)
    exact = {e: spell_price(as_spell(e.lower()), audit.YEAR, index) for e in effects}
    return {
        "seeds": seeds,
        "cards": len(rows),
        "earlier_spells": len(price.mv),
        "validated_sets": 2 * len(seeds),
        "bodies_changed": 0,
        "changed_costs": sum(r["hand"] != r["spell"] for r in rows),
        "distinct_effects": len(effects),
        "effects_with_exact_spell": sum(v is not None for v in exact.values()),
        "costs": {
            "hand": shares(r["hand"] for r in rows),
            "spell": shares(r["spell"] for r in rows),
            "printed": shares(printed),
        },
        "mean_cost": {
            "hand": round(float(np.mean([r["hand"] for r in rows])), 3),
            "spell": round(float(np.mean([r["spell"] for r in rows])), 3),
            "printed": round(float(np.mean(printed)), 3),
        },
        "spell_minus_hand": [
            round(float(x), 3)
            for x in ((totals[:, 2].sum() - totals[:, 1].sum()) / len(rows), low, high)
        ],
        "effects": [
            {
                "effect": effect,
                "cards": n,
                "price": [
                    f([r["price"] for r in rows if r["effect"] == effect])
                    for f in (min, max)
                ],
                "exact": exact[effect],
                "costs": shares(r["spell"] for r in rows if r["effect"] == effect),
            }
            for effect, n in effects.most_common()
        ],
        "examples": [{k: v for k, v in r.items() if k != "idx"} for r in rows[:6]],
    }


def run(path):
    eligible = catalogue(path)[2]
    rows, kept = spells(eligible)
    chosen_by = selection(rows)
    chosen = chosen_by["chosen"]
    found, _ = designs(path)
    saved = json.loads((ROOT / "data/kicker_price_v1.json").read_bytes())["designs"]
    if sorted(d["name"] for d in found) != sorted(d["name"] for d in saved):
        raise ValueError("The kicker sample changed")
    effect = [d for d in found if d["kind"] == "effect"]
    rows = tested(saved, forecasts(effect, rows), chosen)
    scored = [r for r in rows if r["scored"]]
    matched = [r for r in rows if "exact" in r["forecast"]]
    main = scores(scored, ("one", *METHODS, "creature", EXACT, HAND))
    useful = main["vs_one"][chosen][2] < 0
    return {
        "spells": kept,
        "selection": chosen_by,
        "intervals": "estimate, p05, p95 from reweighting whole printed sets",
        "scored": {
            **main,
            **{m: fit(scored, m) for m in ("one", *METHODS, EXACT, HAND)},
        },
        "all": {
            **scores(rows, ("others", *METHODS, EXACT, HAND)),
            **{m: fit(rows, m) for m in (*METHODS, EXACT, HAND)},
        },
        "against_hand": {
            "scored": scores(scored, (HAND, chosen, EXACT)),
            "all": scores(rows, (HAND, chosen, EXACT)),
        },
        "matched": {
            **scores(matched, ("others", chosen, "exact")),
            **{m: fit(matched, m) for m in (chosen, "exact")},
        },
        "by_cost": {m: by_cost(scored, m) for m in (chosen, EXACT)},
        "useful": useful,
        "replay": replay(
            [r for r in eligible if r["host"] == "Creature"],
            spells(eligible)[0],
            chosen,
            [r["cost"] for r in rows],
        )
        if useful
        else None,
        "designs": [
            {
                **r,
                "forecast": {m: round(v, 3) for m, v in r["forecast"].items()},
            }
            for r in sorted(rows, key=lambda r: (r["year"], r["set"], r["name"]))
        ],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.write_text(
        json.dumps(run(args.catalog), sort_keys=True, indent=2, allow_nan=False) + "\n"
    )
