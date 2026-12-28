"""Explore how setup, payment and enabler supply predict starting stats."""

import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from sklearn.feature_extraction import DictVectorizer

from scripts.audit_mana_layers import paired_interval
from scripts.audit_reduction_cost import evaluate as integer_choices
from scripts.audit_reduction_cost import mechanism, prepare, replay
from scripts.audit_vanilla import development_sample

MODELS = {
    "shared": (),
    "generic": ("generic",),
    "maximum": ("maximum",),
    "setup": ("scales", "this_turn"),
    "payment": ("payment",),
    "joint": ("maximum", "scales", "this_turn", "payment"),
    "mechanic": ("group",),
}
SUPPLY = {
    "mechanic": ("group",),
    "weighted": ("group", "weighted"),
    "equal": ("group", "equal"),
}


def properties(group, line, mv, pips):
    """Describe the discount using only the spell's cost and its own rule."""
    line = line.strip().lower()
    generic = mv - len(pips)
    maximum = generic
    fixed = re.search(r"this spell costs \{(\d+)\} less to cast if ", line)
    if fixed:
        maximum = min(generic, int(fixed[1]))
    elif "in your party" in line:
        maximum = min(generic, 4)
    elif "basic land type" in line:
        maximum = min(generic, 5)
    elif cap := re.search(r"by more than \{(\d+)\}", line):
        maximum = min(generic, int(cap[1]))
    elif group == "emerge":
        # The generic part of the alternative payment can be covered by a sacrifice.
        maximum = min(generic, mv - len(re.findall(r"\{[wubrgc]\}", line)))
    payment = "check"
    if group in {"improvise", "convoke"}:
        payment = "tap"
    elif group in {"delve", "emerge"} or "bargained" in line:
        payment = "spend"
    return {
        "per_opponent": "for each opponent" in line,
        "generic": generic,
        "maximum": maximum,
        "scales": fixed is None,
        "this_turn": "this turn" in line,
        "payment": payment,
    }


def qualifying(group, line):
    """Only count selectors that can be matched on a single card face."""
    line = line.strip().lower()
    if group == "convoke":
        return {"Creature"}
    if group == "improvise":
        return {"Artifact"}
    if group == "affinity":
        return {
            "artifacts": {"Artifact"},
            "creatures": {"Creature"},
            "enchantments": {"Enchantment"},
            "equipment": {"Equipment"},
            "citizens": {"Citizen"},
            "gates": {"Gate"},
        }.get(line.removeprefix("affinity for "))
    if group == "graveyard":
        for phrase, types in (
            ("creature", {"Creature"}),
            ("instant and sorcery", {"Instant", "Sorcery"}),
            ("land", {"Land"}),
        ):
            if line.endswith(f"for each {phrase} card in your graveyard."):
                return types
    return None


def supply(pool, target, types):
    other = [c for c in pool if c["name"] != target["name"]]
    matches = [
        c
        for c in other
        if c["mv"] < target["mv"] and types.intersection(c["front"] + c["subs"])
    ]
    return {
        "weighted": sum(c["weight"] for c in matches) / sum(c["weight"] for c in other),
        "equal": len(matches) / len(other),
    }


def sample(cards):
    pools = defaultdict(list)
    for product, card in cards:
        if card["rarity"] in {"common", "uncommon"}:
            pools[product["code"]].append(card)
    for product, card in cards:
        if product["release"] < "2010-01-01" or not (r := prepare(product, card)):
            continue
        if r["group"] != "control":
            line = next(t for t in card["text"].splitlines() if mechanism(t))
            r.update(properties(r["group"], line, r["mv"], r["pips"]))
            if types := qualifying(r["group"], line):
                r.update(supply(pools[product["code"]], card, types))
        yield r


def features(row, keys):
    unit = {"generic": 3, "maximum": 3, "weighted": 0.25, "equal": 0.25}
    return {k: row[k] / unit[k] if k in unit else row[k] for k in keys}


def fit(train, errors, targets, keys):
    """Fit mana offsets to earlier signed errors, weighted by the first P+T step."""
    vectorizer = DictVectorizer(sparse=False)
    x = vectorizer.fit_transform([features(r, keys) for r in train])
    step = errors[:, 0] - errors[:, 1]
    design = np.column_stack((np.ones(len(train)), x)) * step[:, None]
    penalty = 5 * np.mean(step**2) * np.eye(design.shape[1])
    penalty[0, 0] = 0
    beta = np.linalg.solve(design.T @ design + penalty, design.T @ errors[:, 0])
    z = vectorizer.transform([features(r, keys) for r in targets])
    return beta[0] + z @ beta[1:]


def interpolate(errors, amounts):
    """Average adjacent quotes, preserving the actual nonlinear P+T curve."""
    lower = np.floor(amounts).astype(int)
    upper = np.ceil(amounts).astype(int)
    i = np.arange(len(errors))
    return errors[i, lower] + (amounts - lower) * (errors[i, upper] - errors[i, lower])


