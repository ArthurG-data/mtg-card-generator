"""Explain the PR #40 size gap without changing sampling or the budget model."""

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path
from random import Random

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from generation.budget_builder import BudgetBuilder, choose
from generation.text_synthesizer import PAYLOAD_ABILITIES, TRIGGER_ABILITIES
from models.budget_curve import RARITIES
from models.creature_size import CURRENT, describe, read_text, row, whole_points
from models.rules_budget import RULES, RuleSizes, generic_words, load_rules, terms
from models.rules_core import NUMBERS, describe_rules
from models.vanilla_budget import mana
from scripts import audit_generator_budget as sets
from scripts.audit_rules import FROZEN
from scripts.audit_size import load
from scripts.audit_vanilla import development_sample

TYPES = ROOT / "data/creature_types_v1.json"
REPORT = ROOT / "data/rules_gap_v1.json"
MODELS = {"words": CURRENT, "rules": RULES}


def commitment(pips):
    if not pips:
        return "generic"
    if len(pips) == 1:
        return "one"
    return "mixed" if len(set(pips)) > 1 else "same"


def covariates(kind, pips, mv, types, subs):
    if kind == "mana":
        return {
            "cost " + str(mv) + "/" + pips: 1,
            "symbols " + pips: 1,
            "pattern " + commitment(pips): 1,
        }
    if kind == "frame":
        return {"frame " + k: 1 for k in types if k != "Creature"}
    if kind == "subtype":
        return {"subtype " + k: 1 for k in subs}
    raise ValueError(kind)


def match(made, printed, keys):
    """Attach one printed cell mean per generated card on supported cells."""
    groups = printed.groupby(keys)
    means = groups.mean(numeric_only=True)
    means = means.loc[groups.size() >= sets.MIN_PRINTED]
    index = (
        pd.MultiIndex.from_frame(made[keys])
        if len(keys) > 1
        else pd.Index(made[keys[0]])
    )
    use = index.isin(means.index)
    a = made.loc[use].reset_index(drop=True)
    b = means.reindex(index[use]).reset_index(drop=True)
    return a, b


def settlement(budget, result, seed):
    """Replay just the first proposal, including the original order of payments."""
    rng = Random(seed)
    allowance = choose(budget["probabilities"], rng)
    costs = result["prices"].values()
    paid = sum(choose(whole_points(v), rng) for v in costs)
    retry = sum(result["body"]) - (allowance - paid)
    if result["attempts"] == 1 and retry:
        raise ValueError("First proposal does not match the builder")
    return {
        "sample": allowance - budget["mean"],
        "round": sum(costs) - paid,
        "retry": retry,
    }


# Count fixed material placed by simple entry instructions. Ignore choices,
# variable counts and later triggers, even if the same effect tag is present.
COUNT = "(" + "|".join(NUMBERS) + r"|\d+)"
ENTRY_TOKEN = re.compile(
    r"when this creature enters, create "
    + COUNT
    + r' (?:tapped )?(\d+)/(\d+) [a-z \'-]*creature tokens?(?: with .+)?\."?'
)
ENTRY_COUNTER = re.compile(
    r"(?:when this creature enters, put |this creature enters with )"
    + COUNT
    + r" \+1/\+1 counters? on (?:this creature|it)\."
)


def entry_stats(text):
    tokens = counters = 0
    for line in text.lower().splitlines():
        line = line.strip()
        if re.search(r"\b(if|for each)\b", line.split('"')[0]):
            continue
        if found := ENTRY_TOKEN.fullmatch(line):
            n, p, t = found.groups()
            tokens += (int(n) if n.isdigit() else NUMBERS[n]) * (int(p) + int(t))
        if found := ENTRY_COUNTER.fullmatch(line):
            n = found[1]
            counters += 2 * (int(n) if n.isdigit() else NUMBERS[n])
    return tokens, counters


def extract(path):
    base, cards = development_sample(path)
    return {
        "source": base["source"],
        "rows": [
            [c["code"], c["name"], c["front"], c["subs"], *entry_stats(c["text"])]
            for p, c in cards
            if describe(p, c)
        ],
    }


