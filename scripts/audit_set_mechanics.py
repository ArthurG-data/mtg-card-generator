"""Paired draft replay of hand-set set mechanics against the linked and count pilots."""

import argparse
import json
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from random import Random

import numpy as np

from generation.color_budget import ColorBudget
from generation.validators import validate_generated_set
from models.color_bodies import training_rows
from models.mana_layers import COLOR_POWER, ability_text, forecast
from models.rules_core import read
from models.vanilla_budget import mana
from scripts import audit_color_generation as audit
from scripts.audit_ability_distribution import compare
from scripts.audit_creature_ability_counts import (
    Fill,
    change,
    diversity,
    editable,
    metrics,
    state_pair,
    targets,
)
from scripts.audit_effect_distributions import catalogue
from scripts.audit_generator_budget import generate
from scripts.audit_linked_creature_effects import eligible, prepare_tables, revise
from scripts.audit_rules_gap import Capture
from scripts.companion_mechanics import reading
from scripts.creature_ability_counts import Counts, describe, printed_rows
from scripts.linked_creature_effects import Model, rows
from scripts.set_mechanics import (
    DESIGNS,
    MINIMUM,
    VOCABULARY,
    apply,
    assign,
    design,
    surcharge,
)

SEEDS = range(521, 561)
METHODS = ("linked", "recent", "paragraphs", "vocabulary")
RUNS = 2000
EXAMPLES = 4
# Rates compared between variants on the same seeds.
PAIRED = (
    "blank",
    "multiple_rules",
    "multiple_paragraphs",
    "multiple_with_payload",
    "mechanic",
    "cycling",
    "entry",
    "unconditional",
    "conditional",
    "tag_draw",
    "repeatable",
    "repeat_draw",
)


def measures(text):
    """The count study's facts, with the mechanic's relation and repeatable effects."""
    values = dict(metrics(text))
    relations = {m.relation for m in reading(text).mechanics}
    found = read(ability_text(text))["effects"]
    values.update(
        apart="apart" in relations,
        tied="linked" in relations,
        held="carrier" in relations,
        repeatable=any(c.often == "repeat" for c in found),
        repeat_draw=any(c.often == "repeat" and c.effect == "draw" for c in found),
    )
    return values


def paragraphs_only(train):
    """The same designs with named mechanics left out of the count."""
    return [
        dict(
            r,
            desc=r["desc"]._replace(
                kinds=tuple(k for k in r["desc"].kinds if k != "mechanic")
            ),
        )
        for r in train
    ]


def alternatives(frames, cards, seeds=SEEDS):
    earlier = [r for r in cards if r["year"] < audit.YEAR]
    train = [r for r in printed_rows(earlier) if not r["desc"].payload]
    narrow = paragraphs_only(train)
    tables = prepare_tables(frames, Model(rows(earlier)))
    fits = {
        "recent": (Counts(train, audit.YEAR, "recent"), Fill(train)),
        "paragraphs": (Counts(narrow, audit.YEAR, "recent"), Fill(narrow)),
    }
    extra = surcharge()
    for seed, (frame, draw_seed) in zip(seeds, frames, strict=True):
        plan = design(seed)
        made = {}
        slots = []
        queries = []
        for pos, (idx, c) in enumerate(
            zip(frame.index, frame.to_dict("records"), strict=True)
        ):
            if not eligible(c):
                continue
            key = f"{seed}:{pos}"
            base = revise(c, tables, "prerequisites", key)
            made[idx] = (key, dict.fromkeys(METHODS, base))
            if editable(c):
                mv, pips = mana(c["mana_cost"])
                slots.append((idx, c, key))
                queries.append(
                    {
                        "mv": mv,
                        "color": audit.color(pips),
                        "rarity": c["rarity_name"],
                        "desc": describe(c["oracle_text"]),
                    }
                )
        for name, (model, fill) in fits.items():
            for (idx, c, key), q, probs in zip(
                slots, queries, model.predict(queries), strict=True
            ):
                target = targets(probs, q["desc"].state, key, "recent")
                made[idx][1][name] = change(c, target, fill, key)
        notes = {}
        priced = {}
        for idx, (key, variant) in made.items():
            variant["vocabulary"] = variant["paragraphs"]
            name = assign(plan, key)
            if not name:
                continue
            entry = VOCABULARY[name]
            result = apply(variant["paragraphs"], entry, extra)
            if isinstance(result, str):
                notes[idx] = {"mechanic": name, "unsupported": result}
                continue
            variant["vocabulary"] = result.card
            priced[idx] = (result.priced, result.surcharge)
            notes[idx] = {
                "mechanic": name,
                "relation": result.relation,
                "price": "earlier years" if entry.known else "relation",
            }
        variants = {m: frame.copy() for m in METHODS}
        for idx, (_, variant) in made.items():
            for m, card in variant.items():
                for field in ("oracle_text", "abilities"):
                    variants[m].at[idx, field] = card[field]
        yield seed, draw_seed, variants, notes, priced


