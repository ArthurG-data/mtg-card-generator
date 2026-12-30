"""Draft replay comparing mana-value and color_power_v2 strength bounds on listed effects."""

import argparse
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path
from random import Random

import numpy as np

from generation.color_budget import ColorBudget
from generation.validators import validate_generated_set
from models.vanilla_budget import mana
from scripts import audit_color_generation as audit
from scripts import audit_effect_weights as single
from scripts import audit_listed_effects as first
from scripts import audit_listed_sound as sound_mod
from scripts import audit_pair_weights_confirmation as confirmation
from scripts import audit_paragraph_bank as banked
from scripts import audit_trigger_mix as mixed
from scripts.audit_ability_census import printed
from scripts.audit_effect_distributions import catalogue
from scripts.audit_linked_creature_effects import eligible
from scripts.audit_set_mechanics import paragraphs_only
from scripts.creature_ability_counts import printed_rows
from scripts.listed_effects import (
    collect as collect_listed,
    composed,
    families,
    masked_wide,
    named,
)
from scripts.own_triggers import COLLECTED, Memory, standalone
from scripts.pair_weights import saved
from scripts.paragraph_bank import WINDOW, Bank, collect, portable
from scripts.paragraph_strength import (
    NEUTRAL_BODY,
    PRICE_ALLOWANCE,
    BoundedListed,
    PriceModel,
    mv_bounds,
)
from scripts.trigger_mix import Mix

FIT = {"fit": range(481, 521)}
SETS = {"first": range(761, 801), "second": range(801, 841)}
PAIRED, WIDER = first.PAIRED, sound_mod.WIDER
NEAR_V, PRICED, BOUNDED = "near", "priced", "bounded"
ALL = (PAIRED, WIDER, NEAR_V, PRICED, BOUNDED)
LISTED = (WIDER, NEAR_V, PRICED, BOUNDED)
CANDIDATES = (NEAR_V, PRICED, BOUNDED)
WIDER_MOVED = 1.0
SHARING_STEP = 1.0

CRITERIA_NAMES = (
    "no common kind moved away from wider by > 1",
    "sharing did not rise by > 1 against wider",
    "zero rewritten paragraphs printed above mv + 1",
    "zero rewritten paragraphs priced above +0.75 at 1/1",
    "listed creatures priced above +0.75 at 1/1 fell",
)


def build_capped(cards, types):
    """Wider bank with lead-aware composed mana values and capitalised cost words."""
    earlier = [r for r in cards if r["year"] < audit.YEAR]
    all_train = paragraphs_only(
        [r for r in printed_rows(earlier) if not r["desc"].payload]
    )
    train = [r for r in all_train if r["year"] >= WINDOW]
    bank_found = list(collect(train))
    bank_kept, _ = portable(bank_found, set(types), costs=True)
    bank = Bank(all_train, bank_found, bank_kept)
    found = list(collect(train, COLLECTED))
    kept, _ = portable(found, set(types), costs=True)
    kept, _ = standalone(kept)
    recent = [r for r in printed_rows(cards) if WINDOW <= r["year"] < audit.YEAR]
    seen = list(collect_listed(paragraphs_only(recent)))
    held, dropped = portable(
        seen, set(types), payload=True, mask=masked_wide, costs=True
    )
    held, more = standalone([p._replace(text=named(p.text)) for p in held])
    loose, _ = portable(
        seen, set(types), payload=True, mask=masked_wide, lead_sets=1, costs=True
    )
    loose, _ = standalone([p._replace(text=named(p.text)) for p in loose])
    made = composed(
        [*kept, *held], loose, seen, strict=True, lead_mv=True, costs=True
    )
    return (bank, train, found, kept, seen, held, made), dropped + more


def draws(wide, capped, variant, weights, scorer):
    """Each variant's bank and draws. Paired and wider stay identical to PR #62."""
    if variant == PAIRED:
        return wide, first.draws(wide, PAIRED, weights)
    parts = wide if variant == WIDER else capped
    _, train, found, kept, seen, held, made = parts
    mix = Mix(train, found, kept, weights)
    settings = {
        WIDER: (None, None),
        NEAR_V: ("near", None),
        PRICED: (None, PRICE_ALLOWANCE),
        BOUNDED: ("ceil1", PRICE_ALLOWANCE),
    }
    mv_mode, price_tol = settings[variant]
    listed = BoundedListed(
        seen,
        held,
        made,
        back_off=True,
        mv_mode=mv_mode,
        price_tol=price_tol,
        scorer=scorer,
    )
    listed.memory = Memory()
    mix.own.memory = mix.spare.memory = listed.memory
    return parts, (mix, listed)