def predict(rows, errors, models):
    years = np.array([r["year"] for r in rows])
    targets = [r for r in rows if r["year"] >= 2020]
    target_years = years[years >= 2020]
    offsets = {"printed": np.zeros(len(targets)), "one": np.ones(len(targets))}
    cap = np.array([min(3, r["maximum"]) for r in targets])
    counts = {}
    for start, stop in ((2020, 2024), (2024, 2026)):
        earlier = [r for r in rows if r["year"] < start]
        later = [r for r in targets if start <= r["year"] < stop]
        if not later:
            continue
        counts[start] = {
            k: dict(Counter(str(r[k]) for r in earlier))
            for k in ("payment", "scales", "this_turn", "group")
        }
        use = (target_years >= start) & (target_years < stop)
        for name, keys in models.items():
            amounts = fit(earlier, errors[years < start], later, keys)
            offsets.setdefault(name, np.zeros(len(targets)))[use] = amounts
    offsets = {k: np.clip(a, 0, cap) for k, a in offsets.items()}
    residual = {k: interpolate(errors[years >= 2020], a) for k, a in offsets.items()}
    return targets, offsets, residual, counts


def compare(rows, offsets, residual, reference):
    sets = np.array([r["set"] for r in rows])
    models = {}
    for name, err in residual.items():
        change = err**2 - residual[reference] ** 2
        score = {
            "mse": float(np.mean(err**2)),
            "mae": float(np.mean(abs(err))),
            "mean_offset": float(offsets[name].mean()),
            "change": float(change.mean()),
            "improved": int((change < -1e-10).sum()),
            "worse": int((change > 1e-10).sum()),
        }
        if len(set(sets)) > 1:
            score["range_90"] = paired_interval(sets, change)
            omitted = [float(change[sets != s].mean()) for s in sorted(set(sets))]
            score["omit_range"] = [min(omitted), max(omitted)]
        models[name] = score
    return {
        "cards": len(rows),
        "sets": len(set(sets)),
        "reference": reference,
        "models": models,
    }


def evaluate(rows, errors, models, reference):
    targets, offsets, residual, counts = predict(rows, errors, models)
    out = {"training": counts}
    groups = np.array([r["group"] for r in targets])
    transfer = groups != "affinity"
    early = np.array([r["year"] < 2024 for r in targets])
    masks = {
        "all": np.ones(len(targets), dtype=bool),
        "non_affinity": transfer,
        "2020_23": transfer & early,
        "2024_25": transfer & ~early,
    }
    masks.update({g: groups == g for g in sorted(set(groups))})
    for group, mask in masks.items():
        if any(mask):
            out[group] = compare(
                [r for r, take in zip(targets, mask, strict=True) if take],
                {k: a[mask] for k, a in offsets.items()},
                {k: e[mask] for k, e in residual.items()},
                reference,
            )
    out["estimates"] = [
        {"name": r["name"], "offsets": {k: float(v[i]) for k, v in offsets.items()}}
        for i, r in enumerate(targets)
    ]
    return out


def follow_up(rows, errors):
    """Remove one property at a time and compare with previous policies."""
    joint = MODELS["joint"]
    models = {"joint": joint, "shared": ()}
    for key in joint:
        models[f"without_{key}"] = tuple(k for k in joint if k != key)
    targets, offsets, residual, _ = predict(rows, errors, models)
    years = np.array([r["year"] for r in rows])
    groups = np.array([r["group"] for r in rows])
    earlier_policy = integer_choices(errors, years, groups)["separate"]
    offsets["separate"] = np.array([x for x in earlier_policy if x is not None])
    offsets["midpoint"] = np.full(len(targets), 0.5)
    for name in ("separate", "midpoint"):
        residual[name] = interpolate(errors[years >= 2020], offsets[name])
    use = groups[years >= 2020] != "affinity"
    result = compare(
        [r for r in targets if r["group"] != "affinity"],
        {k: v[use] for k, v in offsets.items()},
        {k: v[use] for k, v in residual.items()},
        "joint",
    )
    result["card_loss_minus_joint"] = {
        r["name"]: {
            k: float(e[i] ** 2 - residual["joint"][i] ** 2) for k, e in residual.items()
        }
        for i, r in enumerate(targets)
        if use[i]
    }
    # A per-opponent reduction has at most one qualifying player in a duel.
    duel = [
        dict(r, maximum=min(r["maximum"], 1)) if r["per_opponent"] else r for r in rows
    ]
    _, _, duel_errors, _ = predict(duel, errors, {"joint": joint})
    result["duel_mse"] = float(np.mean(duel_errors["joint"][use] ** 2))
    return result


def study(path):
    base, cards = development_sample(path)
    rows, errors = replay(list(sample(cards)))
    out = {"source": base["source"]}
    fields = (
        "name",
        "year",
        "set",
        "mv",
        "group",
        "generic",
        "per_opponent",
        "maximum",
        "scales",
        "this_turn",
        "payment",
        "weighted",
        "equal",
    )
    out["examples"] = [
        {k: r[k] for k in fields if k in r} for r in rows if r["group"] != "control"
    ]
    for model, err in errors.items():
        out[model] = {}
        for label, low, high in [("main", 4, 7), ("expanded", 3, 9)]:
            mask = np.array(
                [r["group"] != "control" and low <= r["mv"] <= high for r in rows]
            )
            subset = [r for r, m in zip(rows, mask, strict=True) if m]
            table = evaluate(subset, err[mask], MODELS, "shared")
            table["follow_up"] = follow_up(subset, err[mask])
            eligible = np.array(["weighted" in r for r in subset])
            table["supply"] = evaluate(
                [r for r in subset if "weighted" in r],
                err[mask][eligible],
                SUPPLY,
                "mechanic",
            )
            out[model][label] = table
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.write_text(
        json.dumps(study(args.catalog), indent=2, sort_keys=True, allow_nan=False)
        + "\n"
    )