def body_options(train, requests):
    """Body weights, with a chance that an unpriced mechanic took one mana of the cost."""
    requests = list(requests)
    queries = [dict(row, pt=body) for row, prior, _, _ in requests for body in prior]
    if not queries:
        return [{} for _ in requests]
    probabilities = forecast(COLOR_POWER, train, queries)[-1]
    offset = 0
    results = []
    for row, prior, _, extra in requests:
        block = probabilities[offset : offset + len(prior)]
        offset += len(prior)
        mv = row["mv"]
        likelihood = (1 - extra) * block[:, mv - 1]
        if extra and mv > 1:
            likelihood = likelihood + extra * block[:, mv - 2]
        weights = np.array(list(prior.values())) * likelihood
        total = float(weights.sum())
        results.append(
            {
                body: float(w / total)
                for body, w in zip(prior, weights, strict=True)
                if w > 0
            }
            if total > 0
            else {}
        )
    return results


def rebuild(budget, draw_seed, variants, cache, priced):
    """The linked replay's body redraw. `priced` maps a variant to its slots' price texts."""
    pending = []
    requests = {}
    for method, frame in variants.items():
        for pos, (idx, c) in enumerate(
            zip(frame.index, frame.to_dict("records"), strict=True)
        ):
            if not eligible(c):
                continue
            text, extra = c["oracle_text"], 0.0
            if idx in priced.get(method, {}):
                text, extra = priced[method][idx]
            key = (
                c["mana_cost"],
                c["rarity_name"],
                c["type_line"].split(" — ")[0],
                tuple(c["keywords"]),
                tuple(c["abilities"]),
                text,
                extra,
            )
            if key not in cache and key not in requests:
                prepared = budget._prepare(dict(c, oracle_text=text))
                if isinstance(prepared, str):
                    cache[key] = None
                else:
                    requests[key] = (*prepared, extra)
            pending.append((method, pos, idx, key))
    for key, options in zip(
        requests, body_options(budget.train, requests.values()), strict=True
    ):
        cache[key] = (
            (list(options), list(options.values()), requests[key][2])
            if options
            else None
        )
    fallback = Counter()
    for method, pos, idx, key in pending:
        if cache[key] is None:
            fallback[method] += 1
            continue
        choices, weights, delta = cache[key]
        power, toughness = Random(f"{draw_seed}:{pos}:color-body").choices(
            choices, weights=weights
        )[0]
        variants[method].loc[idx, ["power", "toughness", "stats"]] = [
            power - delta,
            toughness - delta,
            power + toughness - 2 * delta,
        ]
    for method, frame in variants.items():
        check = validate_generated_set(frame, require_synthesis=True)
        if not check.is_valid:
            raise ValueError((method, check.errors))
    return fallback


