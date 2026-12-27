"""Offline comparisons of fixed entry counters, using the development catalogue only."""

import argparse
import json
import sys
from collections import Counter, defaultdict
from math import isclose
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from generation.budget_builder import BudgetBuilder
from models.creature_size import CURRENT, describe, read_text
from models.rules_budget import RULES, RuleSizes
from models.starting_size import counters, starting_bodies
from scripts import audit_generator_budget as sets
from scripts.audit_rules_gap import REPORT, entry_stats, generated_rows
from scripts.audit_vanilla import development_sample
from utils.constants import (
    COMBAT_ABILITIES_REQUIRE_POWER,
    COMBAT_KEYWORDS_REQUIRE_POWER,
)

METHODS = ("words", "rules", "fixed")


class FixedCounters(RuleSizes):
    """Replace the entire fixed self-counter trigger with its stat cost."""

    def price_rules(self, slot, year, text):
        state = counters(text)
        if state.triggered != 1 or state.at_entry:
            return super().price_rules(slot, year, text)
        abilities, prices, trace = super().price_rules(slot, year, state.remaining)
        cost = 2 * state.triggered
        prices["rules_text"] = prices.get("rules_text", 0) + cost
        trace["items"]["fixed counter"] = cost
        return abilities, prices, trace


def score(made, real, keys=("cell",), methods=METHODS):
    """Match the same designs across methods and weight each design equally."""

    def key(r):
        return tuple(r[k] for k in keys)

    reference = defaultdict(list)
    for r in real:
        reference[key(r)].append(r["pt"])
    groups = defaultdict(list)
    for r in made:
        k = key(r)
        if len(reference[k]) >= sets.MIN_PRINTED:
            groups[k].append(r)
    n = sum(map(len, groups.values()))
    out = {"n": n}
    if n:
        for method in methods:
            bias = distance = 0.0
            for k, rows in groups.items():
                sizes = [r[method] for r in rows]
                bias += len(rows) * (mean(sizes) - mean(reference[k]))
                distance += len(rows) * sets.distance(sizes, reference[k])
            out[method] = {"bias": bias / n, "distance": distance / n}
    return out


def features(mv, pips, uncommon, frame, text):
    abilities, words = read_text(text, mixed=False)
    flying = "flying" in abilities
    state = counters(text)
    _, remaining = read_text(state.remaining, mixed=False)
    return {
        "token_pt": entry_stats(text)[0],
        "mv": mv,
        "word_count": words,
        "cell": sets.cell(mv, flying, words),
        "mana": min(mv, 7),
        "flying": flying,
        "uncommon": uncommon,
        "cost": (mv, pips),
        "frame": frame,
        "adjusted": sets.cell(mv, flying, remaining),
    }


def reference(catalog):
    _, pool = development_sample(catalog)
    rows = []
    for product, c in pool:
        r = describe(product, c, include_zero=True)
        if r is None or r["year"] < 2020:
            continue
        state = counters(c["text"])
        resolved = state.after_triggers(r["power"], r["pt"] - r["power"])
        if resolved is not None:
            rows.append(
                {
                    **features(
                        r["mv"],
                        r["pips"],
                        r["uncommon"],
                        " ".join(sorted(c["front"])),
                        c["text"],
                    ),
                    "year": r["year"],
                    "group": r["set"],
                    "pt": sum(resolved),
                    "printed": r["pt"],
                }
            )
    return rows


def entry_choices(control):
    """Use the funded control body before choosing any starting counters."""
    if control["status"] != "built":
        return ()
    return starting_bodies(*control["body"])


def can_split(card, body):
    """Would printing one less power and toughness pass the body constraints?"""
    p, t = body
    needs_power = bool(
        COMBAT_ABILITIES_REQUIRE_POWER.intersection(card["abilities"])
        or COMBAT_KEYWORDS_REQUIRE_POWER.intersection(card["keywords"])
    )
    return p >= 1 + int(needs_power) and t >= 2


