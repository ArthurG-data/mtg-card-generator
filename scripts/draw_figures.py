"""Offline PR figures for the draw audit. Each figure carries its denominator."""

from pathlib import Path

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.patches import Rectangle

INK, MUTED, PAPER = "#17293C", "#43576B", "#F8FAFC"
OLD, NEW, TRACK = "#667994", "#087C73", "#E4EBF1"


def canvas(label, title, subtitle):
    fig = Figure(figsize=(10, 4.7), dpi=160, facecolor=PAPER)
    FigureCanvasAgg(fig)
    ax = fig.add_axes([0, 0, 1, 1], xlim=(0, 100), ylim=(0, 100))
    ax.set_axis_off()

    def text(x, y, value, size=11, color=INK, bold=False, align="left"):
        ax.text(
            x,
            y,
            value,
            fontsize=size,
            color=color,
            weight="bold" if bold else "normal",
            va="center",
            ha=align,
            fontfamily="DejaVu Sans",
        )

    text(4, 93, label, 10, NEW, True)
    text(4, 84, title, 19, INK, True)
    text(4, 76, subtitle, 11, MUTED)
    return fig, ax, text


def figures(summary, grid, directory: Path):
    directory.mkdir(exist_ok=True, parents=True)
    groups = summary["groups"]
    lines = sum(x["mentions"] for x in groups.values())
    fig, ax, text = canvas(
        "01    /    HISTORICAL RULES",
        "How often can we read the complete draw line?",
        f"{lines:,} mentions across {summary['products']} development sets, including reprints. Bars run from 0 to 100%.",
    )
    for label, key, y in (
        ("One-time cue", "single", 59),
        ("Repeatable cue", "repeatable", 33),
    ):
        row = groups[key]
        n = row["mentions"]
        text(4, y, label, 12, INK, True)
        text(4, y - 7, f"{n:,} lines", 10, MUTED)
        for k, name, col, offset in [
            ("baseline", "Previous", OLD, 1),
            ("matched", "New", NEW, -8),
        ]:
            value = row[k] / n
            text(31, y + offset, name, 10, MUTED, align="right")
            for width, fill in [(49, TRACK), (49 * value, col)]:
                ax.add_patch(
                    Rectangle((33, y + offset - 2.6), width, 5.2, fc=fill, ec="none")
                )
            text(
                96,
                y + offset,
                f"{value:.1%}   ({row[k]:,})",
                11,
                col if k == "matched" else INK,
                True,
                "right",
            )
    text(
        4,
        12,
        f"Outside these groups · {groups['uncertain']['mentions']:,} uncertain lines and {groups['other']['mentions']:,} other mentions.",
        10,
        MUTED,
    )
    text(
        4,
        6,
        "Groups use text cues. Coverage measures line recognition. Effect strength remains unpriced.",
        10,
        MUTED,
    )
    fig.savefig(directory / "draw-history.png")

    n = sum(v["distinct"] for v in grid.values())
    ok = sum(v["recovered"] for v in grid.values())
    cases = sum(v["cases"] for v in grid.values())
    passed = sum(v["roundtrip"] for v in grid.values())
    before = sum(v["baseline"] for v in grid.values())
    fig, ax, text = canvas(
        "02    /    GENERATED CREATURES",
        f"{ok} of {n} distinct forms survive a round trip",
        "Structure → rules text → structure. All fields must match. Each square is one distinct form.",
    )
    for x, col, caption in [
        (4, OLD, f"Previously readable ({before})"),
        (40, NEW, f"Newly readable ({ok - before})"),
    ]:
        ax.add_patch(Rectangle((x, 65), 1.5, 3.2, fc=col, ec="none"))
        text(x + 2.3, 66.5, caption, 10, MUTED)
    events = [
        ("self_etb", "On entry"),
        ("dies", "On death"),
        ("attack", "On attack"),
        ("other_etb", "Another creature enters"),
        ("activated", "Activated ability"),
    ]
    for i, (key, label) in enumerate(events):
        y = 56 - i * 9
        row = grid[key]
        text(4, y, label, 11, INK, True)
        for j in range(row["distinct"]):
            fill = (
                OLD if j < row["baseline"] else NEW if j < row["recovered"] else TRACK
            )
            ax.add_patch(
                Rectangle((33 + j * 2.35, y - 1.95), 1.84, 3.9, fc=fill, ec="none")
            )
        text(96, y, f"{row['recovered']} / {row['distinct']}", 11, INK, True, "right")
    text(
        4,
        10,
        f"{passed:,} of {cases:,} input combinations passed. Many produce identical rules.",
        10,
        MUTED,
    )
    text(
        4,
        4.6,
        "The previous parser only read text. The new check also verifies reconstruction.",
        10,
        MUTED,
    )
    fig.savefig(directory / "draw-generated.png")