def observe(seed, variants, notes):
    results = []
    frames = [variants[m] for m in METHODS]
    for idx, *cards in zip(
        frames[0].index, *(f.to_dict("records") for f in frames), strict=True
    ):
        base = cards[0]
        if not eligible(base):
            continue
        mv, pips = mana(base["mana_cost"])
        r = {
            "seed": seed,
            "mv": mv,
            "color": audit.color(pips),
            "rarity": base["rarity_name"],
            "cost": base["mana_cost"],
            "editable": editable(base),
            "note": notes.get(idx),
            "rules": {},
            "text": {},
        }
        cache = {}
        for m, c in zip(METHODS, cards, strict=True):
            if any(
                c[k] != base[k]
                for k in ("keywords", "type_line", "rarity_name", "mana_cost")
            ):
                raise ValueError("Changed slot")
            text = c["oracle_text"]
            if text not in cache:
                cache[text] = measures(text)
            r["rules"][m] = cache[text]
            r["text"][m] = text
            r[m] = audit.starting(c)
        if r["text"]["vocabulary"] != r["text"]["paragraphs"] and not (
            r["note"] and "relation" in r["note"]
        ):
            raise ValueError("Unrecorded mechanic")
        if not r["editable"] and r["text"]["paragraphs"] != r["text"]["linked"]:
            raise ValueError("Changed a protected effect")
        results.append(r)
    return results


def batch(drafts):
    budget = ColorBudget(audit.YEAR)
    cache = {}
    result = []
    status = Counter()
    for seed, draw_seed, variants, notes, priced in drafts:
        texts = {"vocabulary": priced}
        status.update(rebuild(budget, draw_seed, variants, cache, texts))
        result.extend(observe(seed, variants, notes))
        print("Validated", seed, flush=True)
    return result, status


def seed_draws(totals):
    """Reweight whole seeds. `totals` is seeds by columns."""
    weights = np.random.default_rng(21).exponential(size=(RUNS, len(totals)))
    return weights @ totals


def interval(estimate, draws):
    low, high = np.quantile(draws, [0.05, 0.95])
    return [round(float(x), 3) for x in (estimate, low, high)]


def paired(samples, a, b):
    """Rates per 100 creature slots, b minus a, on the same seeds."""
    seeds = sorted({r["seed"] for r in samples})
    place = {s: i for i, s in enumerate(seeds)}
    totals = np.zeros((len(seeds), 1 + 2 * len(PAIRED)))
    for r in samples:
        row = totals[place[r["seed"]]]
        row[0] += 1
        for j, k in enumerate(PAIRED):
            row[1 + j] += r["rules"][a][k]
            row[1 + len(PAIRED) + j] += r["rules"][b][k]
    n = len(PAIRED)

    def gap(t):
        return 100 * (t[..., 1 + n :] - t[..., 1 : 1 + n]) / t[..., :1]

    estimate, draws = gap(totals.sum(0)), gap(seed_draws(totals))
    return {k: interval(estimate[j], draws[:, j]) for j, k in enumerate(PAIRED)}


def repeats(samples, a, b):
    """Extra copies per 100 nonblank rules texts within a set, b minus a."""
    seeds = sorted({r["seed"] for r in samples})
    totals = np.zeros((len(seeds), 4))
    for i, seed in enumerate(seeds):
        for j, m in enumerate((a, b)):
            d = diversity((seed, r["text"][m]) for r in samples if r["seed"] == seed)
            totals[i, 2 * j : 2 * j + 2] = d["texts"], d["extra_copies"]

    def gap(t):
        return 100 * (t[..., 3] / t[..., 2] - t[..., 1] / t[..., 0])

    return interval(gap(totals.sum(0)), gap(seed_draws(totals)))


