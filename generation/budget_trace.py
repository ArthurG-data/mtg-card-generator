"""Observe the existing creature stat model and subsequent slot replacements."""

from collections import Counter
from math import floor, isclose

import pandas as pd

from models.joint_affordability import reconcile as reconcile_ledger
from models.mechanics import draw_lines


def reconcile(trace, body):
    """Check model arithmetic, including the split's possible minimum-power fix."""
    kit = trace["kit_cost"]
    terms = sum(t["cost"] or 0 for t in trace["terms"])
    raw = trace["expected"] - kit
    rounded = floor(raw + trace["draw"])
    limit = trace["limit"]
    delta = max(-limit, min(limit, rounded))
    lo, hi = trace["bounds"]
    adjusted = max(lo, min(hi, trace["base"] + delta))
    if not (
        trace["baseline"] + trace["sample_delta"] == trace["base"]
        and isclose(terms, kit, abs_tol=0.000501)
        and isclose(raw, trace["raw_delta"])
        and rounded == trace["rounded_delta"]
        and delta == trace["limited_delta"]
        and adjusted == trace["adjusted"]
        and adjusted + trace["split_delta"] == body
    ):
        raise ValueError("Creature stat trace does not reconcile")


def snapshot(row):
    trace = row["_stat_trace"] if pd.notna(row.get("kit_stat_cost")) else None
    p, t = (None if pd.isna(row[k]) else int(row[k]) for k in ("power", "toughness"))
    if trace is not None and "ledger" in trace:
        reconcile_ledger(trace["ledger"])
        if selection := trace.get("selection"):
            from models.starting_size import counters

            start = counters(row["oracle_text"])
            ledger = trace["ledger"]
            if (
                selection["text"] != row["oracle_text"]
                or selection["tags"] != list(row["abilities"])
                or selection["printed_body"] != [p, t]
                or selection["effective_body"] != [ledger["power"], ledger["toughness"]]
                or selection["entry_counters"] != start.at_entry
                or start.on_entry(p, t) != (ledger["power"], ledger["toughness"])
                or selection["allowance"] != ledger["starting_allowance"]
            ):
                raise ValueError(
                    "Selected effect disagrees with the funded starting body"
                )
        if trace["body"] != [p, t] or trace["ledger"]["remainder"]:
            raise ValueError("Budget ledger disagrees with the printed body")
    elif trace is not None and "starting_body" in trace:
        from models.starting_size import counters

        state = counters(row["oracle_text"])
        if (
            trace["body"] != [p, t]
            or trace["entry_counters"] != state.at_entry
            or state.on_entry(p, t) != tuple(trace["starting_body"])
            or not isclose(
                trace["availability"] * trace["mana_probability"],
                trace["probability"] * trace["normalizer"],
            )
            or not all(
                0 < trace[k] <= 1
                for k in ("availability", "mana_probability", "probability")
            )
        ):
            raise ValueError("Color budget disagrees with the selected body")
    elif trace is not None:
        if not isclose(trace["kit_cost"], row["kit_stat_cost"]):
            raise ValueError("Stat trace disagrees with the selected feature cost")
        reconcile(trace, p + t)
    return {
        "name": row["card_name"],
        "type": row["type_line"],
        "mana": row["mana_cost"],
        "rarity": row["rarity_name"],
        "loyalty": None if pd.isna(row.get("loyalty")) else int(row["loyalty"]),
        "power": p,
        "toughness": t,
        "rules": row["oracle_text"],
        "draw_lines": list(
            draw_lines(
                row["oracle_text"], spell=row["primary_type"] in {"Instant", "Sorcery"}
            )
        ),
        "authored": bool(row.get("reserved", False)),
        "stat_model": trace,
    }


class BudgetTrace:
    """Keep earlier draws separate from the design occupying the final slot."""

    def __init__(self):
        self.history = {}
        self.changes = Counter()

    def capture(self, stage, frame):
        if not frame.index.is_unique or (
            self.history and set(frame.index) != self.history.keys()
        ):
            raise ValueError("Slot IDs changed during generation")
        self.changes[stage] = 0
        for idx, row in zip(frame.index, frame.to_dict("records"), strict=True):
            history = self.history.setdefault(idx, [])
            state = snapshot(row)
            if not history or history[-1]["design"] != state:
                history.append({"stage": stage, "design": state})
                self.changes[stage] += 1

    def finish(self, frame, settings):
        self.capture("final", frame)
        cards = []
        for pos, idx in enumerate(frame.index, 1):
            history = self.history[idx]
            final = history[-1]["design"]
            number = (
                frame.at[idx, "collector_number"]
                if "collector_number" in frame
                else f"{pos:03}"
            )
            stat = final["stat_model"]
            ledger = (stat or {}).get("ledger")
            budget = dict.fromkeys(("available_budget", "spent", "remaining"))
            if ledger:
                # Rounding is settled before anything is bought.
                available = (
                    ledger["starting_allowance"]
                    + ledger["designer_bonus"]
                    - ledger["rounding"]
                    + sum(ledger["drawback_credits"].values())
                )
                budget = {
                    "available_budget": available,
                    "spent": available - ledger["remainder"],
                    "remaining": ledger["remainder"],
                }
            cards.append(
                {
                    "slot": int(idx),
                    "collector_number": number,
                    "name": final["name"],
                    "history": history,
                    "coverage": "whole_card"
                    if ledger
                    else "creature_stats_only"
                    if stat
                    else "unpriced",
                    **budget,
                }
            )
        return {
            "schema": 1,
            "settings": settings,
            "changes": dict(self.changes),
            "cards": cards,
        }
