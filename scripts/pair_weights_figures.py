"""Rebuild the pair weight figures from the committed audit."""

import argparse
import json
from pathlib import Path

from scripts.draw_figures import INK, MUTED, NEW, OLD, TRACK, canvas
from scripts.paragraph_bank_figures import changed

ROOT = Path(__file__).resolve().parents[1]
PAIR = ("bank", "paired")
TOP = 6
ROWS = 10
TIMINGS = {
    "activated": "For a cost",
    "static": "Static",
    "event": "On an event",
    "attacks": "On attacking",
    "enters": "On entering",
    "dies": "On dying",
}


def shown(key):
    when, _, effect = key.partition(" / ")
    return f"{TIMINGS.get(when, when.capitalize())}: {effect}"


def kinds(source):
    return changed(
        source,
        PAIR,
        "01    /    WHAT CREATURES WITHOUT A LISTED EFFECT DO",
        "Every planned criterion holds, the boost only just",
        ("Before", "Paired"),
        ("The generator's triggers, bank fills", "Drawn from print, weighted", 66),
    )


def weights(source):
    made = source["weights"]
    pairs = {k: v for k, v in made["fitted"].items() if v["pair"]}
    found = sorted(pairs.items(), key=lambda item: -item[1]["printed"])[:ROWS]
    fig, ax, text = canvas(
        "02    /    THE FITTED WEIGHTS",
        "A weight per timing and effect follows earlier print",
        f"Creatures per 100 with each timing and effect on drafts {made['seeds'][0]}"
        f" to {made['seeds'][1]}, matched to print of {made['window'][0]} to"
        f" {made['window'][1]}",
    )

    def x(value):
        return 40 + value * 38 / TOP

    for i in range(7):
        ax.plot([x(i)] * 2, [15, 69], color=TRACK, lw=1)
        text(x(i), 71.5, f"{i}", 10, MUTED, align="center")
    text(96, 71.5, "Weight", 10, MUTED, align="right")
    step = 51 / len(found)
    for i, (key, v) in enumerate(found):
        y = 66 - step * i
        text(4, y, shown(key), 11, INK, True)
        low, high = sorted((v["printed"], v["before"], v["after"]))[::2]
        ax.plot([x(low), x(high)], [y, y], color=TRACK, lw=3)
        ax.scatter(x(v["printed"]), y, s=46, marker="s", color=OLD, zorder=3)
        ax.scatter(
            x(v["before"]),
            y,
            s=44,
            marker="D",
            facecolor="none",
            edgecolor=MUTED,
            lw=1.4,
            zorder=4,
        )
        ax.scatter(x(v["after"]), y, s=50, marker="o", color=NEW, zorder=5)
        text(96, y, f"×{v['weight']:.2f}", 10, INK, True, "right")
    ax.scatter(5, 8.5, s=46, marker="s", color=OLD)
    text(7, 8.5, f"Printed, {made['window'][0]} to {made['window'][1]}", 10, MUTED)
    ax.scatter(31, 8.5, s=44, marker="D", facecolor="none", edgecolor=MUTED, lw=1.4)
    text(33, 8.5, "Drawn without weights", 10, MUTED)
    ax.scatter(57, 8.5, s=50, marker="o", color=NEW)
    text(59, 8.5, "Drawn with the fitted weights", 10, MUTED)
    text(
        4,
        3,
        f"{len(pairs)} pairs and {len(made['fitted']) - len(pairs)} effects fitted in"
        f" {made['rounds']} rounds. The {len(found)} most printed pairs are shown.",
        10,
        MUTED,
    )
    return fig


def figures(out):
    out.mkdir(parents=True, exist_ok=True)
    source = json.loads((ROOT / "data/pair_weights_v1.json").read_bytes())
    made = []
    for name, draw in [("kinds", kinds), ("weights", weights)]:
        made.append(out / f"pair-weights-{name}.png")
        draw(source).savefig(made[-1])
    return made


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "docs/distributions")
    figures(parser.parse_args().out)
