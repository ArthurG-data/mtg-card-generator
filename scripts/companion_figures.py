"""Rebuild the companion mechanic review figures from the committed audit."""

import argparse
import json
from pathlib import Path

from matplotlib.patches import Rectangle

from scripts.ability_review_figures import REFERENCE
from scripts.draw_figures import INK, MUTED, NEW, OLD, TRACK, canvas

ROOT = Path(__file__).resolve().parents[1]
PERIOD = "2024"
SPAN = "2024–June 2025"


def routes(source):
    period = source["audit"]["periods"][PERIOD]
    total = period["designs"]
    needed = period["relation_when_needed"]
    multiple = total - period["routes"]["single"]
    fig, ax, text = canvas(
        "01    /    SECOND ABILITIES",
        f"A named mechanic is the second ability on {period['routes']['mechanic']} of {multiple}",
        f"{total} common and uncommon creatures with a known effect    ·    {SPAN}"
        "    ·    Share of those creatures",
    )
    scale = 60
    for i, (name, n, color) in enumerate(
        [
            ("One ability", period["routes"]["single"], OLD),
            ("Two rules paragraphs", period["routes"]["paragraphs"], OLD),
            ("Two paragraphs and a named mechanic", period["routes"]["both"], OLD),
            ("Named mechanic stands apart", needed["apart"], NEW),
            ("Effect is tied to the named mechanic", needed["linked"], NEW),
            ("Named mechanic line holds the effect", needed["carrier"], NEW),
        ]
    ):
        y = 65 - 9 * i - (4 if i > 2 else 0)
        text(4, y, name, 11)
        ax.add_patch(Rectangle((40, y - 1.8), 42, 3.6, fc=TRACK))
        ax.add_patch(
            Rectangle((40, y - 1.8), 42 * 100 * n / total / scale, 3.6, fc=color)
        )
        text(89, y, f"{n}", 11, INK, True, "right")
        text(96, y, f"{n / total:.1%}", 11, MUTED, align="right")
    ax.add_patch(Rectangle((4, 4.2), 1.6, 3.6, fc=NEW))
    text(6.6, 6, "Reaches two abilities only when the named mechanic counts", 10, MUTED)
    text(96, 6, f"Scale 0–{scale}%", 10, MUTED, align="right")
    return fig


def sets(source):
    report = source["forecast"]["sets"]
    codes = [c for c, v in source["audit"]["sets"].items() if v["year"] >= int(PERIOD)]
    codes.sort(key=lambda c: -report[c]["observed"][0])
    fig, ax, text = canvas(
        "02    /    SET VOCABULARY",
        "The set decides the named mechanic, not the card",
        f"Share of effect creatures with a named mechanic    ·    {len(codes)} sets, {SPAN}"
        "    ·    Forecasts fit on earlier years",
    )

    def x(value):
        return 20 + value * 100

    for tick in range(0, 80, 20):
        ax.plot([x(tick / 100)] * 2, [14, 66], color=TRACK, lw=1)
        text(x(tick / 100), 69, f"{tick}%", 10, MUTED, align="center")
    for i, code in enumerate(codes):
        y = 62 - 5.6 * i
        row = report[code]
        seen = row["observed"][0]
        by_set = row["forecast"]["history"]["set"][0]
        by_card = row["forecast"]["history"]["slot"][0]
        text(4, y, code, 11, INK, True)
        text(16, y, f"{row['designs']}", 10, MUTED, align="right")
        ax.plot([x(seen), x(by_set)], [y, y], color=TRACK, lw=2, zorder=1)
        ax.scatter(x(by_card), y, s=70, marker="|", color=OLD, lw=2, zorder=2)
        ax.scatter(x(by_set), y, s=46, marker="D", color=NEW, ec="white", zorder=3)
        ax.scatter(x(seen), y, s=60, marker="o", color=REFERENCE, ec="white", zorder=4)
    text(16, 69, "Designs", 10, MUTED, align="right")
    for at, marker, color, name in [
        (4, "o", REFERENCE, "Printed"),
        (17, "D", NEW, "Forecast from the set's other creatures"),
        (55, "|", OLD, "Forecast from effect, mana, rarity and color"),
    ]:
        ax.scatter(at + 0.8, 6, s=50, marker=marker, color=color, lw=2)
        text(at + 2.6, 6, name, 10, MUTED)
    return fig


def skill(source):
    report = source["forecast"]
    total = sum(p["designs"] for p in report["periods"].values())
    fig, ax, text = canvas(
        "03    /    FORECASTS",
        "Set inputs predict mechanics. Card inputs predict paragraphs.",
        f"{total:,} effect creatures in {len(report['sets'])} sets, 2020–June 2025"
        "    ·    Change in Brier score vs. one frequency    ·    Lower is better",
    )
    rows = [
        ("effect", "Primary effect"),
        ("slot", "Plus mana, rarity and color"),
        ("list", "Plus the set's mechanic list"),
        ("density", "Plus the set's mechanic rate"),
        ("set", "Set inputs only"),
    ]
    for k, (outcome, heading) in enumerate(
        [("mechanic", "Named mechanic"), ("paragraphs", "Second rules paragraph")]
    ):
        left = 32 + 34 * k

        def x(value, left=left):
            return left + (value + 0.05) * 420

        text(left, 67, heading, 12, bold=True)
        for tick in (-0.04, -0.02, 0):
            ax.plot([x(tick)] * 2, [15, 59], color=MUTED if tick == 0 else TRACK, lw=1)
            text(x(tick), 62, f"{tick:.2f}", 10, MUTED, align="center")
        for i, (fit, name) in enumerate(rows):
            y = 54 - 8.4 * i
            if not k:
                text(4, y, name, 11, INK, fit == "set")
            diff, low, high = report["overall"]["vs_pooled"]["history"][fit][
                report["outcomes"].index(outcome)
            ]
            ax.plot([x(low), x(high)], [y, y], color=NEW, lw=2)
            ax.scatter(x(diff), y, s=40, color=NEW, zorder=3)
            text(x(0) + 2.2, y, f"{diff:+.4f}", 10, INK, True)
    text(
        4,
        7,
        "90% intervals from 2,000 reweightings of whole printed sets"
        "    ·    Each fit uses only earlier years",
        10,
        MUTED,
    )
    return fig


def figures(out):
    out.mkdir(parents=True, exist_ok=True)
    source = json.loads((ROOT / "data/companion_mechanics_v1.json").read_bytes())
    for name, draw in [("routes", routes), ("sets", sets), ("forecasts", skill)]:
        draw(source).savefig(out / f"companion-{name}.png")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "docs/distributions")
    figures(parser.parse_args().out)
