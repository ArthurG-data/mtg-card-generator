"""Rebuild the trigger mix figures from the committed audit."""

import argparse
import json
from pathlib import Path

from scripts.draw_figures import INK, MUTED, NEW, OLD, TRACK, canvas
from scripts.paragraph_bank_figures import changed

ROOT = Path(__file__).resolve().parents[1]
PAIR = ("bank", "mix")
ROLES = (
    ("static", "Static rule"),
    ("activated", "For a cost"),
    ("attacks", "On attacking"),
    ("dies", "On dying"),
    ("event", "On another event"),
    ("none", "Any other trigger"),
)
TOP = 50


def kinds(source):
    return changed(
        source,
        PAIR,
        "01    /    WHAT CREATURES WITHOUT A LISTED EFFECT DO",
        "Costs and static rules move to print, the boost does not",
        ("Before", "Drawn"),
        ("The generator's triggers, bank fills", "Roles and paragraphs from print", 66),
    )


def roles(source):
    made = source["written"]
    fig, ax, text = canvas(
        "02    /    THE PARAGRAPHS BESIDE THE ENTRY TRIGGER",
        "The draw follows earlier print, and print has moved",
        f"Share of {made['mix']['paragraphs']:,} paragraphs on the creatures the draw"
        " changed, by role",
    )

    def x(value):
        return 24 + value * 40 / TOP

    for i in range(6):
        ax.plot([x(i * TOP / 5)] * 2, [16, 69], color=TRACK, lw=1)
        text(x(i * TOP / 5), 71.5, f"{i * TOP / 5:g}%", 10, MUTED, align="center")
    columns = (72, 80, 88, 96)
    for column, shown in zip(columns, ("Earlier", "Print", "Before", "Drawn")):
        text(column, 71.5, shown, 10, MUTED, align="right")
    for i, (at, shown) in enumerate(ROLES):
        y = 65 - 8.6 * i
        found = [made[m][at] for m in ("earlier", "printed", "bank", "mix")]
        text(4, y, shown, 12, INK, True)
        ax.plot([x(min(found)), x(max(found))], [y, y], color=TRACK, lw=3)
        ax.scatter(
            x(found[0]),
            y,
            s=46,
            marker="s",
            facecolor="none",
            edgecolor=OLD,
            lw=1.4,
            zorder=3,
        )
        ax.scatter(x(found[1]), y, s=46, marker="s", color=OLD, zorder=4)
        ax.scatter(
            x(found[2]),
            y,
            s=44,
            marker="D",
            facecolor="none",
            edgecolor=MUTED,
            lw=1.4,
            zorder=5,
        )
        ax.scatter(x(found[3]), y, s=50, marker="o", color=NEW, zorder=6)
        for column, value in zip(columns, found, strict=True):
            text(column, y, f"{value:.0f}%", 10, INK, align="right")
    ax.scatter(5, 9, s=46, marker="s", facecolor="none", edgecolor=OLD, lw=1.4)
    text(7, 9, "Printed 2016 to 2023", 10, MUTED)
    ax.scatter(28, 9, s=46, marker="s", color=OLD)
    text(30, 9, "Printed 2024 to June 2025", 10, MUTED)
    ax.scatter(55, 9, s=44, marker="D", facecolor="none", edgecolor=MUTED, lw=1.4)
    text(57, 9, "Before", 10, MUTED)
    ax.scatter(67, 9, s=50, marker="o", color=NEW)
    text(69, 9, "Roles drawn from print", 10, MUTED)
    text(
        4,
        3.5,
        "Printed creatures without a listed effect. Any other trigger: a step of the"
        " turn, combat damage, blocking, or one the reader cannot time.",
        10,
        MUTED,
    )
    return fig


def figures(out):
    out.mkdir(parents=True, exist_ok=True)
    source = json.loads((ROOT / "data/trigger_mix_v1.json").read_bytes())
    made = []
    for name, draw in [("kinds", kinds), ("roles", roles)]:
        made.append(out / f"trigger-mix-{name}.png")
        draw(source).savefig(made[-1])
    return made


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "docs/distributions")
    figures(parser.parse_args().out)
