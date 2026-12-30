"""Draft replay comparing strength bounds on Mix draws and on-color listed-fallback rescue."""

import argparse
import json
from collections import Counter
from pathlib import Path

import numpy as np

from scripts import audit_color_generation as audit
from scripts import audit_effect_weights as single
from scripts import audit_listed_effects as first
from scripts import audit_listed_sound as sound_mod
from scripts import audit_pair_weights_confirmation as confirmation
from scripts import audit_paragraph_bank as banked
from scripts import audit_paragraph_strength as ps
from scripts import audit_trigger_mix as mixed
from scripts.audit_ability_census import printed
from scripts.audit_effect_distributions import catalogue
from scripts.creature_strength import BoundedMix
from scripts.listed_effects import families
from scripts.own_triggers import Memory
from scripts.pair_weights import saved
from scripts.paragraph_strength import (
    NEUTRAL_BODY,
    PRICE_ALLOWANCE,
    BoundedListed,
    PriceModel,
    mv_bounds,
)

FIT = {"fit": range(481, 521)}
SETS = {"first": range(841, 881), "second": range(881, 921)}

PAIRED = first.PAIRED
BOUNDED = ps.BOUNDED
MIX_BOUNDED = "mix_bounded"
LISTED_RESCUED = "listed_rescued"
CREATURE_BOUNDED = "creature_bounded"

ALL = (PAIRED, BOUNDED, MIX_BOUNDED, LISTED_RESCUED, CREATURE_BOUNDED)
CANDIDATES = (MIX_BOUNDED, LISTED_RESCUED, CREATURE_BOUNDED)

BOUNDED_MOVED = 1.0
SHARING_STEP = 1.0

CRITERIA_NAMES = (
    "no common kind moved away from bounded by > 1",
    "sharing did not rise by > 1 against bounded",
    "zero rewritten listed paragraphs printed above mv + 1 or priced above +0.75 at 1/1",
    "zero Mix-rewritten paragraphs printed above mv + 1 or priced above +0.75 at 1/1",
    "listed creatures priced above +0.75 at 1/1 fell against bounded",
    "all creatures priced above +0.75 at 1/1 fell against bounded",
    "all creatures priced above +1.00 at actual body fell against bounded",
)


def draws(wide, capped, variant, weights, scorer):
    """Each variant's bank and draws. Paired and bounded stay identical to PR #63."""
    if variant == PAIRED:
        return wide, first.draws(wide, PAIRED, weights)
    _, train, found, kept, seen, held, made = capped
    mix_bounds = variant in (MIX_BOUNDED, CREATURE_BOUNDED)
    rescue = PRICE_ALLOWANCE if variant in (LISTED_RESCUED, CREATURE_BOUNDED) else None
    mix = BoundedMix(
        train,
        found,
        kept,
        weights,
        mv_ceil=mix_bounds,
        price_tol=PRICE_ALLOWANCE if mix_bounds else None,
        scorer=scorer,
    )
    listed = BoundedListed(
        seen,
        held,
        made,
        back_off=True,
        mv_mode="ceil1",
        price_tol=PRICE_ALLOWANCE,
        scorer=scorer,
        rescue_over=rescue,
    )
    listed.memory = Memory()
    mix.own.memory = mix.spare.memory = listed.memory
    return capped, (mix, listed)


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


def strength_metrics(samples, made, mix_bounds, listed_bounds, scorer, new):
    """Rewrite-time and final-card strength metrics for `new` paired against `bounded`."""
    seeds = sorted({r["seed"] for r in samples})

    def rewrite_counts(variant, slot, bounds):
        by_seed = {s: [0, 0, 0, 0, 0] for s in seeds}
        for row in made[variant][1][slot].rewrites:
            s = row["seed"]
            mv = row["mv"]
            lo, _ = bounds[row["paragraph"].lower()]
            ov = row["overshoot_11"]
            bucket = by_seed[s]
            bucket[0] += 1
            bucket[1] += int(lo > mv + 1)
            bucket[2] += int(ov > 0.50)
            bucket[3] += int(ov > PRICE_ALLOWANCE)
            bucket[4] += int(ov > 1.00)
        return by_seed

    def card_counts(variant, group):
        by_seed = {s: [0, 0, 0, 0, 0] for s in seeds}
        for r in samples:
            txt = r["text"][variant]
            is_listed = any(families(line) for line in txt.splitlines())
            if group == "listed" and not is_listed:
                continue
            if group == "non_listed" and is_listed:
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

    out = {}
    for prefix, slot, bounds in (
        ("mix_rewritten", 0, mix_bounds),
        ("listed_rewritten", 1, listed_bounds),
    ):
        rw_b = rewrite_counts(BOUNDED, slot, bounds)
        rw_n = rewrite_counts(new, slot, bounds)
        for idx, suffix in (
            (1, "gt_mv1"),
            (2, "gt_050"),
            (3, "gt_075"),
            (4, "gt_100"),
        ):
            out[f"{prefix}_{suffix}"] = _paired_rate(
                seeds,
                {s: (rw_b[s][0], rw_b[s][idx]) for s in seeds},
                {s: (rw_n[s][0], rw_n[s][idx]) for s in seeds},
                (BOUNDED, new),
            )

    for group, prefix in (
        ("all", "all"),
        ("non_listed", "non_listed"),
        ("listed", "listed"),
    ):
        cd_b = card_counts(BOUNDED, group)
        cd_n = card_counts(new, group)
        for idx, suffix in (
            (1, "11_gt_050"),
            (2, "11_gt_075"),
            (3, "11_gt_100"),
            (4, "actual_gt_100"),
        ):
            out[f"{prefix}_{suffix}"] = _paired_rate(
                seeds,
                {s: (cd_b[s][0], cd_b[s][idx]) for s in seeds},
                {s: (cd_n[s][0], cd_n[s][idx]) for s in seeds},
                (BOUNDED, new),
            )
    return out


