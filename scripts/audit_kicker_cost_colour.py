"""Test a spell lookup and the colour of the cost as readings of a cheap kick."""

import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from scripts import audit_color_generation as audit
from scripts.audit_effect_distributions import catalogue
from scripts.audit_kicker_price import interval, scores
from scripts.audit_kicker_spell_price import EXACT, HAND, fit, shares, spells
from scripts.audit_mana_layers import FOLDS
from scripts.audit_vanilla import development_sample
from scripts.creature_ability_counts import set_draws
from scripts.effect_lookup import STEPS, Lookup
from scripts.kicker_price import COST, SYMBOL
from scripts.spell_price import Price, as_spell

ROOT = Path(__file__).resolve().parents[1]
WORD = "words"
# Every step of the lookup, or only the steps kept on spells. Word price elsewhere.
LOOKUP = "lookup"
KEPT = "kept"
# Forecasts that know how the kick is paid.
BY_COLOUR = "by colour"
DISCOUNT = "discount"
SHIFTED = "shifted"
EXACT_DISCOUNT = "exact discount"
GROUPS = ("in colour", "second colour")
COLOURED = re.compile(r"[wubrg]")


def colours(cost):
    return set(COLOURED.findall("".join(SYMBOL.findall(cost.lower()))))


def second_colour(card):
    """Whether the kicker cost asks for a colour that the mana cost does not."""
    [line] = [
        " ".join(x.split())
        for x in card["text"].lower().splitlines()
        if x.strip().startswith("kicker")
    ]
    return bool(colours(COST.fullmatch(line)[1]) - colours(card["cost"]))


def payments(path, names):
    """How each kicker design is paid, read from the development sample."""
    _, sample = development_sample(path)
    found = {c["name"]: second_colour(c) for _, c in sample if c["name"] in names}
    if set(found) != set(names):
        raise ValueError("The kicker sample changed")
    return found


def steps(rows):
    """Score each lookup step on later spells against their word price."""
    found = defaultdict(list)
    for start, end in FOLDS:
        train = [r for r in rows if r["year"] < start]
        test = [r for r in rows if start <= r["year"] < end]
        look = Lookup(train)
        words = Price(WORD, train).predict(test)
        for r, word in zip(test, words, strict=True):
            step, value = look.price(r["text"]) or (None, word)
            found[step].append(
                ((value - r["mv"]) ** 2, (word - r["mv"]) ** 2, r["set"])
            )
    out = {}
    for step in STEPS:
        reached = found.get(step, [])
        if not reached:
            out[step] = {"spells": 0}
            continue
        means, draws = set_draws(
            np.array([x[:2] for x in reached]), [x[2] for x in reached]
        )
        out[step] = {
            "spells": len(reached),
            "sets": len({x[2] for x in reached}),
            LOOKUP: round(float(means[0]), 4),
            WORD: round(float(means[1]), 4),
            "difference": interval(means - means[1], draws - draws[:, 1:], 0),
        }
    return {
        "spells": sum(len(v) for v in found.values()),
        "no_step": len(found[None]),
        "steps": out,
        "kept": [s for s in STEPS if out[s]["spells"] and out[s]["difference"][0] < 0],
    }


def looked(texts, known):
    """The lookup step and price of each text, from spells of earlier years."""
    made = {}
    for year in sorted({year for _, year in texts.values()}):
        look = Lookup([r for r in known if r["year"] < year])
        made.update({k: look.price(t) for k, (t, y) in texts.items() if y == year})
    return made


def with_lookup(rows, found, kept):
    """Add the lookup forecasts to each design, with the word price elsewhere."""
    for r in rows:
        step, value = found[r["name"]] or (None, None)
        word = r["forecast"][WORD]
        r["step"] = step
        r["forecast"][LOOKUP] = word if step is None else value
        r["forecast"][KEPT] = value if step in kept else word


def gap(rows, name):
    """Mean printed cost minus a forecast, or nothing to add without a design."""
    return float(np.mean([r["cost"] - r["forecast"][name] for r in rows] or [0.0]))