def printed_rows():
    data, rows = load()
    types = json.loads(TYPES.read_bytes())
    if data["source"] != types["source"]:
        raise ValueError("Creature types use a different catalogue")
    parsed = load_rules(data, rows)
    for r, t, (code, name, front, subs, tokens, counters) in zip(
        rows, parsed, types["rows"], strict=True
    ):
        if (r["set"], r["name"]) != (code, name):
            raise ValueError("Type table is out of order")
        yield {
            "name": name,
            "group": code,
            "year": r["year"],
            "pt": r["pt"],
            "mv": r["mv"],
            "pips": r["pips"],
            "uncommon": r["uncommon"],
            "types": front,
            "subs": subs,
            "words": r["words"],
            "abilities": r["abilities"],
            "mixed": r["mixed"],
            "parsed": t,
            "entry": (tokens, counters),
        }


class Capture:
    """Observe the exact pre-budget frame and derived seed from sample_set_with_stats."""

    def __init__(self):
        self.frames = []

    def apply(self, frame, seed, trace=False):
        self.frames.append((frame, seed))
        return frame


def generated_rows(seeds=sets.SEEDS):
    capture = Capture()
    sets.generate(seeds, builders={"current": capture})
    for group, (frame, seed) in zip(seeds, capture.frames, strict=True):
        for pos, c in enumerate(frame.to_dict("records")):
            cost = mana(c["mana_cost"] or "")
            if (
                pd.isna(c["power"])
                or c["rarity_name"] not in RARITIES
                or not cost
                or not cost[0]
            ):
                continue
            mv, pips = cost
            text = c["oracle_text"] or ""
            types, _, subs = c["type_line"].partition(" — ")
            abilities, words = read_text(text, mixed=False)
            mixed = sorted(set(read_text(text)[0]) - set(abilities))
            classic, count, facts, _ = describe_rules(text)
            yield {
                "group": group,
                "pos": pos,
                "seed": f"{seed}:{pos}:body",
                "name": c["card_name"],
                "mv": mv,
                "pips": pips,
                "uncommon": c["rarity_name"] == "uncommon",
                "types": types.split(),
                "subs": subs.split(),
                "words": words,
                "abilities": abilities,
                "mixed": mixed,
                "pt": int(c["power"] + c["toughness"]),
                "card": c,
                "entry": entry_stats(text),
                "parsed": {"abilities": classic, "words": count, "facts": facts},
            }


def design(r):
    return {
        "mv": r["mv"],
        "pips": r["pips"],
        "rarity": RARITIES[r["uncommon"]],
        "family": "expansion",
        "frame": "Creature",
    }


def family(key):
    """Regroup signed feature contributions without crediting any term twice."""
    if key.startswith("pay "):
        return "payments"
    if key.startswith("keyword: "):
        return "other keywords"
    if key.startswith("flying in "):
        return "flying color"
    label = key.split(": ")[-1].split(" / ")[-1]
    if label in ("draw", "scry", "surveil", "card selection"):
        return "draw and filtering"
    return label


def raw(builder, r):
    """Split the unfloored prediction into signed P+T contributions at a fixed year."""
    rules = isinstance(builder.sizes, RuleSizes)
    a = r["parsed"] if rules else r
    facts = a.get("facts", {})
    base = builder.coef[: builder.sizes.base] if rules else builder.coef

    def size(abilities, words=0):
        return float(
            np.dot(
                base,
                row(
                    {**r, "year": builder.year, "abilities": abilities, "words": words}
                ),
            )
        )

    abilities = a["abilities"] if rules else sorted(set(a["abilities"] + a["mixed"]))
    plain = size([])
    kw = size(abilities)
    count = generic_words(a["words"], facts) if rules else a["words"]
    parts = {
        "plain": plain,
        "keywords": kw - plain,
        "generic": size(abilities, count) - kw,
    }
    details = Counter()
    if rules:
        for k, v in terms(facts, abilities, r["pips"], RULES).items():
            if k in builder.sizes.index:
                details[family(k)] += float(v * builder.coef[builder.sizes.index[k]])
    parts["effects"] = sum(details.values())
    parts["raw"] = sum(parts.values())
    return parts, details