def replay(frames, cards, made, seeds):
    """The same drafts under all five variants."""
    runs = [first.texts(frames, cards, *made[m], seeds) for m in ALL]
    for (seed, draw_seed, *head), *rest in zip(*runs, strict=True):
        groups = [head, *(found[2:] for found in rest)]
        yield (
            seed,
            draw_seed,
            *(
                {m: part[i][banked.NEW] for m, part in zip(ALL, groups, strict=True)}
                for i in range(3)
            ),
        )


def observe(seed, variants, notes, methods=ALL):
    """Observed creatures across variants, keeping front types and keywords for pricing."""
    out = []
    frames = [variants[m] for m in methods]
    for idx, *cards in zip(
        frames[0].index, *(f.to_dict("records") for f in frames), strict=True
    ):
        base = cards[0]
        if not eligible(base):
            continue
        if any(
            c[k] != base[k]
            for c in cards
            for k in ("keywords", "type_line", "rarity_name", "mana_cost")
        ):
            raise ValueError("Changed slot")
        mv, pips = mana(base["mana_cost"])
        front = [
            t
            for t in base["type_line"].split(" — ")[0].split()
            if t in {"Creature", "Artifact", "Enchantment"}
        ]
        out.append(
            {
                "seed": seed,
                "mv": mv,
                "pips": pips,
                "rarity": base["rarity_name"],
                "cost": base["mana_cost"],
                "keywords": list(base["keywords"]),
                "front": front,
                "text": {m: banked.rules(c) for m, c in zip(methods, cards, strict=True)},
                "body": {
                    m: [int(x) for x in audit.starting(c)]
                    for m, c in zip(methods, cards, strict=True)
                },
                "unsupported": {
                    m: "unsupported" in notes[m].get(idx, {}) for m in methods
                },
            }
        )
    return out


def body_options_fast(scorer, requests):
    """Exact equivalent of audit_set_mechanics.body_options using a pre-fitted PriceModel."""
    requests = list(requests)
    queries = [dict(row, pt=body) for row, prior, _, _ in requests for body in prior]
    if not queries:
        return [{} for _ in requests]
    probabilities = scorer.probabilities(queries)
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


def rebuild_fast(budget, scorer, draw_seed, variants, cache, priced):
    """Exact equivalent of audit_set_mechanics.rebuild without re-fitting per seed."""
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
        requests, body_options_fast(scorer, requests.values()), strict=True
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


def batch(drafts, methods=ALL, scorer=None):
    budget = ColorBudget(audit.YEAR)
    scorer = PriceModel(audit.YEAR) if scorer is None else scorer
    cache = {}
    rows = []
    status = Counter()
    for seed, draw_seed, variants, notes, priced in drafts:
        status.update(rebuild_fast(budget, scorer, draw_seed, variants, cache, priced))
        rows.extend(observe(seed, variants, notes, methods))
        print("Validated", seed, flush=True)
    return rows, status


def redrawn(drafts, workers, methods=ALL, scorer=None):
    if not drafts:
        return [], Counter()
    if workers == 1:
        parts = [batch(drafts, methods=methods, scorer=scorer)]
    else:
        chunks = min(workers, len(drafts))
        size = (len(drafts) + chunks - 1) // chunks
        batches = [drafts[i : i + size] for i in range(0, len(drafts), size)]
        run_batch = partial(batch, methods=methods)
        with ProcessPoolExecutor(max_workers=chunks) as pool:
            parts = list(pool.map(run_batch, batches))
    samples = [row for rows, _ in parts for row in rows]
    fallback = sum((count for _, count in parts), Counter())
    return samples, fallback


def _paired_rate(seeds, per_seed_a, per_seed_b, names):
    """Paired rate per 100 and 90% seed-bootstrap interval across `seeds`."""
    totals = np.zeros((len(seeds), 4))
    for i, seed in enumerate(seeds):
        na, ka = per_seed_a[seed]
        nb, kb = per_seed_b[seed]
        totals[i] = na, ka, nb, kb

    def rates(t):
        return 100 * np.stack((t[..., 1] / t[..., 0], t[..., 3] / t[..., 2]), axis=-1)

    base = rates(totals.sum(0))
    drawn = rates(banked.seed_draws(totals))
    return {
        names[0]: round(float(base[0]), 3),
        names[1]: round(float(base[1]), 3),
        f"{names[0]}_count": int(totals[:, 1].sum()),
        f"{names[0]}_total": int(totals[:, 0].sum()),
        f"{names[1]}_count": int(totals[:, 3].sum()),
        f"{names[1]}_total": int(totals[:, 2].sum()),
        "change": banked.interval(base[1] - base[0], drawn[:, 1] - drawn[:, 0]),
    }


