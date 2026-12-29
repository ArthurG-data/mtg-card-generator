"""Rebuild the figures of the confirmation on new drafts from the committed audit."""

import argparse
import json
from pathlib import Path

from scripts.audit_paragraph_bank import MOVED
from scripts.draw_figures import INK, MUTED, NEW, TRACK, canvas
from scripts.paragraph_bank_figures import changed, label, signed

ROOT = Path(__file__).resolve().parents[1]
PAIR = ("bank", "paired")
ROWS = 6
SHOWN = 0.05
LOW, HIGH = -2, 4


def kinds(source):
    return changed(
        source,
        PAIR,
        "01    /    WHAT CREATURES WITHOUT A LISTED EFFECT DO, NEW DRAFTS",
        "Every criterion holds again on drafts not used before",
        ("Before", "Paired"),
        ("The generator's triggers, bank fills", "Drawn from print, weighted", 66),
    )


def others(source):
    """Kinds the allowance applies to, furthest from print first."""
    decision = source["decision"]
    skipped = {*decision["targets"], decision["steady"]["kind"]}
    found = {k: v for k, v in source["beside"].items() if k not in skipped}
    return sorted(
        (
            k
            for k, v in found.items()
            if len(v) == 2 and max(abs(side["away"]) for side in v.values()) >= SHOWN
        ),
        key=lambda k: -max(side["away"] for side in found[k].values()),
    )[:ROWS]


def away(source):
    first, second = (source["seeds"][key] for key in ("first", "second"))
    fig, ax, text = canvas(
        "02    /    DISTANCE MOVED AWAY FROM PRINT, BOTH SETS OF DRAFTS",
        "On new drafts no kind moves more than 0.5 away from print",
        "Creatures per 100 further from print than the bank variant, for the kinds the"
        " allowance applies to",
    )

    def x(value):
        return 44 + (min(max(value, LOW), HIGH) - LOW) * 42 / (HIGH - LOW)

    for value in range(LOW, HIGH + 1):
        ax.plot([x(value)] * 2, [15, 69], color=TRACK, lw=1)
        text(x(value), 71.5, signed(value) if value else "0", 10, MUTED, align="center")
    ax.plot([x(MOVED)] * 2, [15, 69], color=INK, lw=1.4, ls=(0, (4, 3)))
    text(96, 71.5, "Seeds", 10, MUTED, align="right")
    names = others(source)
    step = min(5.3, 51 / len(names))
    for i, name in enumerate(names):
        at = 66 - step * i
        one, two = (source["beside"][name][key] for key in ("first", "second"))
        text(4, at, label(name), 11, INK, True)
        low, high = sorted((one["away"], two["away"]))
        ax.plot([x(low), x(high)], [at, at], color=TRACK, lw=3)
        ax.scatter(
            x(one["away"]),
            at,
            s=44,
            marker="D",
            facecolor="none",
            edgecolor=MUTED,
            lw=1.4,
            zorder=4,
        )
        ax.scatter(x(two["away"]), at, s=50, marker="o", color=NEW, zorder=5)
        text(
            96,
            at,
            f"{signed(one['away'])}  {signed(two['away'])}",
            10,
            INK if max(one["away"], two["away"]) > MOVED else MUTED,
            max(one["away"], two["away"]) > MOVED,
            "right",
        )
    ax.scatter(5, 8.5, s=44, marker="D", facecolor="none", edgecolor=MUTED, lw=1.4)
    text(7, 8.5, f"Seeds {first[0]} to {first[1]}", 10, MUTED)
    ax.scatter(27, 8.5, s=50, marker="o", color=NEW)
    text(29, 8.5, f"Seeds {second[0]} to {second[1]}, not used before", 10, MUTED)
    ax.plot([62, 66], [8.5, 8.5], color=INK, lw=1.4, ls=(0, (4, 3)))
    text(67, 8.5, f"Allowance of {MOVED:g}", 10, MUTED)
    text(
        4,
        3,
        "Positive is further from print than before the draw. Right: both sets of"
        " drafts. Bold is over the allowance.",
        10,
        MUTED,
    )
    return fig


def figures(out):
    out.mkdir(parents=True, exist_ok=True)
    source = json.loads((ROOT / "data/pair_weights_confirmation_v1.json").read_bytes())
    made = []
    for name, draw in [("kinds", kinds), ("away", away)]:
        made.append(out / f"pair-weights-confirmation-{name}.png")
        draw(source).savefig(made[-1])
    return made


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "docs/distributions")
    figures(parser.parse_args().out)