def with_colour(rows, everyone):
    """Add the forecasts that know how the kick is paid, from earlier kicks only."""
    for r in rows:
        if not r["scored"]:
            continue
        earlier = [d for d in rows if d["year"] < r["period"]]
        same = [d for d in earlier if d["second"] == r["second"]]
        second = [d for d in earlier if d["second"]]
        known = [d for d in everyone if d["year"] < r["period"]]
        costs = [d["cost"] for d in known if d["second"] == r["second"]]
        made = r["forecast"]
        made[BY_COLOUR] = float(np.mean(costs or [d["cost"] for d in known]))
        made[SHIFTED] = max(1.0, made[WORD] + gap(same, WORD))
        for name, base in ((DISCOUNT, WORD), (EXACT_DISCOUNT, EXACT)):
            made[name] = (
                max(1.0, made[base] + gap(second, base)) if r["second"] else made[base]
            )
        r["earlier_second_colour"] = len(second)
        r["earlier_gap"] = round(gap(second, WORD), 4)


def split(rows):
    """Printed cost, word price and their gap by how the kick is paid."""
    second = np.array([r["second"] for r in rows], float)
    cost = np.array([r["cost"] for r in rows], float)
    price = np.array([r["forecast"][WORD] for r in rows])
    columns = []
    for member in (1 - second, second):
        if not member.any():
            raise ValueError("Both ways of paying are needed")
        columns += [member, cost * member, price * member, (cost - price) * member]
    means, draws = set_draws(np.column_stack(columns), [r["set"] for r in rows])

    def ratios(values):
        return np.column_stack(
            [values[..., i + j] / values[..., i] for i in (0, 4) for j in (1, 2, 3)]
        )

    means, draws = ratios(means[None])[0], ratios(draws)
    out = {}
    for g, name in enumerate(GROUPS):
        found = [r for r in rows if r["second"] == bool(g)]
        out[name] = {
            "designs": len(found),
            "sets": len({r["set"] for r in found}),
            "mean_cost": round(float(means[3 * g]), 4),
            "mean_price": round(float(means[3 * g + 1]), 4),
            "cost_minus_price": interval(means, draws, 3 * g + 2),
            "costs": shares(r["cost"] for r in found),
        }
    out["second_minus_in"] = {
        "cost": interval(means[3:4] - means[0:1], draws[:, 3:4] - draws[:, 0:1], 0),
        "cost_minus_price": interval(
            means[5:6] - means[2:3], draws[:, 5:6] - draws[:, 2:3], 0
        ),
    }
    return out


def by_set(rows):
    out = []
    for name in sorted({r["set"] for r in rows}, key=lambda s: (year(rows, s), s)):
        found = [r for r in rows if r["set"] == name]
        paid = {r["second"] for r in found}
        out.append(
            {
                "set": name,
                "year": year(rows, name),
                "designs": len(found),
                "paid": GROUPS[paid.pop()] if len(paid) == 1 else "both",
                "mean_cost": round(float(np.mean([r["cost"] for r in found])), 3),
                "mean_price": round(
                    float(np.mean([r["forecast"][WORD] for r in found])), 3
                ),
                "cost_minus_price": round(gap(found, WORD), 3),
            }
        )
    return out


def year(rows, name):
    return min(r["year"] for r in rows if r["set"] == name)


def groups(rows, names):
    """Squared error and bias of each forecast within each way of paying."""
    out = {}
    for g, name in enumerate(GROUPS):
        found = [r for r in rows if r["second"] == bool(g)]
        out[name] = {
            "designs": len(found),
            "sets": len({r["set"] for r in found}),
            "mean_cost": round(float(np.mean([r["cost"] for r in found])), 4),
            "squared_error": {
                m: round(
                    float(
                        np.mean([(r["cost"] - r["forecast"][m]) ** 2 for r in found])
                    ),
                    4,
                )
                for m in names
            },
            "cost_minus_price": {m: round(gap(found, m), 4) for m in names},
        }
    return out


def bodies(everyone):
    """Scored kicks that grow the body: cost against the creature model's price."""
    out = {}
    for g, name in enumerate(GROUPS):
        found = [
            d
            for d in everyone
            if d["kind"] == "body" and d["scored"] and d["second"] == bool(g)
        ]
        out[name] = {
            "designs": len(found),
            "mean_cost": round(float(np.mean([d["cost"] for d in found])), 3),
            "cost_minus_price": round(
                float(np.mean([d["cost"] - d["effect_price"] for d in found])), 3
            ),
        }
    return out