def replay(designs, year):
    word = BudgetBuilder(year, setting=CURRENT)
    rule = BudgetBuilder(year, setting=RULES)
    fixed = BudgetBuilder(year, setting=RULES)
    fixed.sizes = FixedCounters(rule.sizes.creatures)
    for r in designs:
        c, seed = r["card"], r["seed"]
        text = c["oracle_text"] or ""
        state = counters(text)
        if state.at_entry or state.triggered not in (0, 1):
            raise ValueError("Expected only a single positive entry trigger")
        extra = 2 * state.triggered
        info = features(
            r["mv"], r["pips"], r["uncommon"], " ".join(sorted(r["types"])), text
        )
        token = bool(info["token_pt"])
        info.update(
            group=r["group"],
            pos=r["pos"],
            extra=extra,
            token=token,
            family=("both" if token else "counter")
            if extra
            else ("token" if token else "neither"),
        )

        def run(builder, card, seed=seed, fallback=r["pt"]):
            outcome = builder.build(card, seed)
            outcome["pt"] = (
                sum(outcome["body"]) if outcome["status"] == "built" else fallback
            )
            outcome["charge"] = sum(outcome.get("prices", {}).values())
            return outcome

        old = run(word, c)
        current = run(rule, c)
        proposed = run(fixed, c) if extra else current
        info.update(
            words=old["pt"] + extra,
            rules=current["pt"] + extra,
            fixed=proposed["pt"] + extra,
        )
        if extra:
            control = run(rule, {**c, "oracle_text": state.remaining})
            choices = entry_choices(control)
            info["entry_possible"] = len(choices) > 1
            info["entry_zero"] = bool(choices and choices[-1].printed == (0, 0))
            info["split"] = control["status"] == "built" and can_split(
                c, control["body"]
            )
            info["control"] = control["pt"]
            info["comparable"] = all(
                v["status"] == "built" for v in (control, current, proposed)
            )
            info["simple"] = not state.remaining.strip()
            for k, v in (("rules", current), ("fixed", proposed)):
                info[k + "_cost"] = v["charge"] - control["charge"]
                info[k + "_attempts"] = v.get("attempts", 0)
                info[k + "_status"] = v["status"]
        info["split_size"] = split_size(info)
        yield info


def split_size(r):
    """Spend one power and one toughness on the counter only when both fit."""
    return r["control"] if r.get("split") else r["rules"]


def common_support(made, real):
    """Compare text definitions on the intersection of the two eligible groups."""
    common = made
    for k in ("cell", "adjusted"):
        counts = Counter(r[k] for r in real)
        common = [r for r in common if counts[r[k]] >= sets.MIN_PRINTED]
    return {
        "original": score(common, real),
        "adjusted": score(common, real, ("adjusted",)),
    }


def paired(cards):
    """Only compare charges on successful triples, but count every failed attempt."""
    ok = [r for r in cards if r["comparable"]]
    out = {"n": len(cards), "matched": len(ok), "split": sum(r["split"] for r in cards)}
    for method in ("rules", "fixed"):
        status = [r[method + "_status"] for r in cards]
        stats = {
            "cannot_pay": status.count("cannot_pay"),
            "unsupported": status.count("too_few_printed"),
            "retried": sum(r[method + "_attempts"] > 1 for r in cards),
        }
        if ok:
            stats["extra_pt"] = mean(r[method] - r["control"] for r in ok)
            stats["charge"] = mean(r[method + "_cost"] for r in ok)
        out[method] = stats
    return out


def by_key(rows, key):
    result = defaultdict(list)
    for r in rows:
        result[str(r[key])].append(r)
    return result


def with_tokens(row, methods):
    return {**row, **{k: row[k] + row["token_pt"] for k in methods}}


