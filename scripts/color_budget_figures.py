"""Draw the color budget comparisons from both development audits."""

import argparse
import json
from pathlib import Path

from matplotlib.patches import Rectangle

from scripts.draw_figures import MUTED, NEW, OLD, TRACK, canvas

OUTPUT = Path(__file__).resolve().parents[1] / "docs/distributions"


def prices(report):
    data = report["forecasts"]["latest"]
    fig, ax, text = canvas(
        "01    /    MANA GIVEN STARTING STATS",
        "The largest gains come at six power and above",
        "2024–June 2025   ·   Ranked probability score for printed mana value   ·   Lower is better",
    )
    for i, (group, label) in enumerate(
        [("all", "All creatures"), ("five_plus", "5+ power"), ("six_plus", "6+ power")]
    ):
        row = data[group]
        x = 4 + i * 32
        text(x, 65, f"{label}  ({row['cards']})", 12, bold=True)
        for j, (key, method, color) in enumerate(
            [
                ("locked", "Linear baseline", OLD),
                ("4", "Discount above 4", NEW),
                ("neighbors", "Neighbors", MUTED),
            ]
        ):
            y = 56 - j * 15
            value = row[key]["rps"]
            text(x, y, method, 10, color)
            text(x + 27, y, f"{value:.4f}", 11, color, True, "right")
            ax.add_patch(Rectangle((x, y - 7), 27, 4.5, fc=TRACK))
            ax.add_patch(Rectangle((x, y - 7), 27 * value, 4.5, fc=color))
    text(
        4,
        7,
        "Scale 0–1. The groups overlap. All 672 forecasts through four power stayed the same.",
        10,
        MUTED,
    )
    return fig


def bodies(report):
    data = report["bodies"]
    colors = dict(zip("WUBRG", ("White", "Blue", "Black", "Red", "Green"), strict=True))
    n = sum(data[c]["cards"] for c in colors)
    fig, ax, text = canvas(
        "02    /    STARTING STATS GIVEN MANA",
        "How often do creatures start with five or more power?",
        f"{n} monocolor commons and uncommons   ·   2024–June 2025   ·   Fixed entry counters included",
    )
    for x, label, color in [
        (4, "Color", MUTED),
        (23, "Cards", MUTED),
        (82, "Observed", OLD),
        (96, "Model", NEW),
    ]:
        text(x, 65, label, 10, color, True, "left" if x == 4 else "right")
    for tick in (0, 5, 10, 15):
        x = 29 + 2.8 * tick
        ax.plot([x, x], [15, 61], color=TRACK, lw=1)
        text(x, 65, f"{tick}%", 10, MUTED, align="center")
    for i, (c, label) in enumerate(colors.items()):
        row = data[c]
        y = 56 - 9 * i
        text(4, y, label, 12, bold=True)
        text(23, y, str(row["cards"]), 11, MUTED, align="right")
        for value, dy, x, color in [
            (row["observed_five_plus"], 1.6, 82, OLD),
            (row["color"]["five_plus"], -1.6, 96, NEW),
        ]:
            ax.add_patch(Rectangle((29, y + dy - 1.25), 280 * value, 2.5, fc=color))
            text(x, y, f"{value:.1%}", 12, color, True, "right")
    text(
        4,
        7,
        "Model shares average the probabilities for the same cards before generation applies combat constraints.",
        10,
        MUTED,
    )
    return fig


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--thresholds", type=Path, required=True)
    parser.add_argument("--bodies", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=OUTPUT)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    prices(json.loads(args.thresholds.read_bytes())).savefig(
        args.out / "color-budget-prices.png"
    )
    bodies(json.loads(args.bodies.read_bytes())).savefig(
        args.out / "color-budget-bodies.png"
    )
