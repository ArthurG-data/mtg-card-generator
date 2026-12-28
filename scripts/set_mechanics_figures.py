"""Rebuild the set mechanic replay figures from the committed audit."""

import argparse
import json
from pathlib import Path

from scripts.ability_review_figures import REFERENCE
from scripts.draw_figures import INK, MUTED, NEW, OLD, TRACK, canvas

ROOT = Path(__file__).resolve().parents[1]
SERIES = [
    ("printed", "Printed", "D", REFERENCE),
    ("recent", "Count baseline", "s", OLD),
    ("vocabulary", "Set mechanics", "o", NEW),
]
RATES = [
    ("mechanic", "Named mechanic"),
    ("cycling", "Cycling"),
    ("tied", "Mechanic tied to a paragraph"),
    ("multiple_rules", "Two or more abilities"),
    ("entry", "Entry effect"),
    ("blank", "No rules text"),
]
DESIGNS = (
    "none",
    "cycling",
    "mobilize",
    "offspring",
    "kicker",
    "disguise",
    "plot and saddle",
    "exhaust, saddle and cycling",
)
BODIES = [
    ("disguise, apart", "Disguise", "stands apart, new"),
    ("mobilize, apart", "Mobilize", "stands apart, new"),
    ("plot, apart", "Plot", "stands apart, new"),
    ("offspring, apart", "Offspring", "stands apart, new"),
    ("kicker, tied", "Kicker", "tied, priced by earlier years"),
    ("cycling, apart", "Cycling", "stands apart, priced by earlier years"),
]


def rates(source):
    report = source["drafts"]
    variants = report["variants"]
    matched = report["matched"]
    fig, ax, text = canvas(
        "01    /    FRESH DRAFTS",
        "Set mechanics cut the cycling excess and add second abilities",
        f"{matched['generated']:,} creature slots in 40 generated sets against "
        f"{matched['printed']} printed designs    ·    Per 100 matched slots",
    )

    def x(value):
        return 34 + value * 0.95

    for tick in (0, 10, 20, 30, 40):
        ax.plot([x(tick)] * 2, [13, 67], color=MUTED if tick == 0 else TRACK, lw=1)
        text(x(tick), 70, str(tick), 10, MUTED, align="center")
    for at, (_, name, _, color) in zip((82, 89, 96), SERIES, strict=True):
        text(at, 70, name.split()[0], 9, color, True, "right")
    rows = [
        (
            label,
            [variants["recent"]["rates"][key]["printed"]]
            + [
                variants[m]["rates"][key]["generated"] for m in ("recent", "vocabulary")
            ],
        )
        for key, label in RATES
    ]
    rows.append(
        (
            "Repeated rules text",
            [report["printed_diversity"]["extra_percent"]]
            + [
                variants[m]["diversity"]["extra_percent"]
                for m in ("recent", "vocabulary")
            ],
        )
    )
    for i, (label, values) in enumerate(rows):
        y = 63 - 7.6 * i
        text(4, y, label, 11, INK, i == 0)
        ax.plot([x(min(values)), x(max(values))], [y, y], color=TRACK, lw=2, zorder=1)
        for value, at, (_, _, marker, color) in zip(
            values, (82, 89, 96), SERIES, strict=True
        ):
            ax.scatter(
                x(value), y, s=58, marker=marker, color=color, ec="white", zorder=3
            )
            text(at, y, f"{value:.1f}", 10, INK, color == NEW, "right")
    for at, (_, name, marker, color) in zip((4, 17, 37), SERIES, strict=True):
        ax.scatter(at + 0.8, 5, s=50, marker=marker, color=color)
        text(at + 2.6, 5, name, 10, MUTED)
    text(
        96,
        5,
        "Repeated text is per 100 rules texts within a set",
        10,
        MUTED,
        align="right",
    )
    return fig