def strength_metrics(samples, made, bounds, scorer, new):
    """Strength and MV-transfer metrics for `new` paired against `wider`."""
    seeds = sorted({r["seed"] for r in samples})

    def rewrite_counts(variant):
        by_seed = {s: [0, 0, 0, 0, 0, 0, 0] for s in seeds}
        for row in made[variant][1][1].rewrites:
            s = row["seed"]
            mv = row["mv"]
            lo, hi = bounds[row["paragraph"].lower()]
            ov = row["overshoot_11"]
            bucket = by_seed[s]
            bucket[0] += 1
            bucket[1] += int(lo > mv + 1)
            bucket[2] += int(lo > mv)
            bucket[3] += int(lo > mv + 1 or hi < mv - 1)
            bucket[4] += int(ov > 0.50)
            bucket[5] += int(ov > PRICE_ALLOWANCE)
            bucket[6] += int(ov > 1.00)
        return by_seed

    def card_counts(variant):
        by_seed = {s: [0, 0, 0, 0, 0] for s in seeds}
        for r in samples:
            txt = r["text"][variant]
            if not any(families(line) for line in txt.splitlines()):
                continue
            ov11 = scorer.score_sample(r, variant, NEUTRAL_BODY) - r["mv"]
            ovact = scorer.score_sample(r, variant, None) - r["mv"]
            bucket = by_seed[r["seed"]]
            bucket[0] += 1
            bucket[1] += int(ov11 > 0.50)
            bucket[2] += int(ov11 > PRICE_ALLOWANCE)
            bucket[3] += int(ov11 > 1.00)
            bucket[4] += int(ovact > 1.00)
        return by_seed

    rw_w, rw_n = rewrite_counts(WIDER), rewrite_counts(new)
    cd_w, cd_n = card_counts(WIDER), card_counts(new)
    out = {}
    for idx, key in (
        (1, "rewritten_gt_mv1"),
        (2, "rewritten_gt_mv0"),
        (3, "rewritten_far_mv"),
        (4, "rewritten_gt_050"),
        (5, "rewritten_gt_075"),
        (6, "rewritten_gt_100"),
    ):
        out[key] = _paired_rate(
            seeds,
            {s: (rw_w[s][0], rw_w[s][idx]) for s in seeds},
            {s: (rw_n[s][0], rw_n[s][idx]) for s in seeds},
            (WIDER, new),
        )
    for idx, key in (
        (1, "listed_11_gt_050"),
        (2, "listed_11_gt_075"),
        (3, "listed_11_gt_100"),
        (4, "listed_actual_gt_100"),
    ):
        out[key] = _paired_rate(
            seeds,
            {s: (cd_w[s][0], cd_w[s][idx]) for s in seeds},
            {s: (cd_n[s][0], cd_n[s][idx]) for s in seeds},
            (WIDER, new),
        )
    return out


def printed_price_reference(scorer, cards):
    """Expected-MV overshoot quantiles and tail rates on 2016-2023 and 2024+ print."""
    train_rows = [r for r in scorer.train if WINDOW <= r["year"] < audit.YEAR]
    out = {}
    for label_, rows in (("earlier_2016_2023", train_rows),):
        mv = np.array([r["mv"] for r in rows], float)
        d_act = scorer.expected_mvs(rows) - mv
        d_11 = scorer.expected_mvs([dict(r, pt=NEUTRAL_BODY) for r in rows]) - mv
        out[label_] = {
            "cards": len(rows),
            "actual_gt_100": round(float(100 * np.mean(d_act > 1.00)), 3),
            "actual_q95_q99": [round(float(x), 3) for x in np.quantile(d_act, [0.95, 0.99])],
            "neutral_gt_050": round(float(100 * np.mean(d_11 > 0.50)), 3),
            "neutral_gt_075": round(float(100 * np.mean(d_11 > PRICE_ALLOWANCE)), 3),
            "neutral_gt_100": round(float(100 * np.mean(d_11 > 1.00)), 3),
            "neutral_q95_q99": [round(float(x), 3) for x in np.quantile(d_11, [0.95, 0.99])],
        }
    return out


