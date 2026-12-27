"""Render the analysis of generated creature sizes from the bundled report."""

from matplotlib.patches import Rectangle

from scripts.draw_figures import INK, MUTED, NEW, OLD, TRACK, canvas

RUST = "#AD4929"


def signed(x):
    return f"{x:+.3f}".replace("-", "−")


def figures(report, directory):
    directory.mkdir(parents=True, exist_ok=True)
    recent = report["2024"]
    count = recent["matched"]["cards"]
    mix = recent["mix"]
    fig, ax, text = canvas(
        "01    /    EFFECT SELECTION",
        "Generated creatures bring more stats into play",
        f"{count:,} matched creatures · {recent['printed']:,} printed references · fixed tokens and +1/+1 counters on entry",
    )
    for key, title, y in [
        ("extra", "Either effect", 62),
        ("free_counter", "Counters on itself", 44),
        ("free_token", "Creature tokens", 26),
    ]:
        text(4, y, title, 12, bold=True)
        for label, group, dy, color in [
            ("Generated", "generated", 3.6, NEW),
            ("Printed", "printed", -3.6, OLD),
        ]:
            value = mix[key][group]
            text(36, y + dy, label, 10, MUTED, align="right")
            ax.add_patch(Rectangle((38, y + dy - 2.3), 48, 4.6, fc=TRACK))
            ax.add_patch(
                Rectangle((38, y + dy - 2.3), 48 * value / 0.25, 4.6, fc=color)
            )
            text(96, y + dy, f"{value:.1%}", 11, color, True, "right")
    text(
        4,
        8,
        f"Scale 0–25%    •    Printed rates use generated group weights. {recent['entry']['both']['cards']} generated cards have both effects.",
        10,
        MUTED,
    )
    fig.savefig(directory / "rules-gap-entry.png")

    fig, ax, text = canvas(
        "02    /    MANA AND CREATURE TYPE",
        "How much does a closer match change the gap?",
        "Mean body P+T, generated minus printed. Each row compares the same cards before and after.",
    )
    for x, label in [
        (4, "Additional match"),
        (41, "Cards"),
        (54, "Before"),
        (67, "After"),
        (96, "Change"),
    ]:
        text(x, 64, label, 10, MUTED, True, "left" if x == 4 else "right")
    for i, (label, result) in enumerate(
        [
            ("Colored symbol count", recent["controls"]["n_pips"]),
            ("Exact mana cost", recent["controls"]["exact"]),
            ("Creature card types", recent["controls"]["frame"]),
            ("Any shared subtype", recent["shared_subtype"]),
            ("Entry effect frequency", recent["reweight"]),
        ]
    ):
        y = 55 - i * 9.5
        text(4, y, label, 11, bold=i == 4)
        text(41, y, f"{result['cards']:,}", 11, MUTED, align="right")
        for x, k in [(54, "before"), (67, "after")]:
            text(x, y, signed(result[k]), 11, align="right")
        diff = result["after"] - result["before"]
        ax.plot([71, 71], [y - 3, y + 3], color=OLD, lw=1)
        ax.add_patch(
            Rectangle((71, y - 2.1), diff * 65, 4.2, fc=NEW if diff > 0 else RUST)
        )
        text(96, y, signed(diff), 11, INK, True, "right")
    text(
        4,
        7,
        "Last row reweights generated cards within groups. Different rows cover different subsets. Changes overlap.",
        10,
        MUTED,
    )
    fig.savefig(directory / "rules-gap-controls.png")

    fig, ax, text = canvas(
        "03    /    BODY AND ENTRY STATS",
        "The body alone misses part of the difference",
        "Mean generated minus printed P+T. Lines show 90% ranges from resampling whole sets.",
    )

    def position(x):
        return 64 + 55 * x

    for x in (-0.4, -0.2, 0, 0.2, 0.4):
        ax.plot([position(x)] * 2, [20, 66], lw=1.2, color=OLD if x == 0 else TRACK)
        text(position(x), 16, f"{x:.1f}", 9, MUTED, align="center")
    for key, label, y in [
        ("2024", "Seeds 1–40", 57),
        ("replication", "Seeds 41–80", 31),
    ]:
        data = report[key]
        text(4, y + 3, label, 12, bold=True)
        text(4, y - 4, f"{data['matched']['cards']:,} matched", 10, MUTED)
        for field, name, offset, color in [
            ("body", "Body only", 4, RUST),
            ("with_entry", "+ Entry stats", -4, NEW),
        ]:
            text(36, y + offset, name, 10, MUTED, align="right")
            lo, hi = data["range_90"][field]
            value = data["matched"][field]
            ax.plot([position(lo), position(hi)], [y + offset] * 2, color=color, lw=2.5)
            ax.plot(position(value), y + offset, "o", ms=9, color=color)
            text(96, y + offset, signed(value), 11, color, True, "right")
    text(
        4,
        6,
        "Both runs use the same printed cards. Entry stats count fixed effects on both sides and omit later actions.",
        10,
        MUTED,
    )
    fig.savefig(directory / "rules-gap-body.png")
