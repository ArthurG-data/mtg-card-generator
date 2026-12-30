"""Rebuild the figures of the creature-strength audit from its committed JSON."""

import argparse
import json
from pathlib import Path

from scripts.audit_creature_strength import (
    BOUNDED,
    CREATURE_BOUNDED,
    LISTED_RESCUED,
    MIX_BOUNDED,
    PAIRED,
)
from scripts.draw_figures import INK, MUTED, NEW, OLD, TRACK, canvas
from scripts.paragraph_bank_figures import changed

ROOT = Path(__file__).resolve().parents[1]
SAVED = "data/creature_strength_v1.json"
SHOWN = "first"
TOP = 8.0

METRICS = (
    ("mix_rewritten_gt_075", "Mix rewritten > +0.75 (1/1)", None),
    ("listed_11_gt_075", "Listed > +0.75 (1/1)", "neutral_gt_075"),
    ("all_11_gt_075", "All creatures > +0.75 (1/1)", "neutral_gt_075"),
    ("all_actual_gt_100", "All creatures > +1.00 (actual)", "actual_gt_100"),
)

# Distinct markers and muted accents for the four strength variants.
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
                BOUNDED: found["variants"][CREATURE_BOUNDED]["strength"][key][BOUNDED],
                MIX_BOUNDED: found["variants"][MIX_BOUNDED]["strength"][key][
                    MIX_BOUNDED
                ],
                LISTED_RESCUED: found["variants"][LISTED_RESCUED]["strength"][key][
                    LISTED_RESCUED
                ],
                CREATURE_BOUNDED: found["variants"][CREATURE_BOUNDED]["strength"][key][
                    CREATURE_BOUNDED
                ],
            }
            out.append((key, label, found["seeds"], ref, vals))
    return out


def bounds(source):
    fig, ax, text = canvas(
        "01    /    CREATURE STRENGTH ON BOTH SETS OF NEW DRAFTS",
        "Bounding Mix and rescuing fallbacks cuts both remaining tails",
        "Rate per 100 Mix-rewritten paragraphs (top) or creatures (bottom three)",
    )

    def x(value):
        return 42 + value * 36 / TOP

    for i in range(5):
        v = i * TOP / 4
        ax.plot([x(v)] * 2, [15, 69], color=TRACK, lw=1)
        text(x(v), 71.5, f"{v:g}", 10, MUTED, align="center")
    text(87, 71.5, "Bounded", 10, MUTED, align="right")
    text(96, 71.5, "Both", 10, MUTED, align="right")

    found = rows(source)
    step = 46 / len(found)
    gap = 2.0
    for i, (_, label, seeds, ref, vals) in enumerate(found):
        group = i // 2
        at = 66 - step * i - gap * group
        if i % 2 == 0:
            text(4, at, label, 10.5, INK, True)
        text(39.5, at, f"{seeds[0]} to {seeds[1]}", 9, MUTED, align="right")
        pts = [
            vals[BOUNDED],
            vals[MIX_BOUNDED],
            vals[LISTED_RESCUED],
            vals[CREATURE_BOUNDED],
        ]
        if ref is not None:
            pts.append(ref)
        ax.plot([x(min(pts)), x(max(pts))], [at, at], color=TRACK, lw=3)
        if ref is not None:
            ax.scatter(x(ref), at, s=36, marker="s", color=OLD, zorder=3)
        ax.scatter(
            x(vals[BOUNDED]),
            at,
            s=40,
            marker="D",
            facecolor="none",
            edgecolor=MUTED,
            lw=1.4,
            zorder=4,
        )
        ax.scatter(x(vals[MIX_BOUNDED]), at, s=38, marker="^", color=WARN, zorder=5)
        ax.scatter(x(vals[LISTED_RESCUED]), at, s=38, marker="v", color=MID, zorder=6)
        ax.scatter(
            x(vals[CREATURE_BOUNDED]), at, s=46, marker="o", color=NEW, zorder=7
        )
        text(87, at, f"{vals[BOUNDED]:.2f}", 10, MUTED, align="right")
        text(96, at, f"{vals[CREATURE_BOUNDED]:.2f}", 10, INK, True, "right")

    ax.scatter(5, 9.0, s=40, marker="s", color=OLD)
    text(7, 9.0, "2016–2023 print", 9.5, MUTED)
    ax.scatter(25, 9.0, s=40, marker="D", facecolor="none", edgecolor=MUTED, lw=1.4)
    text(27, 9.0, "Bounded", 9.5, MUTED)
    ax.scatter(40, 9.0, s=40, marker="^", color=WARN)
    text(42, 9.0, "Mix bounded", 9.5, MUTED)
    ax.scatter(59, 9.0, s=40, marker="v", color=MID)
    text(61, 9.0, "Listed rescued", 9.5, MUTED)
    ax.scatter(80, 9.0, s=46, marker="o", color=NEW)
    text(82, 9.0, "Both", 9.5, MUTED)
    text(
        4,
        3,
        "Expected mana value from the fixed color_power_v2 model at 1/1 or redrawn starting body."
        " Print has no Mix-rewritten tail.",
        9.5,
        MUTED,
    )
    return fig


def kinds(source):
    found = source["sets"][SHOWN]
    low, high = found["seeds"]
    return changed(
        {
            "kinds": found["variants"][CREATURE_BOUNDED]["kinds"],
            "listed": found["variants"][CREATURE_BOUNDED]["listed"],
            "samples": {"matched": found["matched"]},
        },
        (PAIRED, CREATURE_BOUNDED),
        f"02    /    WHAT CREATURES DO, NEW DRAFTS OF SEEDS {low} TO {high}",
        "Bounding both sources keeps the census intact",
        ("Paired", "Both"),
        ("Listed effects from fixed templates", "Creature-bounded draw", 66),
    )


def figures(out):
    out.mkdir(parents=True, exist_ok=True)
    source = json.loads((ROOT / SAVED).read_bytes())
    made = [
        out / "creature-strength-bounds.png",
        out / "creature-strength-kinds.png",
    ]
    bounds(source).savefig(made[0])
    kinds(source).savefig(made[1])
    return made


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "docs/distributions")
    figures(parser.parse_args().out)
