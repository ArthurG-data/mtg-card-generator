"""Rebuild the own trigger figures from the committed audit."""

import argparse
import json
from pathlib import Path

from scripts.draw_figures import INK, MUTED, NEW, TRACK, canvas
from scripts.paragraph_bank_figures import changed

ROOT = Path(__file__).resolve().parents[1]
PAIR = ("bank", "own")
TRIGGERS = (
    ("enters", "On entering"),
    ("activated", "For a cost"),
    ("attacks", "On attacking"),
    ("dies", "On dying"),
    ("event", "On another event"),
)


def kinds(source):
    return changed(
        source,
        PAIR,
        "01    /    WHAT THE GENERATOR'S OWN TRIGGERS DO",
        "Tapping and damage fall, the boost overshoots",
        ("Fixed", "Drawn"),
        ("One fixed effect by colour", "Own triggers drawn from print", 57),
    )


def coverage(source):
    made = source["own"]
    fig, ax, text = canvas(
        "02    /    WHAT PRINT OFFERS EACH TRIGGER",
        "Death triggers have almost nothing to draw from",
        f"{made['paragraphs']:,} of the generator's own paragraphs redrawn from"
        f" printed ones of {made['window'][0]} to {made['window'][1]}",
    )

    def x(value):
        return 26 + value * 0.4

    for i in range(6):
        ax.plot([x(20 * i)] * 2, [17, 68], color=TRACK, lw=1)
        text(x(20 * i), 70.5, f"{20 * i}%", 10, MUTED, align="center")
    for i, (at, shown) in enumerate(TRIGGERS):
        y = 63 - 10 * i
        v = made["coverage"][at]
        share = 100 * v["kept"] / v["paragraphs"]
        text(4, y, shown, 12, INK, True)
        text(4, y - 4, f"{made['draws'][at]['drawn']} redrawn", 10, MUTED)
        ax.plot([x(0), x(100)], [y, y], color=TRACK, lw=9, solid_capstyle="butt")
        ax.plot(
            [x(0), x(v["mix_covered"])], [y, y], color=NEW, lw=9, solid_capstyle="butt"
        )
        ax.scatter(x(share), y, s=60, marker="s", color=INK, zorder=4)
        text(
            69,
            y,
            f"{v['mix_covered']:.0f}% of the mix · {v['kept']} kept,"
            f" {v['distinct']} distinct",
            10,
            INK,
        )
    ax.plot([5, 9], [9.5, 9.5], color=NEW, lw=9, solid_capstyle="butt")
    text(
        10.5, 9.5, "Share of the printed mix of effects that can be written", 10, MUTED
    )
    ax.scatter(59, 9.5, s=60, marker="s", color=INK)
    text(61, 9.5, "Share of printed paragraphs kept", 10, MUTED)
    text(
        4,
        3.5,
        "Kept paragraphs recur across sets and name no creature type, set mechanic"
        " or counter of their own card.",
        10,
        MUTED,
    )
    return fig


def figures(out):
    out.mkdir(parents=True, exist_ok=True)
    source = json.loads((ROOT / "data/own_triggers_v1.json").read_bytes())
    made = []
    for name, draw in [("kinds", kinds), ("coverage", coverage)]:
        made.append(out / f"own-triggers-{name}.png")
        draw(source).savefig(made[-1])
    return made


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "docs/distributions")
    figures(parser.parse_args().out)
