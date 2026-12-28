"""Rebuild the ability census figures from the committed audit."""

import argparse
import json
from pathlib import Path

from scripts.draw_figures import INK, MUTED, NEW, OLD, TRACK, canvas

ROOT = Path(__file__).resolve().parents[1]
SHAPE = [
    ("card: two or more abilities", "Two or more abilities"),
    ("card: no ability beside keywords", "No ability beside keywords"),
    ("timing: enters", "Triggers on entering"),
    ("timing: activated", "Activated ability"),
    ("timing: event", "Triggers on another event"),
    ("timing: static", "Static ability"),
    ("timing: attacks", "Triggers on attacking"),
    ("timing: each turn", "Triggers each turn"),
    ("mechanic: any", "Any named mechanic"),
    ("word: any", "Any ability word"),
]


def signed(value):
    return f"{value:+.1f}".replace("-", "−")


def rows(source, listed, title, label, subtitle, top):
    kinds = source["kinds"]
    matched = source["samples"]["matched"]
    fig, ax, text = canvas(label, title, subtitle)

    def x(value):
        return 42 + value * 42 / top

    step = top / 5
    for i in range(6):
        ax.plot([x(i * step)] * 2, [15, 69], color=TRACK, lw=1)
        text(x(i * step), 71.5, f"{i * step:g}", 10, MUTED, align="center")
    text(96, 71.5, "Gap", 10, MUTED, align="right")
    for i, (name, shown) in enumerate(listed):
        at = 66 - 5.3 * i
        found = kinds[name]
        text(4, at, shown, 11, INK, True)
        ax.plot(
            [x(found["printed"]), x(found["generated"])], [at, at], color=TRACK, lw=3
        )
        ax.scatter(x(found["printed"]), at, s=46, marker="s", color=OLD, zorder=3)
        ax.scatter(x(found["generated"]), at, s=50, marker="o", color=NEW, zorder=4)
        _, low, high = found["gap"]
        clear = low > 0 or high < 0
        text(
            96, at, signed(found["gap"][0]), 10, INK if clear else MUTED, clear, "right"
        )
    ax.scatter(5, 8.5, s=46, marker="s", color=OLD)
    text(7, 8.5, "Printed, 2024 to June 2025", 10, MUTED)
    ax.scatter(33, 8.5, s=50, marker="o", color=NEW)
    text(35, 8.5, "Generator defaults, seeds 521–560", 10, MUTED)
    text(
        4,
        3,
        f"{matched['generated']:,} generated creatures matched to {matched['printed']}"
        " printed ones by colour, mana value and rarity. Bold gaps exclude zero.",
        10,
        MUTED,
    )
    return fig


def shape(source):
    return rows(
        source,
        SHAPE,
        "Print spreads abilities over more timings",
        "01    /    HOW ABILITIES ARRIVE",
        "Common and uncommon creatures per 100 with each kind of rule",
        50,
    )


def effects(source):
    listed = source["common"]["effect"] + [
        k for k in source["generated_only"] if k.startswith("effect: ")
    ]
    return rows(
        source,
        [(k, k.partition(": ")[2].capitalize()) for k in listed],
        "Two of the four most common effects are never made",
        "02    /    WHAT ABILITIES DO",
        "Common and uncommon creatures per 100 with each effect",
        15,
    )


def figures(out):
    out.mkdir(parents=True, exist_ok=True)
    source = json.loads((ROOT / "data/ability_census_v1.json").read_bytes())
    made = []
    for name, draw in [("shape", shape), ("effects", effects)]:
        made.append(out / f"ability-census-{name}.png")
        draw(source).savefig(made[-1])
    return made


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "docs/distributions")
    figures(parser.parse_args().out)