def sets(source):
    report = source["drafts"]
    designs = report["designs"]
    assigned = sum(d["assigned"] for d in designs.values())
    missed = sum(d["unsupported"] for d in designs.values())
    fig, ax, text = canvas(
        "02    /    SET DESIGNS",
        "Tied and held mechanics reach few of the slots they are given",
        f"Eight hand-written set designs, five generated sets each    ·    "
        f"{missed} of {assigned} assigned slots had no paragraph to use",
    )

    def x(value):
        return 36 + value * 0.85

    for tick in (0, 10, 20, 30, 40, 50):
        ax.plot([x(tick)] * 2, [18, 67], color=MUTED if tick == 0 else TRACK, lw=1)
        text(x(tick), 70, f"{tick}%", 10, MUTED, align="center")
    for i, name in enumerate(DESIGNS):
        d = designs[name]
        y = 63 - 5.9 * i
        got = 100 * d["achieved"] / d["slots"]
        lost = 100 * d["unsupported"] / d["slots"]
        text(4, y, name.capitalize(), 11)
        ax.barh(y, x(got) - x(0), left=x(0), height=2.6, color=NEW, zorder=2)
        ax.barh(
            y,
            x(got + lost) - x(got),
            left=x(got),
            height=2.6,
            color=TRACK,
            ec=OLD,
            lw=0.8,
            hatch="////",
            zorder=2,
        )
        ax.plot(
            [x(d["requested_percent"])] * 2,
            [y - 2.2, y + 2.2],
            color=INK,
            lw=2,
            zorder=4,
        )
        text(
            96,
            y,
            f"{got:.0f}% of {d['requested_percent']:.0f}%",
            10,
            INK,
            True,
            "right",
        )
    y = 13.5
    text(4, y, "Printed sets, 2024–June 2025", 11, MUTED)
    ax.plot([x(0), x(58)], [y, y], color=TRACK, lw=2, zorder=1)
    for value in report["printed_mechanic_percent_by_set"].values():
        ax.scatter(x(value), y, s=50, marker="D", color=REFERENCE, ec="white", zorder=3)
    ax.barh(5, 2.4, left=4, height=2.4, color=NEW)
    text(7.4, 5, "Received the mechanic", 10, MUTED)
    ax.barh(5, 2.4, left=30, height=2.4, color=TRACK, ec=OLD, lw=0.8, hatch="////")
    text(33.4, 5, "Unsupported, left unchanged", 10, MUTED)
    ax.plot([59.5] * 2, [3, 7], color=INK, lw=2)
    text(61, 5, "Requested share", 10, MUTED)
    ax.scatter(78.8, 5, s=50, marker="D", color=REFERENCE)
    text(80.6, 5, "Printed set", 10, MUTED)
    return fig


def bodies(source):
    report = source["drafts"]
    change = report["body_change"]["by_mechanic"]
    fixed = report["body_change"]["by_price"]
    free = fixed["relation, tied"]["cards"] + fixed["relation, held"]["cards"]
    tv = report["bodies"]
    low, high = report["body_tv_change_from_recent_90"]["vocabulary"]
    fig, ax, text = canvas(
        "03    /    BODY PRICE",
        "A new mechanic that stands apart costs half a point of body",
        "Mean change in power plus toughness for slots that received the mechanic    ·    "
        "90% intervals by seed",
    )

    def x(value):
        return 78 + value * 34

    for tick in (-1.0, -0.5, 0):
        ax.plot([x(tick)] * 2, [22, 67], color=MUTED if tick == 0 else TRACK, lw=1)
        text(x(tick), 70, f"{tick:+.1f}" if tick else "0", 10, MUTED, align="center")
    for i, (key, name, note) in enumerate(BODIES):
        cell = change[key]
        mean, lo, hi = cell["mean_change"]
        y = 62 - 7 * i
        known = key in ("cycling, apart", "kicker, tied")
        color = OLD if known else NEW
        text(4, y, name, 11, INK, True)
        text(17, y, f"{note}    ·    {cell['cards']} cards", 10, MUTED)
        ax.plot([x(lo), x(hi)], [y, y], color=color, lw=2)
        ax.scatter(
            x(mean), y, s=46, marker="s" if known else "o", color=color, zorder=3
        )
        text(96, y, f"{mean:+.2f}", 10, INK, True, "right")
    text(
        4,
        14,
        f"New and apart: charged {report['surcharge']:.2f} mana.    ·    The {free} new mechanics "
        "tied to or holding a paragraph keep the earlier price.",
        10,
        MUTED,
    )
    text(
        4,
        7,
        f"Distance to printed bodies: {tv['recent']['tv']:.3f} for the count baseline, "
        f"{tv['vocabulary']['tv']:.3f} with set mechanics "
        f"(90% interval for the change {low:+.3f} to {high:+.3f})",
        10,
        MUTED,
    )
    return fig


def figures(out):
    out.mkdir(parents=True, exist_ok=True)
    source = json.loads((ROOT / "data/set_mechanics_v1.json").read_bytes())
    made = []
    for name, draw in [("rates", rates), ("sets", sets), ("bodies", bodies)]:
        made.append(out / f"set-mechanics-{name}.png")
        draw(source).savefig(made[-1])
    return made


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "docs/distributions")
    figures(parser.parse_args().out)