def unpaired_stats(abilities):
    """Reconstruct the ordered pairing in _synthesize_creature_text."""
    slots = sum(k in abilities for k in TRIGGER_ABILITIES)
    left = [k for k in PAYLOAD_ABILITIES if k in abilities][slots:]
    return "tokens" in left, "counters" in left


def audit_card(r, builders):
    """Preserve eligible cards even when a builder leaves the body unchanged."""
    cell = sets.cell(r["mv"], "flying" in r["abilities"], r["words"])
    facts = r["parsed"]["facts"]
    rec = {
        "group": r["group"],
        "name": r["name"],
        "cell": cell,
        "band": sets.lengths(r["words"]),
        "mv": r["mv"],
        "pips": r["pips"],
        "pattern": commitment(r["pips"]),
        "n_pips": len(r["pips"]),
        "colors": len(set(r["pips"])),
        "uncommon": r["uncommon"],
        "frame": " ".join(sorted(r["types"])),
        "subtypes": " ".join(sorted(r["subs"])),
        "pt": r["pt"],
        "words": r["words"],
        "flying": "flying" in r["abilities"],
        "n_effects": sum(" / " in k for k in facts),
        "unread": "unread" in facts,
        "broad": "enters: make creature" in facts or "enters: grow itself" in facts,
    }
    token, counter = r["entry"]
    rec.update(
        extra=(token + counter) > 0,
        token=token,
        counter=counter,
        entry=token + counter,
        free_counter=counter > 0,
        free_token=token > 0,
    )
    if "card" in r:
        loose_token, loose_counter = unpaired_stats(r["card"]["abilities"])
        if (loose_token and not token) or (loose_counter and not counter):
            raise ValueError("Unpaired ability did not produce the expected entry text")
        rec.update(
            unpaired_token=loose_token,
            unpaired_counter=loose_counter,
            pos=r["pos"],
            seed=r["seed"],
            text=r["card"]["oracle_text"],
            cost=r["card"]["mana_cost"],
        )
    else:
        rec.update(year=r["year"])
    rec["exact"] = str(r["mv"]) + "/" + r["pips"]
    for version, builder in builders.items():
        pieces, detail = raw(builder, r)
        if version == "rules":
            rec.update({"term " + k: v for k, v in detail.items()})
            rec.update({"has " + k.split(" / ")[1]: 1 for k in facts if " / " in k})
        if "card" in r:
            result = builder.build(r["card"], r["seed"])
            built = result["status"] == "built"
            pieces.update(
                status=result["status"],
                body=sum(result["body"]) if built else r["pt"],
                attempts=result.get("attempts", 0),
                blend=0.0,
                floor=0.0,
                sample=0.0,
                round=0.0,
                retry=0.0,
                fallback=0.0,
            )
            if built:
                budget = builder._budget(design(r))
                pieces.update(settlement(budget, result, r["seed"]))
                pieces["blend"] = budget["mean"] - pieces["plain"]
                pieces["floor"] = (
                    pieces["plain"] - sum(result["prices"].values()) - pieces["raw"]
                )
            else:
                pieces["fallback"] = r["pt"] - pieces["raw"]
        rec.update({version + "_" + k: v for k, v in pieces.items()})
    return rec


STAGES = ("blend", "floor", "sample", "round", "retry", "fallback")


def breakdown(a, b, model):
    """Mean generated P+T minus cell-weighted printed P+T, signed throughout."""
    prefix = model + "_"
    parts = {"forecast": float((b[prefix + "raw"] - b.pt).mean())}
    for k in ("plain", "keywords", "generic", "effects"):
        parts[k] = float(a[prefix + k].mean() - b[prefix + k].mean())
    parts.update({k: float(a[prefix + k].mean()) for k in STAGES})
    if not np.isclose(sum(parts.values()), (a[prefix + "body"] - b.pt).mean()):
        raise ValueError("Budget steps do not reconcile")
    return parts


def sensitivity(made, real, keys):
    return compare_controls(*match(made, real, keys), real)


