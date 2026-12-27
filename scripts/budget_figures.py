"""Review charts rebuilt from the budget distribution study."""

from models.budget_curve import mass
from scripts.affordability_figures import INDEPENDENT, JOINT
from scripts.draw_figures import INK, MUTED, canvas
from scripts.draw_selection_figures import bar

THIRD = "#00B894"


def columns(
    ax, text, x, base, odds, lo, hi, color, *, step=4.4, tall=30, top=0.8, labels=True
):
    for i, k in enumerate(range(lo, hi + 1)):
        p = odds.get(k, 0)
        cx = x + i * step
        bar(ax, cx, base + tall * p / top / 2, step - 0.6, tall * p / top, color)
        text(cx + (step - 0.6) / 2, base - 3, k, 10, MUTED, align="center")
        if labels and p >= 0.015:
            text(
                cx + (step - 0.6) / 2,
                base + tall * p / top + 2.2,
                f"{p:.0%}",
                9,
                INK,
                align="center",
            )
    ax.plot([x - 0.5, x + (hi - lo + 1) * step], [base, base], color=MUTED, lw=0.8)


def pips(data):
    fig, ax, text = canvas(
        "01    /    BUDGET BY COLOURED PIPS",
        "What does two mana buy?",
        f"Forecast power + toughness for a {data['year']} common   •   fitted on {data['cards']} vanilla creatures",
    )
    for i, (cost, title) in enumerate(
        (
            ("{2}", "Artifact, {2}"),
            ("{1}{G}", "One pip, {1}{G}"),
            ("{G}{G}", "Two pips, {G}{G}"),
        )
    ):
        x = 4 + 32 * i
        f = data["examples"][cost]
        odds = {int(k): p for k, p in f["probabilities"].items()}
        text(x, 66, title, 12, INK, True)
        n = len(f["matches"])
        cards = "card" if n == 1 else "cards"
        text(x, 60, f"Average {f['mean']:.1f}", 10, INK)
        text(x, 12, f"{n} {cards} with this exact cost", 10, MUTED)
        columns(ax, text, x, 22, odds, 2, 7, JOINT)
    text(
        4,
        5,
        "Every column shows the chance of that total. Artifact bodies use the same curve with no coloured pips.",
        10,
        MUTED,
    )
    return fig


def shapes(data):
    n = data["curve_only"]["t5"]["n"]
    fig, ax, text = canvas(
        "02    /    CHOICE OF DISTRIBUTION",
        "Which shape predicts later cards best?",
        f"Curve alone on {n} vanillas from 2010–19, each forecast from earlier years. Lower error is better.",
    )
    for i, (shape, title, color) in enumerate(
        (
            ("poisson", "Poisson", INDEPENDENT),
            ("normal", "Rounded normal", THIRD),
            ("t5", "Rounded Student t", JOINT),
        )
    ):
        x = 4 + 32 * i
        r = data["curve_only"][shape]
        text(x, 66, title, 12, INK, True)
        text(x, 60, f"Error {r['crps']:.3f}", 11, INK, True)
        columns(
            ax,
            text,
            x,
            22,
            mass(5, 0.9, shape),
            1,
            10,
            color,
            step=2.7,
            top=0.62,
            labels=False,
        )
        text(
            x,
            12,
            f"80% range held {r['coverage']:.0%} of cards",
            10,
            MUTED,
        )
    text(
        4,
        5,
        "Shapes drawn for an average of 5 and, except for Poisson, a standard deviation of 0.9.",
        10,
        MUTED,
    )
    return fig


def factors(data):
    fig, ax, text = canvas(
        "03    /    WHAT MOVES THE BUDGET",
        "How much is each factor worth?",
        "Change in power + toughness with the other factors held fixed. Lines show 90% ranges from resampling sets.",
    )
    rows = data["factors"]
    colours = {"W": "White", "U": "Blue", "B": "Black", "R": "Red", "G": "Green"}

    def draw(x, zero, scale, names, width):
        ax.plot([zero, zero], [16, 58], color=MUTED, lw=0.8)
        for i, name in enumerate(names):
            y = 54 - 8.4 * i
            r = rows[name]
            low, high = (zero + scale * v for v in r["interval_90"])
            text(x, y, colours.get(name, name), 10, INK)
            ax.plot([low, high], [y, y], color=JOINT, lw=2.5, solid_capstyle="round")
            ax.plot([zero + scale * r["value"]], [y], "o", color=JOINT, ms=8)
            text(width, y, f"{r['value']:+.2f}", 11, INK, True, "right")

    text(4, 66, "Cost, rarity and age", 12, INK, True)
    draw(
        4,
        29,
        7,
        [
            "One more mana",
            "One more coloured pip",
            "Uncommon instead of common",
            "Ten years newer",
        ],
        52,
    )
    text(58, 66, "Colour, against the average colour", 12, INK, True)
    draw(58, 77, 14, sorted(colours, key=lambda c: -rows[c]["value"]), 96)
    text(
        4,
        10,
        "Colour effects are pulled towards zero, so their ranges look narrower than the evidence alone would allow.",
        10,
        MUTED,
    )
    text(4, 4.5, "Rare and mythic budgets are left to the set designer.", 10, MUTED)
    return fig


def check(data):
    cells, later = data["cells"], data["later"]
    n = sum(c["one_vanilla"]["printed"]["cards"] for c in cells)

    def seen(method, who):
        total = 0
        for c in cells:
            o = (
                c[method]["printed"]["outcomes"]
                if who == "printed"
                else c[method]["outcomes"]
            )
            total += c[method]["printed"]["cards"] * o.get("overspend", 0)
        return total / n

    fig, ax, text = canvas(
        "04    /    DOES IT HOLD UP?",
        "How often would the budget reject a real card?",
        "Share judged over budget. A useful rule fails random body and ability pairs more often than printed cards.",
    )
    methods = (
        ("one_vanilla", "One sampled vanilla"),
        ("sampled_budget", "One sampled budget"),
        ("budget_range", "Below the 90th percentile"),
    )
    panels = (
        (28, f"{n} commons the model has seen", seen),
        (
            65,
            f"{later['one_vanilla']['cards']} later commons, forecast blind",
            lambda m, who: later[m][who],
        ),
    )
    for dx, color, label in (
        (0, INK, "Printed cards"),
        (18, INDEPENDENT, "Random pairs"),
    ):
        bar(ax, 28 + dx, 66, 1.6, 3.2, color)
        text(30.5 + dx, 66, label, 10, MUTED)
    for x, title, get in panels:
        text(x, 58, title, 11, INK, True)
        for i, (method, label) in enumerate(methods):
            y = 48 - 13 * i
            if x == 28:
                text(4, y, label, 10, INK, True)
            for dy, who, color in ((2, "printed", INK), (-2, "random", INDEPENDENT)):
                share = get(method, who)
                bar(ax, x, y + dy, 25 * share / 0.6, 3.2, color)
                text(x + 1 + 25 * share / 0.6, y + dy, f"{share:.0%}", 10, INK)
    text(
        4,
        10,
        "Later cards use evidence from earlier years only. Half of the 30% comes from one cost, {1}{W}.",
        10,
        MUTED,
    )
    skipped = sum(later["skipped"].values())
    text(
        4,
        4.5,
        f"{skipped} later commons with no exact vanilla are left out so all three rules face the same cards.",
        10,
        MUTED,
    )
    return fig


def figures(data, directory):
    directory.mkdir(exist_ok=True, parents=True)
    for make in (pips, shapes, factors, check):
        make(data).savefig(directory / f"budget-{make.__name__}.png")
