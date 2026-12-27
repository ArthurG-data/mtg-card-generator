"""Replay the effects pilot on identical designs with pre-2024 prices."""

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from generation.budget_builder import BudgetBuilder
from generation.budget_trace import snapshot
from generation.effect_budget import EffectBudget, unpaired
from generation.validators import validate_generated_set
from models.budget_curve import RARITIES
from models.creature_size import describe, read_text
from models.rules_budget import RULES
from models.rules_core import describe_rules
from models.starting_size import counters
from models.vanilla_budget import mana
from scripts import audit_generator_budget as sets
from scripts.audit_rules import FROZEN
from scripts.audit_rules_gap import Capture, entry_stats
from scripts.audit_vanilla import development_sample

BATCHES = (1, 81, 121)
RATES = (
    "empty",
    "no_words",
    "instant_stats",
    "counter",
    "token",
    "activated_growth",
    "death_counter",
    "entry_draw",
    "attack_growth",
    "activated_draw",
)


def measure(text, power, toughness, mv):
    body = counters(text).after_triggers(power, toughness)
    if body is None:
        return None
    abilities, words = read_text(text, mixed=False)
    token, _ = entry_stats(text)
    bonus = sum(body) - power - toughness
    facts = describe_rules(text)[2]
    return {
        "cell": sets.cell(mv, "flying" in abilities, words),
        "body": sum(body),
        "board": sum(body) + token,
        "empty": not text.strip(),
        "no_words": not words,
        "instant_stats": bonus > 0 or token > 0,
        "counter": bonus > 0,
        "token": token > 0,
        "activated_growth": "activated: grow itself" in facts,
        "death_counter": "dies: grow others" in facts,
        "entry_draw": "enters: draw" in facts,
        "attack_growth": "attacks: grow itself" in facts,
        "activated_draw": "activated: draw" in facts,
    }


def reference(path):
    _, cards = development_sample(path)
    real = []
    for product, card in cards:
        r = describe(product, card, include_zero=True)
        if not r or r["year"] < FROZEN:
            continue
        if result := measure(card["text"], r["power"], r["pt"] - r["power"], r["mv"]):
            real.append(result)
    return real


def rates(rows):
    return {k: mean(r[k] for r in rows) for k in RATES}


def distance(rows, real, *, freeze=True):
    """Keep the same cards and pre-selection text bands for the primary comparison."""
    target = defaultdict(list)
    for r in real:
        target[r["cell"]].append(r)
    groups = defaultdict(list)
    for r in rows:
        key = r["original"] if freeze else r["cell"]
        if len(target[key]) >= sets.MIN_PRINTED:
            groups[key].append(r)
    n = sum(map(len, groups.values()))
    out = {"matched": n}
    if not n:
        return out
    for metric in ("body", "board"):
        gap = dist = 0
        for cell, group in groups.items():
            a = [r[metric] for r in group]
            b = [r[metric] for r in target[cell]]
            gap += len(a) * (mean(a) - mean(b))
            dist += len(a) * sets.distance(a, b)
        out[metric] = {"bias": gap / n, "distance": dist / n}
    return out


def batch(frames, real, builders):
    result = {}
    for method, builder in builders.items():
        rows = []
        stats = Counter()
        picks = Counter()
        for frame, seed in frames:
            raw = frame.assign(_stat_trace=[{} for _ in frame.index])
            made = builder.apply(raw, seed, trace=True)
            valid = validate_generated_set(made, require_synthesis=True)
            if not valid.is_valid:
                raise ValueError(valid.errors)
            for old, card in zip(
                frame.to_dict("records"), made.to_dict("records"), strict=True
            ):
                if (
                    card["rarity_name"] not in RARITIES
                    or "Creature" not in card["type_line"]
                ):
                    continue
                cost = mana(card["mana_cost"] or "")
                if not cost or not cost[0]:
                    continue
                trace = card["_stat_trace"]
                if "ledger" in trace:
                    snapshot(card)
                    stats["built"] += 1
                    stats["retried"] += int(trace["attempts"] > 1)
                else:
                    stats[trace["kept_because"]] += 1
                r = measure(
                    card["oracle_text"],
                    int(card["power"]),
                    int(card["toughness"]),
                    cost[0],
                )
                if r is None:
                    raise ValueError("Nonviable generated creature")
                abilities, words = read_text(old["oracle_text"], mixed=False)
                r["original"] = sets.cell(cost[0], "flying" in abilities, words)
                rows.append(r)
                if unpaired(old["abilities"]):
                    stats["proposals"] += 1
                    if "selection" in trace:
                        pick = trace["selection"]
                        picks[pick["chosen"]] += 1
                        effects = [c for c in pick["candidates"] if c["name"] != "body"]
                        affordable = sum(c["status"] == "built" for c in effects)
                        stats["some_unaffordable"] += int(affordable < len(effects))
                        stats["no_compatible_effect"] += int(not effects)
                        stats["none_affordable"] += int(
                            bool(effects) and not affordable
                        )
                        stats["declined_affordable"] += int(
                            pick["chosen"] == "body" and affordable > 0
                        )
                        stats["starting_zero"] += int(
                            card["power"] == card["toughness"] == 0
                        )
                        stats["changed_family"] += int(
                            pick["chosen"] != "body"
                            and pick["chosen"].split("/")[0] not in pick["proposed"]
                        )
                        stats["changed_text"] += int(
                            old["oracle_text"] != card["oracle_text"]
                        )
        result[method] = {
            "sets": len(frames),
            "cards": len(rows),
            "rates": rates(rows),
            "original_groups": distance(rows, real),
            "final_groups": distance(rows, real, freeze=False),
            "outcomes": dict(stats),
            "selected": dict(picks),
        }
    return result


def study(catalog):
    real = reference(catalog)
    out = {"printed": len(real), "rates": rates(real)}
    builders = {
        "rules": BudgetBuilder(FROZEN, setting=RULES),
        "pilot": EffectBudget(FROZEN),
    }
    for start in BATCHES:
        capture = Capture()
        sets.generate(range(start, start + 40), builders={"current": capture})
        out[str(start)] = batch(capture.frames, real, builders)
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.write_text(
        json.dumps(study(args.catalog), indent=2, allow_nan=False, sort_keys=True)
        + "\n"
    )
