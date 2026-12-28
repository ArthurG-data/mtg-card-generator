"""Paired seed check for activation prices, using the pre-2024 fit only."""

from concurrent.futures import ProcessPoolExecutor
from random import Random

import numpy as np

from generation.color_budget import ColorBudget
from generation.validators import validate_generated_set
from models.budget_curve import RARITIES
from models.mana_layers import COLOR_POWER, forecast
from models.vanilla_budget import mana
from scripts import audit_color_generation as audit
from scripts.audit_ability_pricing import mix

SEEDS = range(241, 281)


def prices(builder, frame):
    queries = []
    prepared = []
    for pos, (idx, card) in enumerate(frame.iterrows()):
        if card["rarity_name"] not in RARITIES or "Creature" not in card["type_line"]:
            continue
        prep = builder._prepare(card)
        if isinstance(prep, str):
            prepared.append((idx, pos, {}, 0, 0, 0))
            continue
        row, prior, delta = prep
        start = len(queries)
        queries.extend(dict(row, pt=pair) for pair in prior)
        prepared.append((idx, pos, prior, delta, start, row["mv"]))
    forecasts = forecast(COLOR_POWER, builder.train, queries)
    out = []
    for idx, pos, prior, delta, start, mv in prepared:
        weights = (
            forecasts[1:, start : start + len(prior), mv - 1]
            if prior
            else np.empty((2, 0))
        )
        out.append((idx, pos, prior, delta, weights))
    return out


def prepare(seeds):
    capture = audit.Capture()
    _, checks, _ = audit.sets.generate(seeds, builders={"current": capture})
    if checks.get("current_valid") != len(seeds):
        raise ValueError(checks)
    builder = ColorBudget(audit.YEAR)
    out = []
    for seed, (frame, draw_seed) in zip(seeds, capture.frames, strict=True):
        out.append((seed, frame, draw_seed, prices(builder, frame)))
        print("Priced", seed, flush=True)
    return out


def drafts(workers, seeds=SEEDS):
    with ProcessPoolExecutor(max_workers=workers) as pool:
        return [
            item
            for group in pool.map(
                prepare, [seeds[i : i + 2] for i in range(0, len(seeds), 2)]
            )
            for item in group
        ]


def draw(prior, likelihood, share, seed, pos):
    return sample_body(prior, mix(*likelihood)[share], seed, pos)


def sample_body(prior, likelihood, seed, pos):
    weights = likelihood * np.array(list(prior.values()))
    if weights.sum() <= 0:
        return None
    rng = Random(f"{seed}:{pos}:color-body")
    return rng.choices(list(prior), weights=weights / weights.sum())[0]


def activation_policy(text, row, choices):
    from scripts.audit_ability_pricing import paragraphs
    from scripts.audit_activation_prices import action, policies

    row.update(action=action(text), single=paragraphs(text) == 1)
    return policies(row, choices)


def paired(draft, choices, *, assign=activation_policy):
    def likelihoods(idx, text, row, weights):
        grid = mix(*weights)
        return {k: grid[i] for k, i in assign(text, row, choices).items()}

    return replay(draft, likelihoods)


def replay(draft, likelihoods):
    """Use identical random draws and validate the complete draft under each policy."""
    from models.mana_layers import ability_text

    seed, frame, draw_seed, priced = draft
    frames = {}
    samples = []
    for idx, pos, prior, delta, weights in priced:
        card = frame.loc[idx]
        text = ability_text(card["oracle_text"])
        mv, pips = mana(card["mana_cost"])
        r = {
            "seed": seed,
            "color": audit.color(pips),
            "mv": mv,
            "rarity": card["rarity_name"],
            "default": audit.starting(card),
        }
        for policy, likelihood in likelihoods(idx, text, r, weights).items():
            if policy not in frames:
                frames[policy] = frame.copy()
            pair = sample_body(prior, likelihood, draw_seed, pos)
            r[policy] = pair or r["default"]
            if pair:
                p, t = pair[0] - delta, pair[1] - delta
                frames[policy].loc[idx, ["power", "toughness", "stats"]] = [p, t, p + t]
            elif policy == "baseline":
                r["fallback"] = True
        samples.append(r)
    for name, made in frames.items():
        check = validate_generated_set(made, require_synthesis=True)
        if not check.is_valid:
            raise ValueError((seed, name, check.errors))
    return samples


def summarize_sets(drafts, choices):
    from scripts.audit_activation_prices import is_activation

    real = [
        dict(r, color=audit.color(r["pips"]))
        for r in audit.training_rows()
        if r["year"] >= audit.YEAR
    ]
    samples = [r for draft in drafts for r in paired(draft, choices)]
    methods = ("baseline", "default", "pooled", "payment", "common", "combined")
    activations = [r for r in samples if is_activation(r)]
    return {
        "seeds": [d[0] for d in drafts],
        "fallback": sum(bool(r.get("fallback")) for r in samples),
        "all": audit.compare(real, samples, methods=methods),
        "tv_change_90": audit.uncertainty(real, samples, methods=methods),
        "activated_slots": len(activations),
        "changed_bodies": {
            k: sum(r[k] != r["baseline"] for r in samples) for k in methods[1:]
        },
        "batches": {
            str(a): audit.compare(
                real, [r for r in samples if a <= r["seed"] < a + 10], methods=methods
            )
            for a in SEEDS[::10]
        },
    }
