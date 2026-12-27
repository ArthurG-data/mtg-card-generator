"""Draw the Epic 21 comparison figures from the two development audits."""

import argparse
import json
from pathlib import Path

from matplotlib.patches import Rectangle

from scripts.draw_figures import MUTED, NEW, OLD, TRACK, canvas

ROOT = Path(__file__).resolve().parents[1]
RUST = "#A24322"


def stats_by_color(data):
    d = data["prices"]["all"]
    fig, ax, text = canvas(
        "01    /    MANA VALUE",
        "What does one more stat point cost?",
        f"{d['cards']:,} monocolor commons and uncommons across {d['sets']} sets · adjusted for other card features",
    )
    for x, title, color in ((80, "+1 power", NEW), (96, "+1 toughness", RUST)):
        text(x, 65, title, 10, color, True, "right")
    for tick in range(4, 9):
        x = 19 + (tick - 4) * 12
        ax.plot([x, x], [16, 61], color=TRACK, lw=1)
        text(x, 65, f"{tick / 10:.1f}", 10, MUTED, align="center")
    for i, (key, name) in enumerate(
        zip("WUBRG", ("White", "Blue", "Black", "Red", "Green"), strict=True)
    ):
        y = 56 - 9 * i
        text(4, y, name, 12, bold=True)
        for stat, dy, x, color in (
            ("power", 1.6, 80, NEW),
            ("toughness", -1.6, 96, RUST),
        ):
            entry = d[key][stat]
            value = entry["estimate"]
            line = [19 + (v - 0.4) * 120 for v in entry["range_95"]]
            ax.plot(line, [y + dy] * 2, lw=2, color=color, solid_capstyle="round")
            ax.plot(19 + (value - 0.4) * 120, y + dy, "o", ms=7, color=color)
            text(x, y, f"{value:.2f}", 12, color, True, "right")
    text(
        4,
        7,
        "The other stat stays fixed. Lines show approximate 95% intervals with errors grouped by set.",
        10,
        MUTED,
    )
    return fig


def forecast_scores(data):
    d = data["forecast"]
    fig, ax, text = canvas(
        "02    /    FORECAST CHECK",
        "The hybrid leads overall, neighbors on recent cards",
        f"{d['all']['cards']:,} later cards · ranked probability score · lower is better",
    )
    for x, label, color in [
        (4, "Test period", MUTED),
        (80, "Neighbors", OLD),
        (96, "Hybrid + green", NEW),
    ]:
        text(x, 65, label, 10, color, True, "left" if x == 4 else "right")
    for i in range(4):
        x = 29 + i * 12
        ax.plot([x, x], [17, 61], lw=1, color=TRACK)
        text(x, 65, f"{0.35 + 0.05 * i:.2f}", 10, MUTED, align="center")
    for i, (key, label) in enumerate(
        [
            ("2010", "2010–19"),
            ("2020", "2020–23"),
            ("2024", "2024–June 2025"),
            ("all", "All periods"),
        ]
    ):
        y = 55 - i * 11
        text(4, y, label, 11, bold=True)
        values = [d[key]["scores"][m]["rps"] for m in ("neighbors", "green_power")]
        xs = [29 + (v - 0.35) * 240 for v in values]
        ax.plot(xs, [y, y], lw=3, color=TRACK)
        for j, color in enumerate((OLD, NEW)):
            ax.plot(xs[j], y, "o", ms=8, color=color)
            text(80 + j * 16, y, f"{values[j]:.4f}", 12, color, True, "right")
    text(
        4,
        7,
        "Each model trained on earlier years. The overall score weights periods by their card counts.",
        10,
        MUTED,
    )
    return fig


def entry_rates(d):
    batch = d["121"]
    fig, ax, text = canvas(
        "03    /    EFFECT SELECTION",
        "Fewer creatures gain immediate stats in the pilot",
        f"Seeds 121–160 · {batch['pilot']['cards']:,} creatures per method · {d['printed']} printed reference cards",
    )
    groups = [
        ("Rules budget", batch["rules"]["rates"], OLD),
        ("Effect pilot", batch["pilot"]["rates"], NEW),
        ("Printed", d["rates"], RUST),
    ]
    for j, (name, rates, color) in enumerate(groups):
        x = 4 + j * 32
        text(x, 65, name, 12, color, True)
        for i, (key, label) in enumerate(
            [
                ("instant_stats", "Either effect"),
                ("counter", "Self-counters"),
                ("token", "Tokens"),
            ]
        ):
            y = 56 - i * 15
            text(x, y, label, 10, MUTED)
            text(x + 27, y, f"{rates[key]:.2%}", 11, color, True, "right")
            ax.add_patch(Rectangle((x, y - 7), 27, 4.5, fc=TRACK))
            ax.add_patch(Rectangle((x, y - 7), 27 * rates[key] / 0.20, 4.5, fc=color))
    text(
        4,
        7,
        "Scale 0–20%    •    Counts fixed counters and creature tokens on entry. Cards with both count once in the first row.",
        9.5,
        MUTED,
    )
    return fig


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stats", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=ROOT / "docs/distributions")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    stats = json.loads(args.stats.read_bytes())
    effects = json.loads((ROOT / "data/effect_budget_v1.json").read_bytes())
    stats_by_color(stats).savefig(args.out / "mana-stats-color.png")
    forecast_scores(stats).savefig(args.out / "mana-stats-forecast.png")
    entry_rates(effects).savefig(args.out / "mana-stats-entry.png")
