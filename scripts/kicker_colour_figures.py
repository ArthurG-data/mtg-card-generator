"""Rebuild the kicker cost colour figures from the committed audit."""

import argparse
import json
from pathlib import Path

from scripts.ability_review_figures import REFERENCE
from scripts.draw_figures import INK, MUTED, NEW, OLD, TRACK, canvas

ROOT = Path(__file__).resolve().parents[1]
GROUPS = {"in colour": (NEW, "o"), "second colour": (REFERENCE, "D")}
ROWS = [
    ("hand", "Hand rule of the merged replay", OLD, "s"),
    ("words", "Word spell price", OLD, "s"),
    ("by colour", "One cost for each way of paying", REFERENCE, "D"),
    ("discount", "Word price with a second-colour discount", NEW, "o"),
    ("shifted", "Word price, both ways of paying shifted", REFERENCE, "D"),
    ("lookup", "Spell lookup first, word price elsewhere", INK, "^"),
]


def signed(value):
    return f"{value:+.2f}".replace("-", "−")


def gaps(source):
    colour = source["colour"]
    rows = colour["by_set"]
    fig, ax, text = canvas(
        "01    /    COST COLOUR",
        "A kick in a second colour costs about a mana less",
        f"Printed cost minus word spell price, {len(source['designs'])} effect kicks"
        "    ·    Mana",
    )

    def x(value):
        return 62 + value * 9.5

    for tick in (-3, -2, -1, 0, 1, 2):
        ax.plot([x(tick)] * 2, [19, 68], color=MUTED if tick == 0 else TRACK, lw=1)
        text(x(tick), 71, signed(tick)[:2] if tick else "0", 10, MUTED, align="center")
    text(96, 71, "Mean", 10, MUTED, align="right")
    for i, row in enumerate(rows):
        at = 64.5 - 6.1 * i
        color, marker = GROUPS[row["paid"]]
        text(4, at, f"{row['set']} {row['year']}", 11, INK, True)
        kicks = "kick" if row["designs"] == 1 else "kicks"
        text(16, at, f"{row['designs']} {kicks}, {row['paid']}", 10, MUTED)
        found = sorted(
            r["cost"] - r["forecast"]["words"]
            for r in source["designs"]
            if r["set"] == row["set"]
        )
        ax.scatter(
            [x(v) for v in found],
            [at] * len(found),
            s=38,
            marker=marker,
            color=color,
            ec="white",
            lw=0.6,
            alpha=0.85,
            zorder=3,
        )
        mean = row["cost_minus_price"]
        ax.plot([x(mean)] * 2, [at - 2.2, at + 2.2], color=INK, lw=2, zorder=4)
        text(96, at, signed(mean), 10, INK, True, "right")
    for i, name in enumerate(GROUPS):
        found = colour["all"][name]
        mean, low, high = found["cost_minus_price"]
        text(
            4,
            11 - 6 * i,
            f"{name.capitalize()}: {signed(mean)} mana ({signed(low)} to {signed(high)})"
            f" over {found['designs']} kicks in {found['sets']} sets.",
            10,
            MUTED,
        )
    return fig


def forecasts(source):
    scored = source["scored"]
    fig, ax, text = canvas(
        "02    /    KICKER COST FORECAST",
        "The cost's colour and the effect both set the cost",
        f"Squared error minus one cost's, {scored['designs']} effect kicks"
        "    ·    90% intervals by printed set",
    )

    def x(value):
        return 76 + value * 9

    for tick in (-1.5, -1, -0.5, 0, 0.5, 1):
        ax.plot([x(tick)] * 2, [17, 67], color=MUTED if tick == 0 else TRACK, lw=1)
        text(x(tick), 70, signed(tick)[:4] if tick else "0", 10, MUTED, align="center")
    text(96, 70, "Error", 10, MUTED, align="right")
    [discount] = source["discounts"]
    notes = {
        "discount": f"{signed(discount['mana'])} mana, from {discount['earlier_kicks']}"
        " earlier second-colour kicks",
        "by colour": "Knows the colour, not the effect",
    }
    for i, (name, label, color, marker) in enumerate(ROWS):
        at = 63 - 8.6 * i
        mean, low, high = scored["vs_one"][name]
        text(4, at + 1.9, label, 11, INK, True)
        text(4, at - 1.9, notes.get(name, ""), 9, MUTED)
        ax.plot([x(low), x(high)], [at, at], color=color, lw=2)
        ax.scatter(x(mean), at, s=50, marker=marker, color=color, zorder=3)
        text(96, at, f"{scored['squared_error'][name]:.2f}", 10, INK, True, "right")
    text(
        4,
        11,
        f"One cost for every kicker has squared error {scored['squared_error']['one']:.2f}"
        " on these designs.",
        10,
        MUTED,
    )
    error = {k: v["squared_error"] for k, v in scored["groups"].items()}
    text(
        4,
        5,
        f"Word price: {error['in colour']['words']:.2f} on kicks in colour. In a second"
        f" colour {error['second colour']['words']:.2f}, and"
        f" {error['second colour']['discount']:.2f} with the discount.",
        10,
        MUTED,
    )
    return fig


def figures(out):
    out.mkdir(parents=True, exist_ok=True)
    source = json.loads((ROOT / "data/kicker_cost_colour_v1.json").read_bytes())
    made = []
    for name, draw in [("gap", gaps), ("forecasts", forecasts)]:
        made.append(out / f"kicker-colour-{name}.png")
        draw(source).savefig(made[-1])
    return made


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "docs/distributions")
    figures(parser.parse_args().out)
