"""Rebuild the ability domain review figures from the committed audit."""

import argparse
import json
from pathlib import Path

from scripts.ability_review_figures import REFERENCE
from scripts.draw_figures import INK, MUTED, NEW, OLD, TRACK, canvas

ROOT = Path(__file__).resolve().parents[1]
PLACES = ("growth", "bodies", "removal", "mana", "cards", "life")
DELIVERIES = [
    ("entry", "On entry", "o", NEW),
    ("trigger", "Other trigger", "D", REFERENCE),
    ("activation", "Activated", "s", OLD),
    ("mechanic", "Named mechanic", "^", INK),
]
STEPS = [
    ("named", "One price for any mechanic", "vs. free"),
    ("relation", "Price by tie to the effect", "vs. one price"),
    ("domain", "Price by domain", "vs. one price"),
    ("mechanic", "Add the mechanic's own price", "vs. domain"),
    ("cost", "Add the printed keyword cost", "vs. mechanic"),
]


def deliveries(source):
    table = source["implementations"]["domains"]
    total = sum(
        table[p][d]["designs"] for p in PLACES for d, *_ in DELIVERIES if d in table[p]
    )
    fig, ax, text = canvas(
        "01    /    IMPLEMENTATIONS",
        "The same domain costs more on entry than by activation",
        f"{total:,} creatures with one additional ability, 2010–June 2025    ·    "
        "Mean mana beyond body and keywords",
    )

    def x(value):
        return 22 + value * 52

    for tick in (0, 0.5, 1.0):
        ax.plot([x(tick)] * 2, [14, 66], color=MUTED if tick == 0 else TRACK, lw=1)
        text(x(tick), 69, f"+{tick:.1f}" if tick else "0", 10, MUTED, align="center")
    for i, place in enumerate(PLACES):
        y = 61 - 8.6 * i
        text(4, y, place.capitalize(), 11, INK, True)
        found = [
            (table[place][d], marker, color)
            for d, _, marker, color in DELIVERIES
            if d in table[place]
        ]
        values = [cell["mean"] for cell, _, _ in found]
        ax.plot([x(min(values)), x(max(values))], [y, y], color=TRACK, lw=2, zorder=1)
        for cell, marker, color in found:
            ax.scatter(
                x(cell["mean"]),
                y,
                s=64,
                marker=marker,
                color=color,
                ec="white",
                zorder=3,
            )
        entry = table[place]["entry"]
        text(96, y, f"{entry['mean']:+.2f}", 11, INK, True, "right")
    text(96, 69, "On entry", 10, MUTED, align="right")
    for at, (_, name, marker, color) in zip((4, 22, 45, 64), DELIVERIES, strict=True):
        ax.scatter(at + 0.8, 6, s=50, marker=marker, color=color)
        text(at + 2.6, 6, name, 10, MUTED)
    return fig


def prices(source):
    report = source["price"]["difference"]
    fig, ax, text = canvas(
        "02    /    MECHANIC PRICES",
        "Domains help once a mechanic has history",
        f"{report['all']['designs']} creatures with a named mechanic in "
        f"{report['all']['sets']} sets    ·    Change in squared error within sets    ·    "
        "Lower is better",
    )
    for k, (group, heading) in enumerate(
        [("new", "Mechanic new that period"), ("seen", "Mechanic seen before")]
    ):
        left = 38 + 30 * k

        def x(value, left=left):
            return left + (value + 0.2) * 70

        text(left, 67, f"{heading}  ({report[group]['designs']})", 11, bold=True)
        for tick in (-0.2, -0.1, 0):
            ax.plot([x(tick)] * 2, [15, 59], color=MUTED if tick == 0 else TRACK, lw=1)
            text(x(tick), 62, f"{tick:.1f}", 10, MUTED, align="center")
        for i, (fit, name, base) in enumerate(STEPS):
            y = 54 - 8.4 * i
            if not k:
                text(4, y + 1.6, name, 11)
                text(4, y - 2.2, base, 9, MUTED)
            diff, low, high = report[group][fit]["vs_base"]
            ax.plot([x(low), x(high)], [y, y], color=NEW, lw=2)
            ax.scatter(x(diff), y, s=40, color=NEW, zorder=3)
            text(x(0) + 6.5, y, f"{diff:+.3f}", 10, INK, True)
    text(
        4,
        7,
        "90% intervals from 2,000 reweightings of whole printed sets"
        "    ·    Level set by each set's creatures without a named mechanic",
        10,
        MUTED,
    )
    return fig


def figures(out):
    out.mkdir(parents=True, exist_ok=True)
    source = json.loads((ROOT / "data/ability_domains_v1.json").read_bytes())
    for name, draw in [("deliveries", deliveries), ("prices", prices)]:
        draw(source).savefig(out / f"domain-{name}.png")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "docs/distributions")
    figures(parser.parse_args().out)
