"""Rebuild the figures of the listed draw from the committed audits."""

import argparse
import json
from pathlib import Path

from scripts.audit_listed_effects import FULL, PAIRED, TARGETS
from scripts.draw_figures import INK, MUTED, NEW, OLD, TRACK, canvas
from scripts.paragraph_bank_figures import changed

ROOT = Path(__file__).resolve().parents[1]
FIRST = "data/listed_effects_v1.json"
AGAIN = "data/listed_effects_again_v1.json"
SHOWN = "third"
TOP = 40
NAMES = {
    TARGETS[0]: "Grow itself (counters)",
    TARGETS[1]: "Grow others (counters)",
    "sharing": "Shares a paragraph",
}


def kinds(again):
    found = again["sets"][SHOWN]
    source = {
        "kinds": found["variants"][FULL]["kinds"],
        "listed": found["variants"][FULL]["listed"],
        "samples": {"matched": found["matched"]},
    }
    low, high = found["seeds"]
    return changed(
        source,
        (PAIRED, FULL),
        f"01    /    WHAT CREATURES DO, NEW DRAFTS OF SEEDS {low} TO {high}",
        "Counters move to print's split between itself and others",
        ("Before", "Drawn"),
        ("Listed effects from fixed templates", "Listed effects drawn from print", 66),
    )


def rows(first, again):
    """Each measure on each set of drafts: seeds, print, before and after."""
    out = []
    for name in NAMES:
        for source in (first, again):
            for found in sorted(source["sets"].values(), key=lambda f: f["seeds"]):
                made = found["variants"][FULL]
                if name == "sharing":
                    share = made["sharing"]
                    values = source["printed_sharing"], share[PAIRED], share[FULL]
                else:
                    v = made["kinds"][name]
                    values = v["printed"], v[PAIRED], v[FULL]
                out.append((name, found["seeds"], *values))
    return out


def targets(first, again):
    fig, ax, text = canvas(
        "02    /    THE THREE MEASURES ON FOUR SETS OF DRAFTS",
        "The same change on every set of 40 drafts",
        "Common and uncommon creatures per 100, before and after the listed effects"
        " are drawn from print",
    )

    def x(value):
        return 38 + value * 38 / TOP

    for i in range(5):
        ax.plot([x(i * TOP / 4)] * 2, [15, 69], color=TRACK, lw=1)
        text(x(i * TOP / 4), 71.5, f"{i * TOP / 4:g}", 10, MUTED, align="center")
    text(86, 71.5, "Before", 10, MUTED, align="right")
    text(96, 71.5, "Drawn", 10, MUTED, align="right")
    found = rows(first, again)
    step = 49 / len(found)
    gap = 1.2
    for i, (name, seeds, printed, before, after) in enumerate(found):
        group = i // 4
        at = 65.5 - step * i - gap * group + gap
        if i % 4 == 0:
            text(4, at, NAMES[name], 11, INK, True)
        text(34.5, at, f"{seeds[0]} to {seeds[1]}", 9, MUTED, align="right")
        low, high = sorted((printed, before, after))[::2]
        ax.plot([x(low), x(high)], [at, at], color=TRACK, lw=3)
        ax.scatter(x(printed), at, s=40, marker="s", color=OLD, zorder=3)
        ax.scatter(
            x(before),
            at,
            s=38,
            marker="D",
            facecolor="none",
            edgecolor=MUTED,
            lw=1.4,
            zorder=4,
        )
        ax.scatter(x(after), at, s=44, marker="o", color=NEW, zorder=5)
        text(86, at, f"{before:.1f}", 10, MUTED, align="right")
        text(96, at, f"{after:.1f}", 10, INK, True, "right")
    ax.scatter(5, 8.5, s=46, marker="s", color=OLD)
    text(7, 8.5, "Printed, 2024 to June 2025", 10, MUTED)
    ax.scatter(31, 8.5, s=44, marker="D", facecolor="none", edgecolor=MUTED, lw=1.4)
    text(33, 8.5, "Listed effects from fixed templates", 10, MUTED)
    ax.scatter(66, 8.5, s=50, marker="o", color=NEW)
    text(68, 8.5, "Listed effects drawn from print", 10, MUTED)
    low, high = (
        again["sets"][SHOWN]["seeds"][0],
        max(found["seeds"][1] for found in again["sets"].values()),
    )
    text(
        4,
        3,
        f"Left: the seeds of each set of drafts. Seeds {low} to {high} were first"
        " generated for the second test. Sharing is within a set.",
        10,
        MUTED,
    )
    return fig


def figures(out):
    out.mkdir(parents=True, exist_ok=True)
    first = json.loads((ROOT / FIRST).read_bytes())
    again = json.loads((ROOT / AGAIN).read_bytes())
    made = [out / "listed-effects-kinds.png", out / "listed-effects-targets.png"]
    kinds(again).savefig(made[0])
    targets(first, again).savefig(made[1])
    return made


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "docs/distributions")
    figures(parser.parse_args().out)
