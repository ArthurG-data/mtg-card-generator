"""Paired offline replay of printed creature instruction forecasts."""

import argparse
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from random import Random

from generation.color_budget import ColorBudget
from generation.text_synthesizer import (
    PAYLOAD_ABILITIES,
    TRIGGER_ABILITIES,
    _activation_mana,
    _create_token_phrase,
    _wrap_trigger,
)
from generation.validators import validate_generated_set
from models.budget_curve import RARITIES
from models.color_bodies import body_weights
from models.mechanics import TRIGGER_LIMIT
from models.vanilla_budget import mana
from scripts import audit_color_generation as audit
from scripts.audit_ability_distribution import compare, measure, record
from scripts.audit_effect_distributions import catalogue
from scripts.audit_generator_budget import generate
from scripts.audit_rules_gap import Capture
from scripts.linked_creature_effects import (
    ACTIONS,
    DRAFTS,
    Rule,
    Slot,
    instructions,
    printed,
    probabilities,
)

SEEDS = range(441, 481)
# Bounded representatives for events with no corresponding generator tag.
OTHER = {
    "draw": "Whenever you cast your second spell each turn",
    "tokens": "Whenever you cast a noncreature spell",
    "counters": "Whenever another creature you control dies",
    "lifegain": "Whenever you cast a creature spell",
    "scry_surveil": "Whenever you cast a noncreature spell",
}


def choose(probs, allowed, rng):
    choices = [k for k in probs if k in allowed]
    return rng.choices(choices, weights=[probs[k] for k in choices])[0]


def render(card, effect, rule, old, *, keep_amount=False):
    """Use the sampled structure, keeping token colors, scry verb and black life loss."""
    colors = card["colors"]
    n = 3 if rule.amount == "3+" else int(rule.amount)
    if keep_amount and effect == "lifegain" and "gain 4 life" in old:
        n = 4
    when = rule.when
    if effect == "tokens":
        body = _create_token_phrase(colors[0] if colors else "C", n)
    elif effect == "draw":
        body = "draw a card" if n == 1 else "draw two cards"
        if "B" in colors and "U" not in colors:
            body += f" and you lose {n} life"
    elif effect == "counters":
        target = "target creature you control" if when == "dies" else "this creature"
        body = (
            "put "
            + ("a +1/+1 counter" if n == 1 else "two +1/+1 counters")
            + " on "
            + target
        )
    elif effect == "lifegain":
        body = f"you gain {n} life"
    elif effect == "scry_surveil":
        body = ("surveil " if "surveil " in old.lower() else "scry ") + str(n)
    else:
        raise ValueError(effect)
    if when == "activated":
        cost = _activation_mana(colors, card["cmc"]) + ", {T}"
        if rule.gate == "paid":
            cost += ", Pay 1 life"
        suffix = (
            " Activate only if you control another creature."
            if rule.gate == "conditional"
            else ""
        )
        return f"{cost}: {body[0].upper() + body[1:]}.{suffix}"
    if rule.gate == "conditional":
        body = (
            "if you attacked this turn, "
            if when == "other_etb"
            else "if you control another creature, "
        ) + body
    if rule.gate == "paid":
        body = "you may pay {1}. If you do, " + body
    if when == "other":
        return f"{OTHER[effect]}, {body}." + TRIGGER_LIMIT
    line = _wrap_trigger(when, body, colors, card["cmc"], payload=effect)
    if when == "other_etb" or (when == "attack" and effect == "draw"):
        line += TRIGGER_LIMIT
    return line


def sample(table, method, original, allowed, effect, rng):
    when = choose(probabilities(table, method), allowed, rng)
    gate = "plain"
    if method in ("prerequisites", "quantity"):
        gate = choose(
            probabilities(table, method, when), ("plain", "paid", "conditional"), rng
        )
    amount = original.amount
    if method == "quantity":
        bounds = ["1"]
        if when in ("self_etb", "dies") or effect in ("lifegain", "scry_surveil"):
            bounds.append("2")
        if effect == "lifegain":
            bounds.append("3+")
        amount = choose(probabilities(table, method, when, gate), bounds, rng)
    return Rule(when, gate, amount)


