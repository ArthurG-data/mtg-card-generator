"""Choose a viable starting body after the generator has fixed cost and rules."""

from collections import Counter
from random import Random

import pandas as pd

from generation.budget_builder import MIN_CARDS, YEAR
from models.budget_curve import RARITIES
from models.color_bodies import BodyAvailability, body_weights, training_rows
from models.mana_layers import COLOR_POWER, POWER_CUTOFF, example
from models.starting_size import counters
from models.vanilla_budget import mana
from utils.constants import (
    COMBAT_ABILITIES_REQUIRE_POWER,
    COMBAT_KEYWORDS_REQUIRE_POWER,
)


class ColorBudget:
    """Generate bodies using a color prior and the full staged mana forecast."""

    def __init__(self, year=YEAR):
        self.year = year
        self.train = [r for r in training_rows() if r["year"] < year]
        self.availability = BodyAvailability(self.train, year)
        self.printed = Counter(r["mv"] for r in self.train)

    def _prepare(self, card):
        if card["rarity_name"] not in RARITIES:
            return "no_budget"
        cost = card["mana_cost"]
        price = mana(cost) if isinstance(cost, str) else None
        if not price or price[0] < 1:
            return "unsupported_cost"
        if self.printed[price[0]] < MIN_CARDS:
            return "too_few_printed"
        text = card["oracle_text"] if isinstance(card["oracle_text"], str) else ""
        types = card["type_line"].split(" — ")[0].split()
        delta = counters(text).at_entry
        # Give the catalogue reader a viable placeholder, even if the old body
        # would die to entry counters. Each candidate replaces it before pricing.
        placeholder = 1 + max(0, -delta)
        row = example(
            {"release": str(self.year), "family": "expansion"},
            {
                "code": "generated",
                "name": card["card_name"],
                "cost": cost,
                "mv": price[0],
                "rarity": card["rarity_name"],
                "power": placeholder,
                "toughness": placeholder,
                "kw": card["keywords"],
                "text": text,
                "front": [
                    t for t in types if t in {"Creature", "Artifact", "Enchantment"}
                ],
                "layout": "normal",
                "supers": [],
                "reprint": False,
            },
        )
        if row is None:
            return "unsupported_body"
        minimum = int(
            bool(
                COMBAT_KEYWORDS_REQUIRE_POWER.intersection(card["keywords"])
                or COMBAT_ABILITIES_REQUIRE_POWER.intersection(card["abilities"])
            )
        )
        prior = self.availability.probabilities(row["pips"], row["rarity"])
        legal = {
            pt: w for pt, w in prior.items() if pt[0] >= minimum and min(pt) >= delta
        }
        return row, legal, delta

    def apply(self, frame, seed, trace=False):
        frame = frame.copy()
        pending = []
        requests = []
        counts = Counter()

        def keep(idx, reason):
            counts[reason] += 1
            if trace and frame.at[idx, "_stat_trace"] is not None:
                frame.at[idx, "_stat_trace"] = {
                    **frame.at[idx, "_stat_trace"],
                    "kept_because": reason,
                }

        for pos, (idx, card) in enumerate(frame.iterrows()):
            if pd.isna(card["power"]) or "Creature" not in card["type_line"]:
                continue
            result = self._prepare(card)
            if isinstance(result, str):
                keep(idx, result)
                continue
            row, prior, delta = result
            pending.append((idx, pos, delta))
            requests.append((row, prior))

        for (idx, pos, delta), options in zip(
            pending, body_weights(self.train, requests), strict=True
        ):
            if not options:
                keep(idx, "no_supported_body")
                continue
            rng = Random(f"{seed}:{pos}:color-body")
            pt = rng.choices(
                list(options), weights=[o["probability"] for o in options.values()]
            )[0]
            p, t = pt[0] - delta, pt[1] - delta
            frame.at[idx, "power"] = p
            frame.at[idx, "toughness"] = t
            frame.at[idx, "stats"] = p + t
            counts["built"] += 1
            if trace:
                frame.at[idx, "_stat_trace"] = {
                    "model": COLOR_POWER,
                    "year": self.year,
                    "power_cutoff": POWER_CUTOFF,
                    "body": [p, t],
                    "starting_body": list(pt),
                    "entry_counters": delta,
                    "candidate_count": len(options),
                    **options[pt],
                }
        frame.attrs["creature_budget"] = dict(counts)
        return frame