def compare_controls(a, b, real):
    if a.empty:
        return {"cards": 0}
    _, original = match(a, real, ["cell"])
    before = float((a.rules_body - original.pt).mean())
    after = float((a.rules_body - b.pt).mean())
    return {"cards": len(a), "before": before, "after": after, "change": after - before}


def shared_subtype(made, real):
    """Use each print at most once even when several subtype words overlap."""
    labels = made[["cell", "subtypes"]].drop_duplicates()
    labels = (
        labels.assign(shared=labels.subtypes.str.split()).explode("shared").dropna()
    )
    prints = (
        real[["cell", "pt"]]
        .assign(shared=real.subtypes.str.split(), print_id=range(len(real)))
        .explode("shared")
    )
    pool = labels.merge(prints, on=["cell", "shared"]).drop_duplicates(
        ["cell", "subtypes", "print_id"]
    )
    a, b = match(made, pool, ["cell", "subtypes"])
    return compare_controls(a, b, real)


def gain(old, new, groups):
    ids, idx = np.unique(groups, return_inverse=True)
    a, b = (np.bincount(idx, weights=loss) for loss in (old, new))
    draws = np.random.default_rng(21).integers(len(ids), size=(1000, len(ids)))
    values = 1 - b[draws].sum(axis=1) / a[draws].sum(axis=1)
    return {
        "value": float(1 - b.sum() / a.sum()),
        "range_90": np.quantile(values, [0.05, 0.95]).tolist(),
    }


def mix_adjustment(model, coef, kinds, rows, generated):
    """Isolate the contribution of the extra columns with the 2024 fit."""

    def score(cards):
        records = []
        for r in cards:
            delta = sum(
                coef[model.index[key]] * v
                for kind in kinds
                for key, v in covariates(
                    kind, r["pips"], r["mv"], r["types"], r["subs"]
                ).items()
                if key in model.index
            )
            records.append(
                {
                    "cell": sets.cell(r["mv"], "flying" in r["abilities"], r["words"]),
                    "delta": delta,
                }
            )
        return pd.DataFrame(records)

    a, b = match(
        score(generated), score(r for r in rows if r["year"] >= FROZEN), ["cell"]
    )
    return float((a.delta - b.delta).mean())


def probe(rows, generated):
    """Out-of-year tests, adding only the named variables to the same rules fit."""
    out = {}
    for kind in ("baseline", "mana", "frame", "subtype", "all"):
        kinds = (
            ("mana", "frame", "subtype")
            if kind == "all"
            else ()
            if kind == "baseline"
            else (kind,)
        )
        design_rows = []
        for r in rows:
            facts = r["parsed"]["facts"].copy()
            for key in kinds:
                facts.update(covariates(key, r["pips"], r["mv"], r["types"], r["subs"]))
            design_rows.append({**r["parsed"], "facts": facts})
        model = RuleSizes(design_rows)
        groups = np.array([r["group"] for r in rows])
        loss = np.zeros(len(rows))
        for year in range(2010, 2026):
            due = model.year == year
            coef = model.fit(year, RULES["half_life"], RULES["shrink"])
            gap = model.y[due] - model.x[due] @ coef
            loss[due] = model.weight[due] * gap**2
        if not kinds:
            baseline = loss
        else:
            out[kind] = {
                "mix": mix_adjustment(
                    model,
                    model.fit(FROZEN, RULES["half_life"], RULES["shrink"]),
                    kinds,
                    rows,
                    generated,
                )
            }
        for a, z in [(2010, 2020), (2020, 2026)]:
            use = (a <= model.year) & (model.year < z)
            if kinds:
                out[kind][str(a)] = gain(baseline[use], loss[use], groups[use])
            else:
                out[str(a)] = {
                    "cards": int(use.sum()),
                    "baseline": float(loss[use].mean()),
                }
    return out