def body_shift(samples, group):
    """Mean power plus toughness, `vocabulary` minus `paragraphs`, for changed slots."""
    seeds = sorted({r["seed"] for r in samples})
    place = {s: i for i, s in enumerate(seeds)}
    totals = defaultdict(lambda: np.zeros((len(seeds), 2)))
    for r in samples:
        note = r["note"]
        if note and "relation" in note:
            delta = sum(r["vocabulary"]) - sum(r["paragraphs"])
            totals[group(note)][place[r["seed"]]] += [1, delta]
    out = {}
    for name, t in sorted(totals.items()):
        draws = seed_draws(t)
        keep = draws[:, 0] > 0
        out[name] = {
            "cards": int(t[:, 0].sum()),
            "mean_change": interval(
                t[:, 1].sum() / t[:, 0].sum(), draws[keep, 1] / draws[keep, 0]
            ),
        }
    return out


def by_design(samples):
    out = {}
    for plan in DESIGNS:
        group = [r for r in samples if design(r["seed"]) is plan]
        notes = [r["note"] for r in group if r["note"]]
        sets = defaultdict(Counter)
        for r in group:
            sets[r["seed"]]["slots"] += 1
            sets[r["seed"]]["achieved"] += r["rules"]["vocabulary"]["mechanic"]
        mechanics = {}
        for name in sorted(plan.weights):
            mine = [n for n in notes if n["mechanic"] == name]
            mechanics[name] = {
                "assigned": len(mine),
                "relations": dict(
                    Counter(n["relation"] for n in mine if "relation" in n)
                ),
                "unsupported": dict(
                    Counter(n["unsupported"] for n in mine if "unsupported" in n)
                ),
            }
        out[plan.name] = {
            "requested_percent": round(100 * plan.rate, 1),
            "weights": plan.weights,
            "sets": len(sets),
            "slots": len(group),
            "assigned": len(notes),
            "unsupported": sum("unsupported" in n for n in notes),
            "achieved": sum("relation" in n for n in notes),
            "achieved_percent_by_set": sorted(
                round(100 * c["achieved"] / c["slots"], 1) for c in sets.values()
            ),
            "mechanics": mechanics,
        }
    return out


def examples(samples):
    """The first few changed and unsupported slots of each kind, for inspection."""
    shown = defaultdict(list)
    for r in samples:
        note = r["note"]
        if not note:
            continue
        key = note["mechanic"] + ": " + note.get("relation", note.get("unsupported"))
        if len(shown[key]) < EXAMPLES:
            shown[key].append(
                {
                    "seed": r["seed"],
                    "cost": r["cost"],
                    "rarity": r["rarity"],
                    "before": r["text"]["paragraphs"],
                    "after": r["text"]["vocabulary"],
                    "body_before": list(r["paragraphs"]),
                    "body_after": list(r["vocabulary"]),
                }
            )
    return dict(sorted(shown.items()))


def narrow_pair(v):
    return (
        0 if v["no_paragraph"] else 1 + int(v["multiple_paragraphs"]),
        int(v["entry"]),
    )


def joint(real, samples, pair):
    observed = [dict(r, pt=pair(r["values"])) for r in real]
    made = [dict(r, **{m: pair(r["rules"][m]) for m in METHODS}) for r in samples]
    found = audit.compare(observed, made, methods=METHODS)
    return {
        "tv": {m: round(found[m]["tv"], 6) for m in METHODS},
        "change_from_linked_90": audit.uncertainty(observed, made, methods=METHODS),
        "change_from_recent_90": audit.uncertainty(observed, made, methods=METHODS[1:]),
    }


def vocabulary(train):
    earlier = Counter(k for r in train for k in r["facts"] if k.startswith("keyword: "))
    out = {}
    for e in VOCABULARY.values():
        designs = earlier["keyword: " + e.name]
        if e.known != (designs >= MINIMUM):
            raise ValueError((e.name, designs))
        out[e.name] = {
            "domain": e.domain,
            "delivery": e.delivery,
            "relations": list(e.relations),
            "earlier_designs": designs,
            "price": "earlier years" if e.known else "relation",
        }
    return out