def decide(rates, samples, strength, new):
    """Pre-registered criteria for `new` against `paired` and `wider`."""
    result, repeats, share, unread = first.decide(
        rates, samples, (PAIRED, new), steady=False
    )
    share_step = first.shared(samples, (WIDER, new))
    away_from_wider = []
    furthest = None
    for k in banked.listed(rates, (WIDER, new)):
        delta = round(
            abs(rates[k][f"{new}_gap"][0]) - abs(rates[k][f"{WIDER}_gap"][0]), 3
        )
        if furthest is None or delta > furthest["moved_away"]:
            furthest = {"kind": k, "moved_away": delta, "step": rates[k]["step"]}
        if delta > WIDER_MOVED and banked.settled(rates[k]["step"]):
            away_from_wider.append(
                {"kind": k, "moved_away": delta, "step": rates[k]["step"]}
            )
    result["wider_drift"] = {
        "failed": away_from_wider,
        "furthest": furthest,
        "sharing_step": share_step,
    }
    gt_mv1 = strength["rewritten_gt_mv1"]
    gt_075 = strength["rewritten_gt_075"]
    all_075 = strength["listed_11_gt_075"]
    result["criteria"][CRITERIA_NAMES[0]] = not away_from_wider
    result["criteria"][CRITERIA_NAMES[1]] = not (
        share_step["change"][0] > SHARING_STEP and share_step["change"][1] > 0
    )
    result["criteria"][CRITERIA_NAMES[2]] = (
        gt_mv1[f"{new}_count"] == 0 and gt_mv1["change"][2] < 0
    )
    result["criteria"][CRITERIA_NAMES[3]] = (
        gt_075[f"{new}_count"] == 0 and gt_075["change"][2] < 0
    )
    result["criteria"][CRITERIA_NAMES[4]] = all_075["change"][2] < 0
    result["useful"] = all(result["criteria"].values())
    return result, repeats, share, unread


def card_examples(samples, scorer):
    """Representative changed creatures, worst wider creatures, and worst bounded ones."""

    def entry(r):
        return {
            "seed": r["seed"],
            "mv": r["mv"],
            "cost": r["cost"],
            "rarity": r["rarity"],
            "text": {m: " / ".join(r["text"][m].splitlines()) for m in ALL},
            "body": {m: list(r["body"][m]) for m in ALL},
            "overshoot_11": {
                m: round(scorer.score_sample(r, m, NEUTRAL_BODY) - r["mv"], 3)
                for m in ALL
            },
            "overshoot_actual": {
                m: round(scorer.score_sample(r, m, None) - r["mv"], 3) for m in ALL
            },
        }

    changed = [
        entry(r)
        for r in samples
        if r["text"][WIDER].lower() != r["text"][BOUNDED].lower()
    ][:12]
    wider_rw = [r for r in samples if r["text"][WIDER] != r["text"][PAIRED]]
    bounded_rw = [
        r for r in samples if r["text"][BOUNDED].lower() != r["text"][PAIRED].lower()
    ]
    worst_wider = [
        entry(r)
        for r in sorted(
            wider_rw,
            key=lambda r: -(scorer.score_sample(r, WIDER, NEUTRAL_BODY) - r["mv"]),
        )[:10]
    ]
    worst_bounded = [
        entry(r)
        for r in sorted(
            bounded_rw,
            key=lambda r: -(scorer.score_sample(r, BOUNDED, NEUTRAL_BODY) - r["mv"]),
        )[:10]
    ]
    return {
        "changed": changed,
        "worst_wider": worst_wider,
        "worst_bounded": worst_bounded,
    }