def reweight(made, printed, control=None, flag="extra"):
    """Match the fraction with entry material within each original cell.

    Hold cell weights fixed. Drop cells with no examples of a needed design.
    """
    values = []
    keys = ["cell", control] if control else "cell"
    groups = printed.groupby(keys)
    for cell, g in made.groupby(keys):
        if cell not in groups.groups:
            continue
        p = groups.get_group(cell)
        if len(p) < sets.MIN_PRINTED or not set(p[flag]) <= set(g[flag]):
            continue
        target = p[flag].value_counts(normalize=True)
        weights = g[flag].map(target).fillna(0) / g[flag].map(g[flag].value_counts())
        after = np.average(g.rules_body, weights=weights)
        values.append((len(g), g.rules_body.mean() - p.pt.mean(), after - p.pt.mean()))
    if not values:
        return {"cards": 0}
    counts, before, after = zip(*values, strict=True)
    return {
        "cards": sum(counts),
        "before": float(np.average(before, weights=counts)),
        "after": float(np.average(after, weights=counts)),
    }


def frames(raw, generated, year):
    builders = {k: BudgetBuilder(year, setting=v) for k, v in MODELS.items()}

    def frame(rows):
        return pd.DataFrame([audit_card(r, builders) for r in rows]).fillna(0)

    real = frame(r for r in raw if r["year"] >= year)
    made = frame(generated)
    return made, real


def ranges(made, real):
    """Paired set bootstrap. Re-evaluate the five-print minimum in each draw."""
    rng = np.random.default_rng(21)
    cells = sorted(set(made.cell) & set(real.cell))

    def resample(data, cols):
        groups = data.group.unique()
        repeats = rng.multinomial(
            len(groups), np.full(len(groups), 1 / len(groups)), 1000
        )
        totals = data.assign(n=1).groupby(["group", "cell"])[["n", *cols]].sum()
        return {
            k: repeats
            @ totals[k]
            .unstack(fill_value=0)
            .reindex(index=groups, columns=cells)
            .values
            for k in totals
        }

    m = resample(made, ["rules_body", "words_body", "entry"])
    p = resample(real, ["pt", "entry"])
    ok = p["n"] >= sets.MIN_PRINTED
    counts = (ok * m["n"]).sum(1)
    weight = m["n"] / np.maximum(p["n"], 1)
    body = m["rules_body"] - p["pt"] * weight

    def limits(x):
        draws = (ok * x).sum(1)
        return np.quantile(
            draws[counts > 0] / counts[counts > 0], [0.05, 0.95]
        ).tolist()

    return {
        "body": limits(body),
        "shift": limits(m["rules_body"] - m["words_body"]),
        "with_entry": limits(body + m["entry"] - p["entry"] * weight),
    }


def distribution(a, real):
    """Cross over observed outcomes on the same designs, keeping card weights."""
    target = sets.cells(real.to_dict("records"))
    variants = {
        "words": a.words_body,
        "rules": a.rules_body,
        "only_entry": a.rules_body.where(a.extra, a.words_body),
        "only_other": a.words_body.where(a.extra, a.rules_body),
    }
    return {
        k: float(
            sum(
                len(v) * sets.distance(v, target[cell]) for cell, v in x.groupby(a.cell)
            )
            / len(a)
        )
        for k, x in variants.items()
    }


def paired(a, b):
    if a.empty:
        return {"cards": 0}
    return {
        "cards": len(a),
        "body": float((a.rules_body - b.pt).mean()),
        "old": float((a.words_body - b.pt).mean()),
        "shift": float((a.rules_body - a.words_body).mean()),
        "with_entry": float((a.rules_body + a.entry - b.pt - b.entry).mean()),
    }


