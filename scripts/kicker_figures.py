"""Rebuild the kicker price figures from the committed audit."""

import argparse
import json
from pathlib import Path

from scripts.ability_review_figures import REFERENCE
from scripts.draw_figures import INK, MUTED, NEW, OLD, TRACK, canvas

ROOT = Path(__file__).resolve().parents[1]
KINDS = [
    ("body", "Kick grows the body", "o", NEW),
    ("effect", "Kick adds an entry effect", "D", REFERENCE),
]


def costs(source):
    scored = [r for r in source["designs"] if r["scored"]]
    report = source["cost"]
    fig, ax, text = canvas(
        "01    /    KICKER COST",
        "Body kicks are priced fairly. Effect kicks cost more.",
        f"{len(scored)} kicker creatures from 2018 to 2024, priced by fits on earlier years"
        "    ·    Mana",
    )

    def x(value):
        return 12 + value * 11.5

    def y(value):
        return 16 + value * 9.4

    for tick in range(6):
        ax.plot([x(0), x(4.6)], [y(tick)] * 2, color=TRACK, lw=1)
        text(9.5, y(tick), str(tick), 10, MUTED, align="right")
    for tick in range(5):
        ax.plot([x(tick)] * 2, [y(0), y(5.4)], color=TRACK, lw=1)
        text(x(tick), 11, str(tick), 10, MUTED, align="center")
    ax.plot([x(0), x(4.6)], [y(0), y(4.6)], color=MUTED, lw=1, ls=(0, (4, 3)))
    text(x(4.6), y(5.05), "Cost equals price", 9, MUTED, align="right")
    text(
        x(2.3),
        5.5,
        "Price of the kicked effect under the fixed model",
        10,
        MUTED,
        align="center",
    )
    text(4, 70, "Printed kicker cost", 10, MUTED)
    seen = {}
    for r in scored:
        _, _, marker, color = next(k for k in KINDS if k[0] == r["kind"])
        # Spread designs that share a cost so that each one stays visible.
        key = (r["cost"], round(r["effect_price"], 1))
        seen[key] = seen.get(key, -1) + 1
        ax.scatter(
            x(r["effect_price"]),
            y(r["cost"]) + 1.3 * seen[key],
            s=44,
            marker=marker,
            color=color,
            ec="white",
            lw=0.6,
            zorder=3,
        )
    for i, (kind, name, marker, color) in enumerate(KINDS):
        cell = report[kind]
        top = 60 - 23 * i
        ax.scatter(72.8, top, s=50, marker=marker, color=color)
        text(74.6, top, name, 11, INK, True)
        text(72, top - 5.5, f"{cell['designs']} designs", 10, MUTED)
        text(72, top - 10, f"Mean cost {cell['mean_cost']:.2f}", 10, MUTED)
        text(72, top - 14.5, f"Mean price {cell['mean_effect_price']:.2f}", 10, MUTED)
    return fig


def checks(source):
    found = source["checks"]
    spell = source["spells"]
    replay = source["replay"]
    fig, ax, text = canvas(
        "02    /    TWO CARDS",
        "The kick is priced like a spell, not like an entry effect",
        "Printed cost minus the fixed model's price, in mana    ·    "
        "90% intervals from reweighting printed sets",
    )

    def x(value):
        return 56 + value * 13

    for tick in (0, 1, 2):
        ax.plot([x(tick)] * 2, [25, 67], color=MUTED if tick == 0 else TRACK, lw=1)
        text(x(tick), 70, f"+{tick}" if tick else "0", 10, MUTED, align="center")
    rows = [
        (
            "Plain card at its mana cost",
            f"{found['all']['designs']} designs",
            found["all"]["plain"],
            OLD,
            "s",
        ),
        (
            "Kicked card, kick grows the body",
            f"{found['body']['designs']} designs",
            found["body"]["kicked"],
            NEW,
            "o",
        ),
        (
            "Kicked card, kick adds an entry effect",
            f"{found['effect']['designs']} designs",
            found["effect"]["kicked"],
            REFERENCE,
            "D",
        ),
        (
            "Kicker cost against the same spell",
            f"{spell['matched']} designs with a printed spell",
            spell["cost_minus_spell"],
            INK,
            "^",
        ),
    ]
    for i, (name, note, (mean, low, high), color, marker) in enumerate(rows):
        at = 61 - 10 * i
        text(4, at + 1.7, name, 11, INK, True)
        text(4, at - 2.3, note, 9, MUTED)
        ax.plot([x(low), x(high)], [at, at], color=color, lw=2)
        ax.scatter(x(mean), at, s=50, marker=marker, color=color, zorder=3)
        text(96, at, f"{mean:+.2f}", 10, INK, True, "right")
    body = replay["mean_power_plus_toughness"]
    mean, low, high = replay["plain_minus_whole"]
    text(
        4,
        15,
        f"{replay['cards']} generated kicker creatures: mean power plus toughness "
        f"{body['whole']:.2f} when the body pays for the whole text,",
        10,
        MUTED,
    )
    text(
        4,
        9,
        f"{body['plain']:.2f} when it pays for the plain card "
        f"({mean:+.2f}, 90% interval {low:+.2f} to {high:+.2f} by seed)",
        10,
        MUTED,
    )
    return fig


def figures(out):
    out.mkdir(parents=True, exist_ok=True)
    source = json.loads((ROOT / "data/kicker_price_v1.json").read_bytes())
    made = []
    for name, draw in [("costs", costs), ("checks", checks)]:
        made.append(out / f"kicker-{name}.png")
        draw(source).savefig(made[-1])
    return made


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "docs/distributions")
    figures(parser.parse_args().out)
