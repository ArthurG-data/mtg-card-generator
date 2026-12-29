"""Rebuild the paragraph bank figures from the committed audit."""

import argparse
import json
from pathlib import Path

from scripts.draw_figures import INK, MUTED, NEW, OLD, TRACK, canvas

ROOT = Path(__file__).resolve().parents[1]
OLD_NAME, NEW_NAME = "vocabulary", "bank"
# Creatures per 100 from which a change between the variants is drawn.
SHOWN = 1.0
TIMINGS = {
    "event": "Triggers on another event",
    "attacks": "Triggers on attacking",
    "static": "Static ability",
    "activated": "Activated ability",
    "dies": "Triggers on dying",
    "enters": "Triggers on entering",
}
KINDS = (
    ("activation", "For a cost"),
    ("other", "Static rule"),
    ("event", "On an event"),
)


def signed(value):
    return f"{value:+.1f}".replace("-", "−")


def label(name):
    family, _, rest = name.partition(": ")
    if family == "timing":
        return TIMINGS.get(rest, rest.capitalize())
    return rest.capitalize()


def clear(triple):
    _, low, high = triple
    return low > 0 or high < 0


def changed(source, pair, heading, title, columns, legend):
    """Print, the variant before and the variant after, for kinds that changed."""
    before, after = pair
    found = source["kinds"]
    matched = source["samples"]["matched"]
    listed = [k for k in source["listed"] if abs(found[k]["change"][0]) >= SHOWN]
    fig, ax, text = canvas(
        heading,
        title,
        "Common and uncommon creatures per 100 with each kind of rule",
    )
    top = 30

    def x(value):
        return 36 + value * 40 / top

    for i in range(6):
        ax.plot([x(i * top / 5)] * 2, [15, 69], color=TRACK, lw=1)
        text(x(i * top / 5), 71.5, f"{i * top / 5:g}", 10, MUTED, align="center")
    text(86, 71.5, columns[0], 10, MUTED, align="right")
    text(96, 71.5, columns[1], 10, MUTED, align="right")
    step = min(5.3, 51 / len(listed))
    for i, name in enumerate(listed):
        at = 66 - step * i
        v = found[name]
        text(4, at, label(name), 11, INK, True)
        low, high = sorted((v["printed"], v[before], v[after]))[::2]
        ax.plot([x(low), x(high)], [at, at], color=TRACK, lw=3)
        ax.scatter(x(v["printed"]), at, s=46, marker="s", color=OLD, zorder=3)
        ax.scatter(
            x(v[before]),
            at,
            s=44,
            marker="D",
            facecolor="none",
            edgecolor=MUTED,
            lw=1.4,
            zorder=4,
        )
        ax.scatter(x(v[after]), at, s=50, marker="o", color=NEW, zorder=5)
        for column, key in ((86, f"{before}_gap"), (96, f"{after}_gap")):
            bold = clear(v[key])
            text(
                column, at, signed(v[key][0]), 10, INK if bold else MUTED, bold, "right"
            )
    ax.scatter(5, 8.5, s=46, marker="s", color=OLD)
    text(7, 8.5, "Printed, 2024 to June 2025", 10, MUTED)
    ax.scatter(31, 8.5, s=44, marker="D", facecolor="none", edgecolor=MUTED, lw=1.4)
    text(33, 8.5, legend[0], 10, MUTED)
    ax.scatter(legend[2], 8.5, s=50, marker="o", color=NEW)
    text(legend[2] + 2, 8.5, legend[1], 10, MUTED)
    text(
        4,
        3,
        f"{matched['generated']:,} generated creatures matched to {matched['printed']}"
        " printed ones. Right: gap to print for each variant. Bold excludes zero.",
        10,
        MUTED,
    )
    return fig


def kinds(source):
    return changed(
        source,
        (OLD_NAME, NEW_NAME),
        "01    /    WHAT THE FILL PARAGRAPHS DO",
        "The boost returns to its printed rate",
        ("Fixed", "Drawn"),
        ("Fixed templates", "Paragraphs drawn from print", 48),
    )


def coverage(source):
    made = source["bank"]
    repeats = source["repeated_text"]
    fig, ax, text = canvas(
        "02    /    WHAT THE BANK HOLDS",
        "Event triggers are the hardest to move between cards",
        f"{made['kept']} of {made['collected']:,} printed fill paragraphs from"
        f" {made['window'][0]} to {made['window'][1]} can move to another card",
    )

    def x(value):
        return 26 + value * 0.4

    for i in range(6):
        ax.plot([x(20 * i)] * 2, [30, 66], color=TRACK, lw=1)
        text(x(20 * i), 68.5, f"{20 * i}%", 10, MUTED, align="center")
    for i, (kind, shown) in enumerate(KINDS):
        at = 59 - 11 * i
        v = made["coverage"][kind]
        share = 100 * v["kept"] / v["paragraphs"]
        text(4, at, shown, 12, INK, True)
        text(4, at - 4, f"{v['paragraphs']} printed paragraphs", 10, MUTED)
        ax.plot([x(0), x(100)], [at, at], color=TRACK, lw=9, solid_capstyle="butt")
        ax.plot(
            [x(0), x(v["mix_covered"])],
            [at, at],
            color=NEW,
            lw=9,
            solid_capstyle="butt",
        )
        ax.scatter(x(share), at, s=60, marker="s", color=INK, zorder=4)
        text(
            69,
            at,
            f"{v['mix_covered']:.0f}% of the mix · {v['kept']} kept,"
            f" {v['distinct']} distinct",
            10,
            INK,
        )
    ax.plot([5, 9], [21, 21], color=NEW, lw=9, solid_capstyle="butt")
    text(10.5, 21, "Share of the printed mix of effects the bank can write", 10, MUTED)
    ax.scatter(59, 21, s=60, marker="s", color=INK)
    text(61, 21, "Share of printed paragraphs kept", 10, MUTED)
    text(
        4,
        11,
        f"Repeated rules text within a set: {repeats[OLD_NAME]:.1f} per 100 texts with"
        f" fixed templates, {repeats[NEW_NAME]:.1f} with paragraphs drawn from print.",
        10,
        INK,
    )
    text(
        4,
        4.5,
        "A paragraph is kept when its lead appears in three sets and its clause"
        " pattern in two, and it names nothing of its own card.",
        10,
        MUTED,
    )
    return fig


def figures(out):
    out.mkdir(parents=True, exist_ok=True)
    source = json.loads((ROOT / "data/paragraph_bank_v1.json").read_bytes())
    made = []
    for name, draw in [("kinds", kinds), ("coverage", coverage)]:
        made.append(out / f"paragraph-bank-{name}.png")
        draw(source).savefig(made[-1])
    return made


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "docs/distributions")
    figures(parser.parse_args().out)