def summarize(made, real):
    a, b = match(made, real, ["cell"])

    def group(keys, key):
        x, y = match(made, real, keys)
        return {
            str(label): paired(x.loc[g.index], y.loc[g.index])
            for label, g in x.groupby(key)
        }

    def shares(k):
        return {"generated": float(a[k].mean()), "printed": float(b[k].mean())}

    effect_costs = (
        a.filter(regex="^term ")
        .mean()
        .subtract(b.filter(regex="^term ").mean(), fill_value=0)
    )
    effects = {}
    for key in sorted(set(made.columns) & set(real.columns)):
        if not key.startswith("has "):
            continue
        label = key[4:]
        printed = real[real[key] > 0]
        effects[label] = {
            **shares(key),
            "printed_cards": len(printed),
            "forecast": float((printed.rules_raw - printed.pt).mean()),
        }
    stages = {k: breakdown(a, b, k) for k in MODELS}
    stats = {
        k: {
            "status": dict(Counter(made[k + "_status"])),
            "retried": int((a[k + "_attempts"] > 1).sum()),
        }
        for k in MODELS
    }
    return {
        "generated": len(made),
        "printed": len(real),
        "sets": int(real.group.nunique()),
        "matched": paired(a, b),
        "range_90": ranges(made, real),
        "unpaired": {
            "token": int(a.unpaired_token.sum()),
            "counter": int(a.unpaired_counter.sum()),
            "any": int((a.unpaired_token | a.unpaired_counter).sum()),
            "all": int(
                (
                    (a.free_token == a.unpaired_token)
                    & (a.free_counter == a.unpaired_counter)
                    & a.extra
                ).sum()
            ),
        },
        "stages": stages,
        "outcomes": stats,
        "distance": distribution(a, real),
        "entry": {
            label: paired(a[mask], b[mask])
            for label, mask in {
                "any": a.extra,
                "neither": ~a.extra,
                "both": a.free_token & a.free_counter,
                "token": a.free_token & ~a.free_counter,
                "counter": a.free_counter & ~a.free_token,
            }.items()
        },
        "mix": {
            k: shares(k)
            for k in (
                "broad",
                "free_counter",
                "free_token",
                "extra",
                "token",
                "counter",
                "entry",
                "n_pips",
                "colors",
                "words",
                "n_effects",
                "uncommon",
                "unread",
            )
        },
        "terms": effect_costs.to_dict(),
        "effects": effects,
        "reweight": reweight(made, real),
        "reweight_exact": reweight(made, real, control="exact"),
        "reweight_frame": reweight(made, real, control="frame"),
        "reweight_broad": reweight(made, real, flag="broad"),
        "bands": group(["cell"], "band"),
        "patterns": group(["cell", "pattern"], "pattern"),
        "frames": group(["cell", "frame"], "frame"),
        "shared_subtype": shared_subtype(made, real),
        "controls": {
            k: sensitivity(made, real, ["cell", k])
            for k in [
                "n_pips",
                "pattern",
                "exact",
                "frame",
                "subtypes",
                "uncommon",
                "n_effects",
            ]
        },
    }


def study(directory=None):
    rows = list(printed_rows())
    generated = list(generated_rows(range(1, 81)))
    original = [r for r in generated if r["group"] in sets.SEEDS]
    made, real = frames(rows, generated, FROZEN)
    if directory:
        directory.mkdir(parents=True, exist_ok=True)
        supported = real.cell.value_counts()
        for label, data in [("generated", made), ("printed", real)]:
            data.assign(
                supported=data.cell.map(supported).fillna(0) >= sets.MIN_PRINTED
            ).to_csv(directory / f"{label}.csv", index=False)
    first = made.group.isin(sets.SEEDS)
    return {
        str(FROZEN): summarize(made[first], real),
        "replication": summarize(made[~first], real),
        "2020": summarize(*frames(rows, original, 2020)),
        "probe": probe(rows, original),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--extract",
        type=Path,
        help="Refresh types and immediate stats from the pinned catalogue",
    )
    parser.add_argument(
        "--rebuild", action="store_true", help="Replay both budgets and save the study"
    )
    parser.add_argument(
        "--cards",
        type=Path,
        help="Also export the 2024 comparison as two CSVs during replay",
    )
    parser.add_argument("--graphs", type=Path, help="Draw charts from the saved study")
    args = parser.parse_args()
    if args.cards and not args.rebuild:
        parser.error("--cards requires --rebuild")
    if args.extract:
        TYPES.write_text(
            json.dumps(extract(args.extract), separators=(",", ":")) + "\n"
        )
    if args.rebuild:
        REPORT.write_text(
            json.dumps(study(args.cards), sort_keys=True, allow_nan=False) + "\n"
        )
    if args.graphs:
        from scripts.rules_gap_figures import figures

        figures(json.loads(REPORT.read_bytes()), args.graphs)
    if not (args.extract or args.rebuild or args.graphs):
        parser.error("Choose --extract, --rebuild or --graphs")


if __name__ == "__main__":
    main()