def revise(card, tables, method, key, *, distinct=True, events=True):
    """Only replace supported payload lines. A pair occupies one line."""
    payloads = [k for k in PAYLOAD_ABILITIES if k in card["abilities"]]
    if method == "current" or not set(payloads).intersection(ACTIONS):
        return card
    mv, pips = mana(card["mana_cost"])
    lines = card["oracle_text"].splitlines()
    offset = int(bool(card["keywords"]))
    allowed = set(TRIGGER_ABILITIES)
    if events:
        allowed.add("other")
    if "Defender" in card["keywords"] or int(card["power"]) == 0:
        allowed.remove("attack")
    # A second unpaired effect already has its own entry or mana activation.
    for j, effect in enumerate(payloads):
        if effect not in ACTIONS and distinct:
            allowed.discard(
                "activated" if lines[offset + j].startswith("{T}:") else "self_etb"
            )
    triggers = []
    for j, effect in enumerate(payloads):
        if effect not in ACTIONS:
            continue
        old = lines[offset + j]
        [(found, original)] = instructions(old)
        if found != effect:
            raise ValueError((old, effect))
        x = Slot(effect, audit.color(pips), card["rarity_name"], min(6, mv))
        rule = sample(
            tables[x], method, original, allowed, effect, Random(f"{key}:{effect}")
        )
        if distinct:
            allowed.remove(rule.when)
        if rule.when != "other" and rule.when not in triggers:
            triggers.append(rule.when)
        new = render(card, effect, rule, old, keep_amount=method != "quantity")
        if list(instructions(new)) != [(effect, rule)]:
            raise ValueError((old, new, rule, list(instructions(new))))
        lines[offset + j] = new
    return dict(card, oracle_text="\n".join(lines), abilities=triggers + payloads)


def eligible(c):
    return c["rarity_name"] in RARITIES and "Creature" in c["type_line"]


def capture():
    observer = Capture()
    _, status, _ = generate(SEEDS, builders={"current": observer})
    if status["current_valid"] != len(SEEDS) or len(observer.frames) != len(SEEDS):
        raise ValueError(status)
    return observer.frames


def prepare_tables(frames, model):
    slots = []
    for frame, _ in frames:
        for c in frame.to_dict("records"):
            if eligible(c):
                mv, pips = mana(c["mana_cost"])
                slots.extend(
                    Slot(k, audit.color(pips), c["rarity_name"], min(mv, 6))
                    for k in c["abilities"]
                    if k in ACTIONS
                )
    return model.table(slots)


def alternatives(frames, tables):
    for seed, (frame, draw_seed) in zip(SEEDS, frames, strict=True):
        variants = {m: frame.copy() for m in DRAFTS}
        for pos, (idx, card) in enumerate(
            zip(frame.index, frame.to_dict("records"), strict=True)
        ):
            if eligible(card):
                for method in DRAFTS[1:]:
                    changed = revise(card, tables, method, f"{seed}:{pos}")
                    for k in ("oracle_text", "abilities"):
                        variants[method].at[idx, k] = changed[k]
        yield seed, draw_seed, variants