def decide(rates, samples, strength, new):
    """Pre-registered criteria for `new` against `paired` and `bounded`."""
    result, repeats, share, unread = first.decide(
        rates, samples, (PAIRED, new), steady=False
    )
    share_step = first.shared(samples, (BOUNDED, new))
    away_from_bounded = []
    furthest = None
    for k in banked.listed(rates, (BOUNDED, new)):
        delta = round(
            abs(rates[k][f"{new}_gap"][0]) - abs(rates[k][f"{BOUNDED}_gap"][0]), 3
        )
        if furthest is None or delta > furthest["moved_away"]:
            furthest = {"kind": k, "moved_away": delta, "step": rates[k]["step"]}
        if delta > BOUNDED_MOVED and banked.settled(rates[k]["step"]):
            away_from_bounded.append(
                {"kind": k, "moved_away": delta, "step": rates[k]["step"]}
            )
    result["bounded_drift"] = {
        "failed": away_from_bounded,
        "furthest": furthest,
        "sharing_step": share_step,
    }
    lst_mv1 = strength["listed_rewritten_gt_mv1"]
    lst_075 = strength["listed_rewritten_gt_075"]
    mix_mv1 = strength["mix_rewritten_gt_mv1"]
    mix_075 = strength["mix_rewritten_gt_075"]
    lst_card_075 = strength["listed_11_gt_075"]
    all_card_075 = strength["all_11_gt_075"]
    all_act_100 = strength["all_actual_gt_100"]

    result["criteria"][CRITERIA_NAMES[0]] = not away_from_bounded
    result["criteria"][CRITERIA_NAMES[1]] = not (
        share_step["change"][0] > SHARING_STEP and share_step["change"][1] > 0
    )
    result["criteria"][CRITERIA_NAMES[2]] = (
        lst_mv1[f"{new}_count"] == 0 and lst_075[f"{new}_count"] == 0
    )
    result["criteria"][CRITERIA_NAMES[3]] = (
        mix_mv1[f"{new}_count"] == 0
        and mix_075[f"{new}_count"] == 0
        and mix_075["change"][2] < 0
    )
    result["criteria"][CRITERIA_NAMES[4]] = lst_card_075["change"][2] < 0
    result["criteria"][CRITERIA_NAMES[5]] = all_card_075["change"][2] < 0
    result["criteria"][CRITERIA_NAMES[6]] = all_act_100["change"][2] < 0
    result["useful"] = all(result["criteria"].values())
    return result, repeats, share, unread


def card_examples(samples, scorer):
    """Representative changed Mix cards, rescued listed cards, and worst remaining."""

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

    is_listed = lambda r: any(families(ln) for ln in r["text"][BOUNDED].splitlines())

    changed_mix = [
        entry(r)
        for r in sorted(
            [
                r
                for r in samples
                if not is_listed(r)
                and r["text"][BOUNDED].lower() != r["text"][CREATURE_BOUNDED].lower()
            ],
            key=lambda r: -(scorer.score_sample(r, BOUNDED, NEUTRAL_BODY) - r["mv"]),
        )[:12]
    ]
    rescued_listed = [
        entry(r)
        for r in sorted(
            [
                r
                for r in samples
                if is_listed(r)
                and r["text"][BOUNDED].lower() != r["text"][CREATURE_BOUNDED].lower()
            ],
            key=lambda r: -(scorer.score_sample(r, BOUNDED, NEUTRAL_BODY) - r["mv"]),
        )[:12]
    ]
    worst_bounded = [
        entry(r)
        for r in sorted(
            samples,
            key=lambda r: -(scorer.score_sample(r, BOUNDED, NEUTRAL_BODY) - r["mv"]),
        )[:10]
    ]
    worst_creature_bounded = [
        entry(r)
        for r in sorted(
            samples,
            key=lambda r: -(
                scorer.score_sample(r, CREATURE_BOUNDED, NEUTRAL_BODY) - r["mv"]
            ),
        )[:10]
    ]
    return {
        "changed_mix": changed_mix,
        "rescued_listed": rescued_listed,
        "worst_bounded": worst_bounded,
        "worst_creature_bounded": worst_creature_bounded,
    }