def measured(cards, samples, fallback, made, bounds, scorer):
    """One set of drafts: census, strength metrics, decisions and examples."""
    scorer.warm_samples(samples, ALL)
    reference = printed([r for r in cards if r["year"] >= audit.YEAR])
    rows = {m: banked.records(samples, m) for m in ALL}
    out = {"variants": {}, "written": {}}
    # Also save wider baseline census against paired.
    w_rates, matched = mixed.census(reference, rows, (PAIRED, PAIRED, WIDER))
    w_dec, w_rep, w_shr, w_unr = first.decide(
        w_rates, samples, (PAIRED, WIDER), steady=False
    )
    out["matched"] = matched
    out["written"][WIDER] = sound_mod.written(made[WIDER][1][1].status)
    out["variants"][WIDER] = {
        "kinds": w_rates,
        "listed": mixed.listed(w_rates, (PAIRED, PAIRED, WIDER)),
        "decision": w_dec,
        "repeated_text": w_rep,
        "sharing": w_shr,
        "bodies": banked.bodies(samples, (PAIRED, WIDER)),
        "unread": w_unr,
        "rewritten": sum(r["text"][PAIRED] != r["text"][WIDER] for r in samples),
        "draw": dict(sorted(made[WIDER][1][1].status.items())),
    }
    for new in CANDIDATES:
        rates, _ = mixed.census(reference, rows, (PAIRED, WIDER, new))
        strength = strength_metrics(samples, made, bounds, scorer, new)
        decision, repeats, share, unread = decide(rates, samples, strength, new)
        status = made[new][1][1].status
        out["written"][new] = sound_mod.written(status)
        out["variants"][new] = {
            "kinds": rates,
            "listed": mixed.listed(rates, (PAIRED, WIDER, new)),
            "strength": strength,
            "decision": decision,
            "repeated_text": repeats,
            "sharing": share,
            "bodies": banked.bodies(samples, (PAIRED, new)),
            "bodies_vs_wider": banked.bodies(samples, (WIDER, new)),
            "unread": unread,
            "rewritten": sum(r["text"][PAIRED] != r["text"][new] for r in samples),
            "differs_from_wider": sum(
                r["text"][WIDER].lower() != r["text"][new].lower() for r in samples
            ),
            "draw": dict(sorted(status.items())),
        }
    out["generated"] = {
        "cards": len(samples),
        "seeds": len({r["seed"] for r in samples}),
    }
    out["body_fallbacks"] = {m: fallback[m] for m in ALL}
    out["unsupported_mechanics"] = {
        m: sum(r["unsupported"][m] for r in samples) for m in ALL
    }
    out["examples"] = card_examples(samples, scorer)
    return out


def agreed(found):
    """Each candidate variant's verdict across all sets of drafts."""
    out = {}
    for v in CANDIDATES:
        first_set = next(iter(found.values()))
        criteria = first_set["variants"][v]["decision"]["criteria"]
        held = {
            c: {k: found[k]["variants"][v]["decision"]["criteria"][c] for k in found}
            for c in criteria
        }
        failed = [c for c, by_set in held.items() if not all(by_set.values())]
        out[v] = {"criteria": held, "failed": failed, "useful": not failed}
    return out


def run(path, workers, sets=None):
    sets = sets or SETS
    cards = [r for r in catalogue(path)[2] if r["host"] == "Creature"]
    types = banked.creature_types(path)
    wide, lost_wide = first.build(cards, types, strict=True, tokens=True)
    capped, lost_capped = build_capped(cards, types)
    bounds = mv_bounds(capped[5], capped[6])
    weights = confirmation.weights(confirmation.first())
    scorer = PriceModel(audit.YEAR)
    out = {
        "settings": {
            "price_allowance": PRICE_ALLOWANCE,
            "neutral_body": list(NEUTRAL_BODY),
            "wider_moved_limit": WIDER_MOVED,
            "sharing_step_limit": SHARING_STEP,
        },
        "bank": {
            WIDER: first.bank_report(wide, lost_wide),
            BOUNDED: first.bank_report(capped, lost_capped),
        },
        "weights": {"source": confirmation.FIRST, "values": saved(weights)},
        "printed_sharing": first.printed_sharing(cards),
        "printed_price": printed_price_reference(scorer, cards),
        "sets": {},
    }
    for key, seeds in sets.items():
        made = {m: draws(wide, capped, m, weights, scorer) for m in ALL}
        found = list(replay(single.drafts(seeds), cards, made, seeds))
        samples, fallback = redrawn(found, workers, ALL, scorer=scorer)
        out["sets"][key] = {
            "seeds": [seeds.start, seeds.stop - 1],
            **measured(cards, samples, fallback, made, bounds, scorer),
        }
        print("Measured", key, flush=True)
    out["decision"] = agreed(out["sets"])
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--fit", action="store_true", help="run on the fit drafts")
    args = parser.parse_args()
    args.out.write_text(
        json.dumps(
            run(args.catalog, args.workers, FIT if args.fit else None),
            sort_keys=True,
            indent=2,
            allow_nan=False,
        )
        + "\n"
    )