def rebuild(budget, draw_seed, variants, cache):
    """Reuse identical body forecasts, with the same per-position draw as ColorBudget."""
    pending = []
    requests = {}
    for method, frame in variants.items():
        for pos, (idx, c) in enumerate(
            zip(frame.index, frame.to_dict("records"), strict=True)
        ):
            if not eligible(c):
                continue
            key = (
                c["mana_cost"],
                c["rarity_name"],
                c["type_line"].split(" — ")[0],
                tuple(c["keywords"]),
                tuple(c["abilities"]),
                c["oracle_text"],
            )
            if key not in cache and key not in requests:
                prepared = budget._prepare(c)
                if isinstance(prepared, str):
                    cache[key] = None
                else:
                    requests[key] = prepared
            pending.append((method, pos, idx, key))
    if requests:
        weights = body_weights(
            budget.train, [(r, prior) for r, prior, _ in requests.values()]
        )
        for (key, (_, _, delta)), options in zip(
            requests.items(), weights, strict=True
        ):
            cache[key] = (
                (list(options), [o["probability"] for o in options.values()], delta)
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


def facts(text):
    flags = measure(text)
    names = (
        "blank",
        "entry",
        "multiple_entries",
        "conditional_entry",
        "paid_entry",
        "tag_draw",
        "primary_draw",
        "unconditional",
        "conditional",
        "paid",
        "entry_and_tokens",
        "entry_and_counters",
        "entry_and_life",
        "tag_activated",
        "tag_attack",
        "tag_tokens",
        "tag_counters",
    )
    values = {k: flags[k] for k in names}
    effects = list(instructions(text))
    repeat = {"activated", "attack", "other_etb", "other"}
    # Event class is only a proxy for opportunity. E.g. some activations sacrifice the source.
    values.update(
        linked_entry=any(y.when == "self_etb" for _, y in effects),
        linked_other=any(y.when == "other" for _, y in effects),
        linked_repeat=any(y.when in repeat for _, y in effects),
        repeat_draw=any(k == "draw" and y.when in repeat for k, y in effects),
        plain_repeat_draw=any(
            k == "draw" and y.when in repeat and y.gate == "plain" for k, y in effects
        ),
        multiple_units=any(y.amount in ("2", "3+") for _, y in effects),
    )
    return values


def observe(seed, variants):
    rows = []
    for cards in zip(*(variants[m].to_dict("records") for m in DRAFTS), strict=True):
        c = cards[0]
        if not eligible(c):
            continue
        mv, pips = mana(c["mana_cost"])
        by_text = {text: facts(text) for text in {v["oracle_text"] for v in cards}}
        row = {
            "seed": seed,
            "color": audit.color(pips),
            "mv": mv,
            "pips": pips,
            "rarity": c["rarity_name"],
            "eligible": bool(set(c["abilities"]).intersection(ACTIONS)),
            "values": {},
            "changed": {},
        }
        for method, card in zip(DRAFTS, cards, strict=True):
            if any(
                c[k] != card[k]
                for k in ("keywords", "mana_cost", "type_line", "rarity_name")
            ) or (
                set(c["abilities"]).intersection(PAYLOAD_ABILITIES)
                != set(card["abilities"]).intersection(PAYLOAD_ABILITIES)
            ):
                raise ValueError("Unpaired slot")
            row[method] = audit.starting(card)
            row["values"][method] = by_text[card["oracle_text"]]
            row["changed"][method] = card["oracle_text"] != c["oracle_text"]
        rows.append(row)
    return rows


def rebuild_batch(batch):
    budget = ColorBudget(audit.YEAR)
    cache = {}
    samples = []
    fallback = Counter()
    for seed, draw_seed, variants in batch:
        fallback.update(rebuild(budget, draw_seed, variants, cache))
        samples.extend(observe(seed, variants))
        print("Validated", seed, flush=True)
    return samples, fallback


def report(cards, samples, fallback):
    recent = [
        dict(c, color=audit.color(c["pips"])) for c in cards if c["year"] >= audit.YEAR
    ]
    real = [
        record(c["set"], c["mv"], c["pips"], c["rarity"], facts(c["text"]))
        for c in recent
    ]
    results = {}
    for method in DRAFTS:
        proposed = [
            record(r["seed"], r["mv"], r["pips"], r["rarity"], r["values"][method])
            for r in samples
        ]
        matched = compare(real, proposed)
        results[method] = {
            "fallback": fallback[method],
            "revised": sum(r["changed"][method] for r in samples),
            "new_body": sum(r[method] != r["current"] for r in samples),
            "counts": {k: sum(v[k] for _, _, v in proposed) for k in proposed[0][2]},
            "rates": matched["rates"],
            "slices": {k: v["rates"] for k, v in matched["slices"].items()},
            "gap_3plus_minus_1to2_90": matched["gap_3plus_minus_1to2_90"],
        }
    return {
        "seeds": [SEEDS.start, SEEDS.stop - 1],
        "cards": len(samples),
        "eligible": sum(r["eligible"] for r in samples),
        "matched": {k: matched[k] for k in ("printed", "generated", "cells")},
        "rates": "per 100 matched creature slots, slices ordered printed then generated",
        "gap_90": "generated minus printed, p05, p95",
        "variants": results,
        "starting_bodies": audit.compare(recent, samples, methods=DRAFTS),
        "body_tv_difference_90": audit.uncertainty(recent, samples, methods=DRAFTS),
    }


def diagnostics(cards, frames, tables):
    """Sensitivity of timing rates to two study-only rendering choices."""
    support = Counter(
        audit.cell(dict(c, color=audit.color(c["pips"])))
        for c in cards
        if c["year"] >= audit.YEAR
    )
    stats = {k: Counter() for k in ("distinct", "allow_duplicates", "original_events")}
    fixed = {"1-2": Counter(), "3+": Counter()}
    for seed, (frame, _) in zip(SEEDS, frames, strict=True):
        for pos, c in enumerate(frame.to_dict("records")):
            if not eligible(c):
                continue
            mv, pips = mana(c["mana_cost"])
            group = audit.cell(
                {"color": audit.color(pips), "mv": mv, "rarity": c["rarity_name"]}
            )
            if support[group] < 5:
                continue
            band = fixed["1-2" if mv <= 2 else "3+"]
            band["cards"] += 1
            payloads = [k for k in PAYLOAD_ABILITIES if k in c["abilities"]]
            if not payloads and "self_etb" in c["abilities"]:
                band["default_entry"] += 1
            elif payloads:
                offset = int(bool(c["keywords"]))
                lines = c["oracle_text"].splitlines()
                if any(
                    k not in ACTIONS
                    and lines[offset + j].startswith("When this creature enters,")
                    for j, k in enumerate(payloads)
                ):
                    band["unsupported_entry"] += 1
            cache = {}
            for name, total in stats.items():
                candidate = revise(
                    c,
                    tables,
                    "prerequisites",
                    f"{seed}:{pos}",
                    distinct=name != "allow_duplicates",
                    events=name != "original_events",
                )
                text = candidate["oracle_text"]
                if text not in cache:
                    cache[text] = facts(text)
                v = cache[text]
                total["cards"] += 1
                for key in (
                    "entry",
                    "multiple_entries",
                    "unconditional",
                    "linked_repeat",
                    "linked_other",
                ):
                    total[key] += int(v[key])
    for name, band in fixed.items():
        band["entry_floor"] = band["default_entry"] + band["unsupported_entry"]
        stats["fixed_" + name] = band
    return {
        name: {
            k: round(100 * n / total["cards"], 3)
            for k, n in total.items()
            if k != "cards"
        }
        for name, total in stats.items()
        if total["cards"]
    }


def study(path, workers):
    cards = [r for r in catalogue(path)[2] if r["host"] == "Creature"]
    forecasts, model = printed(cards)
    frames = capture()
    tables = prepare_tables(frames, model)
    drafts = list(alternatives(frames, tables))
    batches = [drafts[i::workers] for i in range(workers)]
    samples = []
    fallback = Counter()
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for batch, status in pool.map(rebuild_batch, batches):
            samples.extend(batch)
            fallback.update(status)
    samples.sort(key=lambda r: r["seed"])
    return {
        "printed": forecasts,
        "drafts": report(cards, samples, fallback),
        "timing_sensitivity": diagnostics(cards, frames, tables),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    args.out.write_text(
        json.dumps(
            study(args.catalog, args.workers), sort_keys=True, indent=2, allow_nan=False
        )
        + "\n"
    )