def written_with_rescues(status):
    """Paragraph accounting including conditional listed-fallback rescues."""
    out = sound_mod.written(status)
    out["rescued"] = sum(v for k, v in status.items() if k.endswith(": rescued"))
    return out


def measured(cards, samples, fallback, made, mix_bounds, listed_bounds, scorer):
    """One set of drafts: census, strength metrics, decisions and examples."""
    scorer.warm_samples(samples, ALL)
    reference = printed([r for r in cards if r["year"] >= audit.YEAR])
    rows = {m: banked.records(samples, m) for m in ALL}
    out = {"variants": {}, "written": {}}

    b_rates, matched = mixed.census(reference, rows, (PAIRED, PAIRED, BOUNDED))
    b_dec, b_rep, b_shr, b_unr = first.decide(
        b_rates, samples, (PAIRED, BOUNDED), steady=False
    )
    out["matched"] = matched
    out["written"][BOUNDED] = written_with_rescues(made[BOUNDED][1][1].status)
    out["variants"][BOUNDED] = {
        "kinds": b_rates,
        "listed": mixed.listed(b_rates, (PAIRED, PAIRED, BOUNDED)),
        "decision": b_dec,
        "repeated_text": b_rep,
        "sharing": b_shr,
        "bodies": banked.bodies(samples, (PAIRED, BOUNDED)),
        "unread": b_unr,
        "rewritten": sum(r["text"][PAIRED] != r["text"][BOUNDED] for r in samples),
        "mix_draw": dict(sorted(made[BOUNDED][1][0].status.items())),
        "mix_own": dict(sorted(made[BOUNDED][1][0].own.status.items())),
        "listed_draw": dict(sorted(made[BOUNDED][1][1].status.items())),
    }

    for new in CANDIDATES:
        rates, _ = mixed.census(reference, rows, (PAIRED, BOUNDED, new))
        strength = strength_metrics(
            samples, made, mix_bounds, listed_bounds, scorer, new
        )
        decision, repeats, share, unread = decide(rates, samples, strength, new)
        status = made[new][1][1].status
        out["written"][new] = written_with_rescues(status)
        out["variants"][new] = {
            "kinds": rates,
            "listed": mixed.listed(rates, (PAIRED, BOUNDED, new)),
            "strength": strength,
            "decision": decision,
            "repeated_text": repeats,
            "sharing": share,
            "bodies": banked.bodies(samples, (PAIRED, new)),
            "bodies_vs_bounded": banked.bodies(samples, (BOUNDED, new)),
            "unread": unread,
            "rewritten": sum(r["text"][PAIRED] != r["text"][new] for r in samples),
            "differs_from_bounded": sum(
                r["text"][BOUNDED].lower() != r["text"][new].lower() for r in samples
            ),
            "mix_draw": dict(sorted(made[new][1][0].status.items())),
            "mix_own": dict(sorted(made[new][1][0].own.status.items())),
            "listed_draw": dict(sorted(status.items())),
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
    capped, lost_capped = ps.build_capped(cards, types)
    mix_bounds = mv_bounds(capped[3], [])
    listed_bounds = mv_bounds(capped[5], capped[6])
    weights = confirmation.weights(confirmation.first())
    scorer = PriceModel(audit.YEAR)
    out = {
        "settings": {
            "price_allowance": PRICE_ALLOWANCE,
            "neutral_body": list(NEUTRAL_BODY),
            "bounded_moved_limit": BOUNDED_MOVED,
            "sharing_step_limit": SHARING_STEP,
            "rescue_threshold": PRICE_ALLOWANCE,
        },
        "bank": {
            BOUNDED: first.bank_report(capped, lost_capped),
        },
        "weights": {"source": confirmation.FIRST, "values": saved(weights)},
        "printed_sharing": first.printed_sharing(cards),
        "printed_price": ps.printed_price_reference(scorer, cards),
        "sets": {},
    }
    for key, seeds in sets.items():
        made = {m: draws(wide, capped, m, weights, scorer) for m in ALL}
        found = list(replay(single.drafts(seeds), cards, made, seeds))
        samples, fallback = ps.redrawn(found, workers, ALL, scorer=scorer)
        out["sets"][key] = {
            "seeds": [seeds.start, seeds.stop - 1],
            **measured(
                cards, samples, fallback, made, mix_bounds, listed_bounds, scorer
            ),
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
