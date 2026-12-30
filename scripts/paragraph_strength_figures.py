"""Rebuild the figures of the paragraph-strength audit from its committed JSON."""

import argparse
import json
from pathlib import Path

from scripts.audit_paragraph_strength import BOUNDED, NEAR_V, PAIRED, PRICED, WIDER
from scripts.draw_figures import INK, MUTED, NEW, OLD, TRACK, canvas
from scripts.paragraph_bank_figures import changed

ROOT = Path(__file__).resolve().parents[1]
SAVED = "data/paragraph_strength_v1.json"
SHOWN = "first"
TOP = 10.0

METRICS = (
    ("rewritten_gt_mv1", "Rewritten > mv + 1", None),
    ("rewritten_gt_075", "Rewritten > +0.75 (1/1)", None),
    ("listed_11_gt_075", "All listed > +0.75 (1/1)", "neutral_gt_075"),
    ("listed_actual_gt_100", "All listed > +1.00 (actual)", "actual_gt_100"),
)

# Distinct markers and muted accents for the four listed-effect variants.
WARN = "#B85D19"
MID = "#5B6FA8"


def rows(source):
    """Each strength metric on each set of drafts: metric, seeds, print ref, and 4 variants."""
    printed = source["printed_price"]["earlier_2016_2023"]
    out = []
    for key, label, ref_key in METRICS:
        ref = printed[ref_key] if ref_key else None
        for found in sorted(source["sets"].values(), key=lambda f: f["seeds"]):
            vals = {
                WIDER: found["variants"][BOUNDED]["strength"][key][WIDER],
                NEAR_V: found["variants"][NEAR_V]["strength"][key][NEAR_V],
                PRICED: found["variants"][PRICED]["strength"][key][PRICED],
                BOUNDED: found["variants"][BOUNDED]["strength"][key][BOUNDED],
            }
            out.append((key, label, found["seeds"], ref, vals))
    return out


def bounds(source):
    fig, ax, text = canvas(
        "01    /    STRENGTH BOUNDS ON BOTH SETS OF NEW DRAFTS",
        "Combining the MV ceiling and price zeroes both tails",
        "Rate per 100 rewritten paragraphs (top two) or listed-effect creatures (bottom two)",
    )

    def x(value):
        return 42 + value * 36 / TOP

    for i in range(6):
        v = i * TOP / 5
        ax.plot([x(v)] * 2, [15, 69], color=TRACK, lw=1)
        text(x(v), 71.5, f"{v:g}", 10, MUTED, align="center")
    text(87, 71.5, "Wider", 10, MUTED, align="right")
    text(96, 71.5, "Bounded", 10, MUTED, align="right")

    found = rows(source)
    step = 46 / len(found)
    gap = 2.0
    for i, (_, label, seeds, ref, vals) in enumerate(found):
        group = i // 2
        at = 66 - step * i - gap * group
        if i % 2 == 0:
            text(4, at, label, 10.5, INK, True)
        text(39.5, at, f"{seeds[0]} to {seeds[1]}", 9, MUTED, align="right")
        pts = [vals[WIDER], vals[NEAR_V], vals[PRICED], vals[BOUNDED]]
        if ref is not None:
            pts.append(ref)
        ax.plot([x(min(pts)), x(max(pts))], [at, at], color=TRACK, lw=3)
        if ref is not None:
            ax.scatter(x(ref), at, s=36, marker="s", color=OLD, zorder=3)
        ax.scatter(
            x(vals[WIDER]),
            at,
            s=40,
            marker="D",
            facecolor="none",
            edgecolor=MUTED,
            lw=1.4,
            zorder=4,
        )
        ax.scatter(x(vals[NEAR_V]), at, s=38, marker="^", color=WARN, zorder=5)
        ax.scatter(x(vals[PRICED]), at, s=38, marker="v", color=MID, zorder=6)
        ax.scatter(x(vals[BOUNDED]), at, s=46, marker="o", color=NEW, zorder=7)
        text(87, at, f"{vals[WIDER]:.1f}", 10, MUTED, align="right")
        text(96, at, f"{vals[BOUNDED]:.1f}", 10, INK, True, "right")

    ax.scatter(5, 9.0, s=40, marker="s", color=OLD)
    text(7, 9.0, "2016–2023 print", 9.5, MUTED)
    ax.scatter(25, 9.0, s=40, marker="D", facecolor="none", edgecolor=MUTED, lw=1.4)
    text(27, 9.0, "Wider", 9.5, MUTED)
    ax.scatter(39, 9.0, s=40, marker="^", color=WARN)
    text(41, 9.0, "Near (±1 MV)", 9.5, MUTED)
    ax.scatter(59, 9.0, s=40, marker="v", color=MID)
    text(61, 9.0, "Priced (+0.75)", 9.5, MUTED)
    ax.scatter(79, 9.0, s=46, marker="o", color=NEW)
    text(81, 9.0, "Bounded", 9.5, MUTED)
    text(
        4,
        3,
        "Expected mana value from the fixed color_power_v2 model at 1/1 or redrawn starting body."
        " Print has no rewritten tail.",
        9.5,
        MUTED,
    )
    return fig


def kinds(source):
    found = source["sets"][SHOWN]
    low, high = found["seeds"]
    return changed(
        {
            "kinds": found["variants"][BOUNDED]["kinds"],
            "listed": found["variants"][BOUNDED]["listed"],
            "samples": {"matched": found["matched"]},
        },
        (PAIRED, BOUNDED),
        f"02    /    WHAT CREATURES DO, NEW DRAFTS OF SEEDS {low} TO {high}",
        "Bounding strength keeps the wider census intact",
        ("Paired", "Bounded"),
        ("Listed effects from fixed templates", "Bounded draw from print", 66),
    )


def figures(out):
    out.mkdir(parents=True, exist_ok=True)
    source = json.loads((ROOT / SAVED).read_bytes())
    made = [
        out / "paragraph-strength-bounds.png",
        out / "paragraph-strength-kinds.png",
    ]
    bounds(source).savefig(made[0])
    kinds(source).savefig(made[1])
    return made


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "docs/distributions")
    figures(parser.parse_args().out)
