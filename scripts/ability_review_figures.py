"""Rebuild the creature ability review figures from the committed audits."""

import argparse
import json
from pathlib import Path

from matplotlib.patches import Rectangle

from scripts.draw_figures import INK, MUTED, NEW, OLD, TRACK, canvas

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = "#9B501F"


def rates_figure(source, label, title, methods, panels):
    matched = source["matched"]
    seeds = source["seeds"]
    subtitle = (
        f"Seeds {seeds[0]}–{seeds[1]}    ·    {matched['generated']:,} of {source['cards']:,} slots matched"
        f"    ·    {matched['printed']} printed designs    ·    Share of creatures"
    )
    fig, ax, text = canvas(label, title, subtitle)
    for i, (heading, field, scale) in enumerate(panels):
        x = 4 + 32 * i
        text(x, 65, heading, 12, bold=True)
        for j, (method, name, color) in enumerate(methods):
            item = source["variants"][method or methods[0][0]]
            if field.startswith("band "):
                value = item["slices"][field]["entry"][int(bool(method))]
            else:
                value = item["rates"][field]["generated" if method else "printed"]
            y = 56 - j * 14
            text(x, y, name, 10, color)
            text(x + 27, y, f"{value:.2f}%", 11, color, True, "right")
            ax.add_patch(Rectangle((x, y - 6), 27, 3.5, fc=TRACK))
            ax.add_patch(Rectangle((x, y - 6), 27 * value / scale, 3.5, fc=color))
        text(x, 5, f"Scale 0–{scale}%", 10, MUTED)
    return fig


def distances(source):
    fig, ax, text = canvas(
        "03    /    TRADE-OFFS",
        "Ability patterns improved. Body fit is uncertain.",
        f"{source['matched']['cells']} matched groups    ·    Change in total variation vs. prior pilot"
        "    ·    Lower is better",
    )

    def x(value):
        return 24 + (value + 0.16) * 320

    for tick in (-0.15, -0.10, -0.05, 0):
        ax.plot([x(tick)] * 2, [15, 63], color=MUTED if tick == 0 else TRACK, lw=1)
        text(x(tick), 66, f"{tick:.2f}", 10, MUTED, align="center")
    for i, (method, name) in enumerate(
        [
            ("count", "Count only"),
            ("timing", "Timing only"),
            ("joint", "Joint with trend"),
            ("recent", "Four-year fit"),
        ]
    ):
        y = 57 - 12 * i
        text(4, y, name, 11, INK, i == 3)
        for key, bounds, offset, color in [
            ("count_entry", "count_entry_tv_change_90", 2.4, NEW),
            ("bodies", "body_tv_change_90", -2.4, REFERENCE),
        ]:
            diff = source[key][method]["tv"] - source[key]["linked"]["tv"]
            low, high = source[bounds][method]
            ax.plot([x(low), x(high)], [y + offset] * 2, color=color, lw=2)
            ax.scatter(x(diff), y + offset, s=40, color=color, zorder=3)
            text(96, y + offset, f"{diff:+.4f}", 10, color, True, "right")
    text(4, 7, "Count and entry", 10, NEW, True)
    text(25, 7, "Starting P/T", 10, REFERENCE, True)
    text(
        43, 7, "90% intervals   ·   1,000 paired resamples of sets and seeds", 10, MUTED
    )
    return fig


def figures(out):
    out.mkdir(parents=True, exist_ok=True)

    def report(name):
        return json.loads((ROOT / "data" / f"{name}_v1.json").read_bytes())["drafts"]

    linked = report("linked_creature_effects")
    counts = report("creature_ability_counts")
    for filename, fig in [
        (
            "ability-timing",
            rates_figure(
                linked,
                "01    /    TIMING AND PREREQUISITES",
                "Draw on entry falls as the model learns timing",
                [
                    ("current", "Generator", OLD),
                    ("timing", "Timing", MUTED),
                    ("prerequisites", "Plus prerequisites", NEW),
                    (None, "Printed", REFERENCE),
                ],
                [
                    ("All entry draw", "primary_draw", 8),
                    ("Unconditional draw", "unconditional", 8),
                    ("Conditional draw", "conditional", 1),
                ],
            ),
        ),
        (
            "ability-counts",
            rates_figure(
                counts,
                "02    /    COMPLETE ABILITIES",
                "Fewer blanks, still too few second abilities",
                [
                    ("linked", "Prior pilot", OLD),
                    ("joint", "Joint with trend", MUTED),
                    ("recent", "Four-year fit", NEW),
                    (None, "Printed", REFERENCE),
                ],
                [
                    ("Entry at 1–2 mana", "band 1-2", 40),
                    ("Blank text", "blank", 15),
                    ("2+ extra abilities", "multiple_rules", 40),
                ],
            ),
        ),
        ("ability-tradeoffs", distances(counts)),
    ]:
        fig.savefig(out / f"{filename}.png")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "docs/distributions")
    figures(parser.parse_args().out)