def analyze(made, real):
    """Use the same references for all three builders within each comparison."""
    out = {"generated": len(made), "printed": len(real), "pooled": score(made, real)}
    out["batches"] = {
        str(start): score([r for r in made if start <= r["group"] < start + 40], real)
        for start in (1, 41)
    }
    out["stable_support"] = common_support(made, real)
    out["controls"] = {}
    for name, keys in [
        ("cost", ("cell", "cost")),
        ("type", ("cell", "frame")),
        ("rarity", ("cell", "uncommon")),
        ("remaining", ("adjusted",)),
        ("no_length", ("mana", "flying")),
    ]:
        out["controls"][name] = score(made, real, keys)
    for key in ("mana", "frame", "uncommon", "flying", "family"):
        # The effect split uses the original reference in each cell. The other
        # splits also require the printed reference to agree on that attribute.
        keys = ("cell",) if key == "family" else ("cell", key)
        out[key] = {
            name: score(group, real, keys) for name, group in by_key(made, key).items()
        }
    out["split_test"] = score(made, real, methods=("rules", "split_size"))
    board = [with_tokens(r, METHODS) for r in made]
    target = [with_tokens(r, ["pt"]) for r in real]
    out["including_tokens"] = score(board, target)
    for key in ("family", "frame", "uncommon"):
        keys = ("cell",) if key == "family" else ("cell", key)
        out["by_" + key + "_with_tokens"] = {
            k: score(rows, target, keys) for k, rows in by_key(board, key).items()
        }
    out["family_by_batch"] = {
        str(start): {
            k: score(rows, real)
            for k, rows in by_key(
                [r for r in made if start <= r["group"] < start + 40], "family"
            ).items()
        }
        for start in (1, 41)
    }
    out["drop_set"] = {
        k: score(made, [r for r in real if r["group"] != k])
        for k in sorted({r["group"] for r in real})
    }
    active = [r for r in made if r["extra"]]
    out["entry_options"] = {
        "one_or_more": sum(r["entry_possible"] for r in active),
        "zero_zero": sum(r["entry_zero"] for r in active),
        "additional_over_trigger": sum(
            r["entry_possible"] and not r["split"] for r in active
        ),
    }
    out["paired"] = paired(active)
    out["by_cost"] = {k: paired(group) for k, group in by_key(active, "mana").items()}
    out["by_context"] = {
        k: paired(group) for k, group in by_key(active, "simple").items()
    }
    return out


def intervals(made, real):
    """Resample whole sets with identical draws for each pricing comparison."""

    def as_cards(rows, key):
        return [
            {
                "mv": r["mv"],
                "words": r["word_count"],
                "group": r["group"],
                "flying": r["flying"],
                "pt": r[key],
            }
            for r in rows
        ]

    target = as_cards(real, "pt")
    return {
        method: sets.advantage(
            {"current": as_cards(made, "rules"), method: as_cards(made, method)},
            target,
            method,
            "distance",
        )
        for method in ("words", "fixed", "split_size")
    }


def verify_replay(made, real, prior):
    """Remove the counter adjustments and 0/0s to recover both #41 distances."""
    old = [{**r, "pt": r["printed"]} for r in real if r["printed"]]
    for start, key in [(1, "2024"), (41, "replication")]:
        batch = [
            {**r, **{m: r[m] - r["extra"] for m in METHODS}}
            for r in made
            if start <= r["group"] < start + 40
        ]
        base = score(batch, old)
        expected = prior[key]
        if (
            len(batch) != expected["generated"]
            or base["n"] != expected["matched"]["cards"]
        ):
            raise ValueError("Generated sample size has changed")
        for m in ("words", "rules"):
            if not isclose(base[m]["distance"], expected["distance"][m]):
                raise ValueError("Replay differs from #41")


def study(catalog):
    reference_rows = reference(catalog)
    designs = list(generated_rows(range(1, 81)))
    prior = json.loads(REPORT.read_bytes())
    report = {}
    for year, end in [(2024, 2026), (2020, 2024)]:
        made = list(replay(designs, year))
        real = [r for r in reference_rows if year <= r["year"] < end]
        if year == 2024:
            verify_replay(made, real, prior)
        report[str(year)] = analyze(made, real)
        report[str(year)]["vs_rules"] = intervals(made, real)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.write_text(
        json.dumps(study(args.catalog), allow_nan=False, indent=2, sort_keys=True)
        + "\n"
    )
