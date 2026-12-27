"""Opt-in. Rebuild creature bodies from one P+T budget after the cards are written.

The generator first picks each card's cost, abilities and rules text. This step
prices what the card says and spends the rest of its budget on the body. It uses
its own random numbers, so every other part of the set stays the same.
"""

import json
from collections import Counter
from math import isfinite
from pathlib import Path
from random import Random

import pandas as pd

from models.budget_curve import RARITIES, vanillas
from models.budget_target import bodies, simple_creatures
from models.creature_size import (
    CURRENT,
    Sizes,
    forecast,
    read_text,
    text_price,
    whole_points,
)
from models.joint_affordability import settle
from models.rules_budget import RuleSizes, load_rules
from models.vanilla_budget import mana
from utils.constants import COMBAT_ABILITIES_REQUIRE_POWER

DATA = Path(__file__).resolve().parents[1] / "data"
YEAR = 2026
ATTEMPTS = 20
# A mana value needs this many printed creatures. Beyond them it is a guess.
MIN_CARDS = 20


def choose(odds, rng):
    return rng.choices(list(odds), weights=odds.values())[0]


class BudgetBuilder:
    """Year-aware budgets for common and uncommon creatures.

    A premium adds P+T to a common budget. Without one, a rare or mythic creature
    keeps the body from the existing model, because its budget has no evidence.
    """

    def __init__(self, year=YEAR, premiums=None, setting=CURRENT):
        self.premiums = dict(premiums or {})
        for rarity, bonus in self.premiums.items():
            if rarity not in ("rare", "mythic"):
                raise ValueError(f"A premium applies to rare or mythic, not {rarity}")
            if not (isfinite(bonus) and bonus >= 0):
                raise ValueError("Use a finite, nonnegative P+T premium")
        data = json.loads((DATA / "creature_size_v1.json").read_bytes())
        designs = json.loads((DATA / "vanilla_budget_v1.json").read_bytes())
        if data["source"] != designs["source"]:
            raise ValueError("Creatures and designs come from different catalogues")
        self.year = year
        creatures = [dict(zip(data["fields"], r, strict=True)) for r in data["rows"]]
        if setting.get("version", 1) == 4:
            self.sizes = RuleSizes(load_rules(data, creatures), setting)
        else:
            self.sizes = Sizes(creatures, setting)
        self.plain = vanillas(designs)
        self.shapes = simple_creatures(self.sizes, year)
        self.budgets = {}
        self.printed = Counter(
            r["mv"] for r in self.sizes.creatures if r["year"] < year
        )
        self.coef = self.sizes.fit(year, setting["half_life"], setting["shrink"])

    def _budget(self, slot):
        key = slot["mv"], slot["pips"], slot["rarity"]
        if key not in self.budgets:
            self.budgets[key] = forecast(
                self.sizes, self.plain, slot, self.year, self.sizes.setting
            )
        return self.budgets[key]

    def build(self, card, seed):
        """Return a new body with its ledger, or the reason for keeping the old one."""
        price = mana(card["mana_cost"] if isinstance(card["mana_cost"], str) else "")
        if not price or not price[0]:
            return {"status": "unsupported_cost"}
        rarity = card["rarity_name"]
        if rarity not in RARITIES and rarity not in self.premiums:
            return {"status": "no_budget"}
        if self.printed[price[0]] < MIN_CARDS:
            return {"status": "too_few_printed"}
        slot = {
            "mv": price[0],
            "pips": price[1],
            "rarity": rarity if rarity in RARITIES else "common",
            "family": "expansion",
            "frame": "Creature",
        }
        return self._build_slot(card, seed, slot)

    def _build_slot(self, card, seed, slot):
        return self._spend(card, slot, Random(seed))

    def _spend(self, card, slot, rng, *, funded=None, min_power=0):
        """When given an allowance, try only that draw. Keep ordinary retries otherwise."""
        rarity = card["rarity_name"]
        text = card["oracle_text"] if isinstance(card["oracle_text"], str) else ""
        details = {}
        if isinstance(self.sizes, RuleSizes):
            abilities, prices, details["rules"] = self.sizes.price_rules(
                slot, self.year, text
            )
            words = details["rules"]["other_words"]
        else:
            abilities, words = read_text(
                text, mixed=self.sizes.setting.get("version", 1) >= 3
            )
            prices = text_price(self.coef, slot, self.year, abilities, words)
        feature = "+".join(abilities) or "vanilla"
        budget = self._budget(slot)
        needs_power = COMBAT_ABILITIES_REQUIRE_POWER & set(card["abilities"])
        limit = ATTEMPTS if funded is None else 1
        for attempt in range(1, limit + 1):
            allowance = (
                choose(budget["probabilities"], rng) if funded is None else funded
            )
            paid = {k: choose(whole_points(v), rng) for k, v in prices.items()}
            terms = {
                "bonus": self.premiums.get(rarity, 0),
                "draw": rng.random(),
                "text": paid.get("rules_text", 0),
            }
            cost = paid.get("abilities", 0)
            total = settle(allowance, feature, cost, (0, 0), **terms)["remainder"]
            options = bodies(
                self.shapes,
                feature,
                slot["pips"],
                total,
                min_power=max(min_power, int(bool(needs_power))),
            )
            if options:
                source, body, _ = rng.choices(
                    options, weights=[w for *_, w in options]
                )[0]
                return {
                    **details,
                    "status": "built",
                    "year": self.year,
                    "abilities": abilities,
                    "other_words": words,
                    "budget_mean": budget["mean"],
                    "prices": prices,
                    "attempts": attempt,
                    "body": list(body),
                    "shape_source": source,
                    "ledger": settle(allowance, feature, cost, body, **terms),
                }
        return {
            **details,
            "status": "cannot_pay",
            "prices": prices,
            "attempts": limit,
        }

    def apply(self, frame, seed, trace=False):
        """Give a new body to every creature that can be priced."""
        frame = frame.copy()
        reports = Counter()
        for pos, idx in enumerate(frame.index):
            card = frame.loc[idx]
            if pd.isna(card["power"]) or "Creature" not in card["type_line"]:
                continue
            result = self.build(card, f"{seed}:{pos}:body")
            reports[result["status"]] += 1
            if result["status"] == "built":
                if selection := result.get("selection"):
                    frame.at[idx, "oracle_text"] = selection["text"]
                    frame.at[idx, "abilities"] = selection["tags"]
                power, toughness = result["body"]
                frame.at[idx, "power"], frame.at[idx, "toughness"] = power, toughness
                frame.at[idx, "stats"] = power + toughness
                ledger = result["ledger"]
                frame.at[idx, "kit_stat_cost"] = float(
                    sum(ledger["ability_costs"].values())
                    - sum(ledger["drawback_credits"].values())
                )
                if trace:
                    frame.at[idx, "_stat_trace"] = result
            elif trace and card["_stat_trace"] is not None:
                frame.at[idx, "_stat_trace"] = {
                    **card["_stat_trace"],
                    "kept_because": result["status"],
                    **(
                        {"declined_selection": result["selection"]}
                        if "selection" in result
                        else {}
                    ),
                }
        frame.attrs["creature_budget"] = dict(reports)
        return frame