def generated(replay, rows):
    """Costs of generated kicks beside printed kicks paid each way."""
    printed = {
        name: [r["cost"] for r in rows if r["second"] == bool(g)]
        for g, name in enumerate(GROUPS)
    }
    return {
        "cards": replay["cards"],
        "costs": {
            **{name: shares(costs) for name, costs in printed.items()},
            **{k: replay["costs"][k] for k in ("hand", "spell")},
        },
        "mean_cost": {
            **{name: round(float(np.mean(v)), 3) for name, v in printed.items()},
            **{k: replay["mean_cost"][k] for k in ("hand", "spell")},
        },
    }


def run(path):
    known = spells(catalogue(path)[2])[0]
    saved = json.loads((ROOT / "data/kicker_spell_price_v1.json").read_bytes())
    everyone = json.loads((ROOT / "data/kicker_price_v1.json").read_bytes())["designs"]
    paid = payments(path, {d["name"] for d in everyone})
    period = {d["name"]: d["period"] for d in everyone}
    for d in everyone:
        d["second"] = paid[d["name"]]
    rows = [
        dict(r, second=paid[r["name"]], period=period[r["name"]])
        for r in saved["designs"]
    ]
    chosen = steps(known)
    with_lookup(
        rows,
        looked({r["name"]: (r["spell_text"], r["year"]) for r in rows}, known),
        chosen["kept"],
    )
    with_colour(rows, everyone)
    scored = [r for r in rows if r["scored"]]
    names = (WORD, EXACT, BY_COLOUR, DISCOUNT, SHIFTED, EXACT_DISCOUNT, LOOKUP, KEPT)
    against = {
        "one": scores(scored, ("one", HAND, *names)),
        HAND: scores(scored, (HAND, *names)),
        BY_COLOUR: scores(scored, (BY_COLOUR, DISCOUNT, EXACT_DISCOUNT)),
        WORD: scores(scored, (WORD, DISCOUNT, SHIFTED, LOOKUP, KEPT)),
    }
    plain = [r for r in rows if not r["second"]]
    effects = {e["effect"]: e["cards"] for e in saved["replay"]["effects"]}
    reach = looked({e: (as_spell(e.lower()), audit.YEAR) for e in effects}, known)
    return {
        "lookup": {
            **chosen,
            "reach": {
                "printed": shares(str(r["step"]) for r in rows),
                "scored": shares(str(r["step"]) for r in scored),
                "generated": shares(str((v or [None])[0]) for v in reach.values()),
            },
            "generated": [
                {
                    "effect": e,
                    "cards": n,
                    "step": (reach[e] or [None])[0],
                    "price": None if reach[e] is None else round(reach[e][1], 3),
                }
                for e, n in effects.items()
            ],
        },
        "intervals": "estimate, p05, p95 from reweighting whole printed sets",
        "colour": {
            "kicker_designs": dict(Counter(GROUPS[d["second"]] for d in everyone)),
            "all": split(rows),
            "scored": split(scored),
            "by_set": by_set(rows),
        },
        "scored": {
            **{k: v for k, v in against["one"].items() if k != "vs_one"},
            **{f"vs_{k}": v[f"vs_{k}"] for k, v in against.items()},
            "fit": {m: fit(scored, m) for m in ("one", HAND, *names)},
            "groups": groups(scored, ("one", HAND, *names)),
        },
        "all": groups(rows, (HAND, WORD, EXACT, LOOKUP, KEPT)),
        # The generator pays in colour, so these designs are its reference.
        "in_colour": {
            "scored": scores(
                [r for r in plain if r["scored"]], (HAND, "one", WORD, EXACT, LOOKUP)
            ),
            "all": scores(plain, (HAND, WORD, EXACT, LOOKUP)),
        },
        "body_kicks": bodies(everyone),
        "discounts": [
            {"set": name, "earlier_kicks": n, "mana": mana}
            for name, n, mana in sorted(
                {
                    (r["set"], r["earlier_second_colour"], r["earlier_gap"])
                    for r in scored
                    if r["second"]
                }
            )
        ],
        "generated": generated(saved["replay"], rows),
        "useful": against["one"]["vs_one"][DISCOUNT][2] < 0
        and against[HAND][f"vs_{HAND}"][DISCOUNT][2] < 0,
        "designs": [
            {
                **{
                    k: r[k]
                    for k in (
                        "name",
                        "set",
                        "year",
                        "cost",
                        "scored",
                        "second",
                        "spell_text",
                        "step",
                    )
                },
                **{k: r[k] for k in r if k.startswith("earlier_")},
                "forecast": {m: round(v, 3) for m, v in r["forecast"].items()},
            }
            for r in rows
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
