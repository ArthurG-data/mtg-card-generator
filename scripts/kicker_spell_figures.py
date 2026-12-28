"""Rebuild the kicker spell price figures from the committed audit."""

import argparse
import json
from pathlib import Path

from scripts.ability_review_figures import REFERENCE
from scripts.draw_figures import INK, MUTED, NEW, OLD, TRACK, canvas

ROOT = Path(__file__).resolve().parents[1]
ROWS = [
    ("creature", "Creature model's price of the entry effect", OLD, "s"),
    ("effects", "Spell price from the effects the reader finds", REFERENCE, "D"),
    ("nearest", "Spell price from the ten nearest spells", REFERENCE, "D"),
    ("words", "Spell price from words and word pairs", NEW, "o"),
    ("exact first", "Exact spell where one exists, words elsewhere", INK, "^"),
    ("hand", "Hand rule of the merged replay", OLD, "s"),
]
RULES = [
    ("printed", "Printed effect kicks"),
    ("hand", "Generated, hand rule"),
    ("spell", "Generated, spell price"),
]


def forecasts(source):
    scored = source["scored"]
    chosen = source["selection"]
    fig, ax, text = canvas(
        "01    /    KICKER COST FORECAST",
        "A spell price beats one cost for every kicker",
        f"Squared error minus one cost's, {scored['designs']} effect kicks"
        "    ·    90% intervals by printed set",
    )

    def x(value):
        return 58 + value * 7

    for tick in (-1, 0, 1, 2, 3, 4):
        ax.plot([x(tick)] * 2, [17, 67], color=MUTED if tick == 0 else TRACK, lw=1)
        text(x(tick), 70, f"{tick:+d}" if tick else "0", 10, MUTED, align="center")
    text(96, 70, "Error", 10, MUTED, align="right")
    for i, (name, label, color, marker) in enumerate(ROWS):
        at = 62 - 8.2 * i
        mean, low, high = scored["vs_one"][name]
        text(4, at + 1.7, label, 11, INK, True)
        note = "Chosen on printed spells" if name == chosen["chosen"] else ""
        text(4, at - 2.3, note, 9, MUTED)
        ax.plot([x(low), x(high)], [at, at], color=color, lw=2)
        ax.scatter(x(mean), at, s=50, marker=marker, color=color, zorder=3)
        text(96, at, f"{scored['squared_error'][name]:.2f}", 10, INK, True, "right")
    error = chosen["squared_error"]
    text(
        4,
        11,
        f"One cost for every kicker has squared error {scored['squared_error']['one']:.2f}"
        " on these designs.",
        10,
        MUTED,
    )
    text(
        4,
        5,
        f"On {chosen['spells']:,} printed spells the word price has squared error "
        f"{error['words']:.2f} against {error['mean']:.2f} for the mean of earlier spells.",
        10,
        MUTED,
    )
    return fig


def spread(source):
    scored = [r for r in source["designs"] if r["scored"]]
    name = source["selection"]["chosen"]
    replay = source["replay"]
    fig, ax, text = canvas(
        "02    /    SPREAD",
        "The spell price never reaches one mana",
        f"{len(scored)} effect kicks from 2018 to 2024, priced as spells from earlier years"
        "    ·    Mana",
    )

    def x(value):
        return 12 + value * 9.6

    def y(value):
        return 16 + value * 9.4

    for tick in range(6):
        ax.plot([x(0), x(5.2)], [y(tick)] * 2, color=TRACK, lw=1)
        text(9.5, y(tick), str(tick), 10, MUTED, align="right")
        ax.plot([x(tick)] * 2, [y(0), y(5.4)], color=TRACK, lw=1)
        text(x(tick), 11, str(tick), 10, MUTED, align="center")
    ax.plot([x(0), x(5.2)], [y(0), y(5.2)], color=MUTED, lw=1, ls=(0, (4, 3)))
    text(x(0.15), y(5.05), "Cost equals price", 9, MUTED)
    text(x(2.6), 5.5, "Spell price of the kicked effect", 10, MUTED, align="center")
    text(4, 70, "Printed kicker cost", 10, MUTED)
    seen = {}
    for r in scored:
        # Spread designs that share a cost so that each one stays visible.
        key = (r["cost"], round(r["forecast"][name], 1))
        seen[key] = seen.get(key, -1) + 1
        ax.scatter(
            x(r["forecast"][name]),
            y(r["cost"]) + 1.3 * seen[key],
            s=44,
            marker="o",
            color=NEW,
            ec="white",
            lw=0.6,
            zorder=3,
        )
    text(68, 62, "Share of kicks at each cost", 11, INK, True)
    for cost in range(1, 6):
        text(67 + 5.6 * cost, 55.5, str(cost), 10, MUTED, align="right")
    for i, (rule, label) in enumerate(RULES):
        top = 48 - 13 * i
        shares = replay["costs"][rule]
        total = sum(shares.values())
        text(68, top, f"{label} ({total})", 10, INK, True)
        for cost in range(1, 6):
            share = shares.get(str(cost), 0) / total
            text(
                67 + 5.6 * cost,
                top - 4.5,
                f"{share:.0%}" if share else "–",
                10,
                INK if share else MUTED,
                align="right",
            )
    return fig


def figures(out):
    out.mkdir(parents=True, exist_ok=True)
    source = json.loads((ROOT / "data/kicker_spell_price_v1.json").read_bytes())
    made = []
    for name, draw in [("forecasts", forecasts), ("spread", spread)]:
        made.append(out / f"kicker-spell-{name}.png")
        draw(source).savefig(made[-1])
    return made


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "docs/distributions")
    figures(parser.parse_args().out)
