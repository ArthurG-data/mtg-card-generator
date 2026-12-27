"""Review figures for the opt-in rules budget."""

from collections import Counter

from scripts.audit_size import load
from scripts.draw_figures import INK, MUTED, NEW, OLD, TRACK, canvas


def accuracy(summary):
    fig, ax, text = canvas(
        "01    /    PRINTED CREATURES",
        "What improves the P+T forecast?",
        "Reduction in weighted squared error, 2020 to June 2025. Positive values mean smaller errors.",
    )
    period = summary["periods"]["2020_onward"]

    def x(v):
        return 47 + 215 * v

    for tick in (-0.05, 0, 0.05, 0.10, 0.15, 0.20):
        ax.plot([x(tick)] * 2, [22, 66], color=TRACK if tick else MUTED, lw=1)
        text(x(tick), 18, f"{tick:.0%}", 9, MUTED, align="center")
    for y, (label, key, group) in zip(
        (61, 50, 39, 28),
        [
            ("Read effects", "reader", "all"),
            ("Add quantities", "amounts", "numbered"),
            ("Add color to flying", "color", "flyers"),
            ("Full change", "total", "all"),
        ],
        strict=True,
    ):
        row = period[group]
        entry = row[key]
        lo, hi = entry["range_90"]
        text(4, y, label, 11, INK, True)
        text(32, y, f"{row['cards']:,}", 10, MUTED, align="right")
        c = NEW if key in ("reader", "total") else OLD
        ax.plot([x(lo), x(hi)], [y, y], color=c, lw=3, solid_capstyle="round")
        ax.plot(x(entry["value"]), y, "o", color=c, ms=8)
        text(96, y, f"{entry['value']:.1%}", 11, c, True, "right")
    text(
        4,
        10,
        "Each step compares with the preceding model on the indicated cards. Full change compares with PR #39.",
        10,
        MUTED,
    )
    text(
        4,
        5,
        "Counts cover all creatures, those with a modeled amount, or flyers. Lines show 90% ranges across sets.",
        10,
        MUTED,
    )
    return fig


def curves(summary):
    fig, ax, text = canvas(
        "02    /    QUANTITIES AND COSTS",
        "What does one more buy?",
        "P+T paid by a three-mana common in 2026. The first three effects happen when the creature enters.",
    )
    for i, (label, key) in enumerate(
        [
            ("Scry", "scry"),
            ("Draw", "draw"),
            ("One token", "token"),
            ("Toxic", "toxic"),
            ("Ward", "ward"),
            ("Cycling", "cycling"),
        ]
    ):
        start = 6 + 31 * (i % 3)
        y = 45 - 32 * (i // 3)
        text(start, y + 21, label, 11, INK, True)
        values = summary["prices"][key]
        top = max(values) * 1.15
        xs = [start + 3 + 9 * k for k in range(3)]
        ys = [y + 13 * v / top for v in values]
        ax.plot(xs, ys, "o-", color=NEW if key != "ward" else OLD, ms=6, lw=2)
        ax.plot([start, start + 24], [y, y], color=TRACK)
        for n, (x, yp, v) in enumerate(zip(xs, ys, values, strict=True), 1):
            text(x, yp + 4, f"{v:.2f}", 10, INK, True, "center")
            text(
                x, y - 3, f"{n}/{n}" if key == "token" else n, 9, MUTED, align="center"
            )
    text(
        4,
        4,
        "Each scale starts at zero. Ward and cycling show mana paid. Ward has no supported increment.",
        10,
        MUTED,
    )
    return fig


def flying(summary):
    counts = Counter(
        r["pips"][0]
        for r in load()[1]
        if len(set(r["pips"])) == 1 and "flying" in (r["abilities"] + r["mixed"])
    )
    fig, ax, text = canvas(
        "03    /    FLYING BY COLOR",
        "Flying costs about 0.30 more P+T in black than blue",
        "One colored pip, three mana, common, 2026. Includes the shared cost of having an ability.",
    )
    for y, (c, label) in zip(
        (60, 50, 40, 30, 20),
        [("U", "Blue"), ("W", "White"), ("B", "Black"), ("R", "Red"), ("G", "Green")],
        strict=True,
    ):
        value = summary["prices"]["flying"][c]
        text(4, y, label, 11, INK, True)
        text(27, y, f"{counts[c]:,} flyers", 10, MUTED, align="right")
        ax.plot([32, 84], [y, y], color=TRACK, lw=11, solid_capstyle="butt")
        ax.plot(
            [32, 32 + 46 * value],
            [y, y],
            color=NEW if c in "UB" else OLD,
            lw=11,
            solid_capstyle="butt",
        )
        text(95, y, f"{value:.2f}", 11, INK, True, "right")
    text(
        4,
        8,
        "Counts include monocolored flyers across all mana values and years. Sparse estimates lean on the shared price.",
        10,
        MUTED,
    )
    return fig


def bodies(summary):
    result = summary["generated"]
    fig, ax, text = canvas(
        "04    /    GENERATED SETS",
        "Generated bodies fall further below printed sizes",
        "Distance between matched size distributions, in P+T. Smaller is closer. Both budgets use pre-2024 cards.",
    )
    for y, (name, key) in zip(
        (59, 44, 29),
        [
            ("Default", "current"),
            ("Creature budget", "words"),
            ("Rules budget", "rules"),
        ],
        strict=True,
    ):
        r = result["matched"][key]
        text(4, y, name, 11, INK, True)
        ax.plot([27, 77], [y, y], color=TRACK, lw=14, solid_capstyle="butt")
        ax.plot(
            [27, 27 + 100 * r["distance"]],
            [y, y],
            color=NEW if key == "rules" else OLD,
            lw=14,
            solid_capstyle="butt",
        )
        text(83, y, f"{r['distance']:.3f}", 11, INK, True, "right")
        text(96, y, f"{r['bias']:+.2f}", 11, INK, True, "right")
    text(83, 68, "Distance", 9, MUTED, align="right")
    text(96, 68, "Mean bias", 9, MUTED, align="right")
    lo, hi = result["closer"]["range_90"]
    text(
        4,
        14,
        f"Compared with the creature budget, distance rose by {-result['closer']['value']:.3f} P+T (90% range {-hi:.3f} to {-lo:.3f}).",
        10,
        INK,
        True,
    )
    text(
        4,
        7,
        f"{result['seeds']} sets per method. Matched {result['matched']['rules']['cards']:,} of {result['cards']:,} creatures by mana, flying and text length against {result['printed']} printed cards.",
        10,
        MUTED,
    )
    return fig


def figures(summary, directory):
    directory.mkdir(parents=True, exist_ok=True)
    for name, fn in [
        ("accuracy", accuracy),
        ("quantities", curves),
        ("flying", flying),
        ("bodies", bodies),
    ]:
        fn(summary).savefig(directory / f"rules-{name}.png")