def report(cards, samples, status):
    real = [
        dict(c, color=audit.color(c["pips"]), values=measures(c["text"]))
        for c in cards
        if c["year"] >= audit.YEAR
    ]
    reference = [(r["set"], audit.cell(r), r["values"]) for r in real]
    variants = {}
    for m in METHODS:
        proposed = [(r["seed"], audit.cell(r), r["rules"][m]) for r in samples]
        check = compare(reference, proposed)
        variants[m] = {
            "rates": check["rates"],
            "slices": {k: v["rates"] for k, v in check["slices"].items()},
            "entry_gradient_gap": check["gap_3plus_minus_1to2_90"]["entry"],
            "fallback": status[m],
            "new_body": sum(r[m] != r["linked"] for r in samples),
            "new_text": sum(r["text"][m] != r["text"]["linked"] for r in samples),
            "diversity": diversity((r["seed"], r["text"][m]) for r in samples),
            "raw": {k: sum(v[k] for _, _, v in proposed) for k in proposed[0][2]},
        }
    by_set = defaultdict(Counter)
    for r in real:
        by_set[r["set"]]["cards"] += 1
        by_set[r["set"]]["mechanic"] += r["values"]["mechanic"]
    return {
        "seeds": [SEEDS.start, SEEDS.stop - 1],
        "cards": len(samples),
        "editable": sum(r["editable"] for r in samples),
        "matched": {k: check[k] for k in ("printed", "generated", "cells")},
        "rates": "per 100 matched cards, slices ordered printed then generated",
        "gap_90": "generated minus printed, p05, p95",
        "printed_diversity": diversity((r["set"], r["text"]) for r in real),
        "printed_mechanic_percent_by_set": {
            s: round(100 * c["mechanic"] / c["cards"], 1)
            for s, c in sorted(by_set.items())
        },
        "variants": variants,
        "paired": {
            "note": "per 100 creature slots on the same seeds, second minus first, p05, p95",
            **{
                f"{b} minus {a}": dict(
                    paired(samples, a, b), repeated_text=repeats(samples, a, b)
                )
                for a, b in (
                    ("recent", "vocabulary"),
                    ("paragraphs", "vocabulary"),
                    ("linked", "vocabulary"),
                    ("recent", "paragraphs"),
                )
            },
        },
        "designs": by_design(samples),
        "surcharge": surcharge(),
        "body_change": {
            "note": "power plus toughness, vocabulary minus paragraphs, p05, p95 by seed",
            "by_price": body_shift(samples, lambda n: f"{n['price']}, {n['relation']}"),
            "by_mechanic": body_shift(
                samples, lambda n: f"{n['mechanic']}, {n['relation']}"
            ),
        },
        "examples": examples(samples),
        "count_entry": joint(real, samples, state_pair),
        "paragraph_entry": joint(real, samples, narrow_pair),
        "bodies": audit.compare(real, samples, methods=METHODS),
        "body_tv_change_from_linked_90": audit.uncertainty(
            real, samples, methods=METHODS
        ),
        "body_tv_change_from_recent_90": audit.uncertainty(
            real, samples, methods=METHODS[1:]
        ),
    }


def run(path, workers):
    cards = [r for r in catalogue(path)[2] if r["host"] == "Creature"]
    train = [r for r in training_rows() if r["year"] < audit.YEAR]
    labels = vocabulary(train)
    capture = Capture()
    _, status, _ = generate(SEEDS, builders={"current": capture})
    if status["current_valid"] != len(SEEDS):
        raise ValueError(status)
    drafts = list(alternatives(capture.frames, cards))
    samples = []
    fallback = Counter()
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for group, counts in pool.map(
            batch, [drafts[i::workers] for i in range(workers)]
        ):
            samples.extend(group)
            fallback.update(counts)
    samples.sort(key=lambda r: r["seed"])
    return {"vocabulary": labels, "drafts": report(cards, samples, fallback)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    args.out.write_text(
        json.dumps(
            run(args.catalog, args.workers), sort_keys=True, indent=2, allow_nan=False
        )
        + "\n"
    )
