"""Generate self-contained review figures for the historical selection audit."""

from matplotlib.patches import Rectangle

from scripts.draw_figures import INK, MUTED, NEW, OLD, TRACK, canvas

RUST = "#A24B27"


def bar(ax, x, y, w, h, color):
    ax.add_patch(Rectangle((x, y - h / 2), w, h, fc=color, ec="none"))


def figures(data, directory):
    directory.mkdir(exist_ok=True, parents=True)
    full = data["all"]
    fig, ax, text = canvas(
        "01    /    HISTORICAL COVERAGE",
        "Complete matches for repeatable draw candidates",
        f"{data['products']} development products  ·  wording split keeps all copies together  ·  bars span 0–100%",
    )
    for x, col, label in [(29, OLD, "Previously matched"), (55, NEW, "New matches")]:
        bar(ax, x, 66, 1.6, 3.5, col)
        text(x + 2.5, 66, label, 10, MUTED)
    text(96, 66, "Before → after", 10, MUTED, True, "right")
    for i, (label, values) in enumerate(
        [
            ("All lines", full["contexts"]["repeatable"]),
            ("Development lines", data["development"]["contexts"]["repeatable"]),
            ("Validation lines", data["validation"]["contexts"]["repeatable"]),
            ("Distinct wordings", full["repeatable_wordings"]),
            ("Validation wordings", data["validation"]["repeatable_wordings"]),
        ]
    ):
        y = 55 - i * 9.4
        n = values["total"]
        x0, x1 = values["before"] / n, values["after"] / n
        text(4, y, label, 10.5, INK, i == 0)
        text(26, y, f"{n:,}", 10, MUTED, False, "right")
        bar(ax, 29, y, 44, 4.2, TRACK)
        bar(ax, 29, y, 44 * x0, 4.2, OLD)
        bar(ax, 29 + 44 * x0, y, 44 * (x1 - x0), 4.2, NEW)
        text(96, y, f"{x0:.1%}   →   {x1:.1%}", 11, INK, i == 0, "right")
    text(
        4,
        7,
        "The cue screen includes possible false positives. These rates measure parser coverage.",
        10,
        MUTED,
    )
    fig.savefig(directory / "draw-coverage.png")

    rep = full["contexts"]["repeatable"]
    fig, ax, text = canvas(
        "02    /    SELECTION BIAS",
        "Which cards would a price model see?",
        f"Repeatable candidates  ·  {rep['after']:,} matched and {rep['excluded']:,} excluded lines  ·  each row totals 100%",
    )
    for x, label in (
        (4, "Group"),
        (29, "Matched share"),
        (77, "Matched"),
        (96, "Excluded"),
    ):
        text(x, 67, label, 10, MUTED, True, "left" if x < 50 else "right")
    y = 60
    for axis, keys in (
        ("rarity", ["common", "uncommon", "rare", "mythic"]),
        ("family", ["core", "masters", "expansion", "draft_innovation"]),
        ("printing", ["New", "Reprint"]),
    ):
        for k in keys:
            values = full["repeatable_by"][axis][k]
            ratio = values["after"] / values["total"]
            text(4, y, k.replace("_", " ").capitalize(), 10)
            bar(ax, 29, y, 28, 3, TRACK)
            bar(ax, 29, y, 28 * ratio, 3, NEW)
            text(64, y, f"{ratio:.1%}", 10, NEW, True, "right")
            text(77, y, str(values["after"]), 10, INK, False, "right")
            text(96, y, str(values["excluded"]), 10, INK, False, "right")
            y -= 5.4
        y -= 1.7
    copies = full["repeatable_by"]["printing"]["Reprint"]
    text(
        4,
        4.1,
        f"Reprints make up {copies['after'] / rep['after']:.0%} of matches and {copies['excluded'] / rep['excluded']:.0%} of excluded lines. Each section groups the same candidates.",
        9.8,
        MUTED,
    )
    fig.savefig(directory / "draw-selection.png")

    base = full["initial_gaps"]
    fig, ax, text = canvas(
        "03    /    REMAINING GAPS",
        "Which recurring patterns still need work?",
        f"Of {base['total']:,} previously unmatched repeatable candidates, {base['after']:,} now match and {base['excluded']:,} remain unresolved.",
    )
    for x, col, label in [(28, RUST, "Still unresolved"), (55, NEW, "Recovered")]:
        bar(ax, x, 66, 1.6, 3.5, col)
        text(x + 2.5, 66, label, 10, MUTED)
    text(96, 66, "Unresolved / flagged", 10, MUTED, True, "right")
    markers = sorted(full["flags"].items(), key=lambda kv: -kv[1]["total"])
    scale = 44 / max(v["total"] for _, v in markers)
    for i, (label, v) in enumerate(markers):
        y = 58 - i * 6.45
        text(4, y, label, 10)
        bar(ax, 28, y, v["excluded"] * scale, 3.6, RUST)
        bar(ax, 28 + v["excluded"] * scale, y, v["after"] * scale, 3.6, NEW)
        text(96, y, f"{v['excluded']:,} / {v['total']:,}", 10, INK, True, "right")
    text(
        4,
        4.3,
        "Flags use wording clues and can overlap. A single line may contain both a restriction and a target.",
        9.8,
        MUTED,
    )
    fig.savefig(directory / "draw-gaps.png")
