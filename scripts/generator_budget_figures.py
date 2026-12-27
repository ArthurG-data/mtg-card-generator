"""Review charts rebuilt from the whole-set generator comparison."""

from scripts.affordability_figures import JOINT
from scripts.draw_figures import INK, MUTED, TRACK, canvas
from scripts.draw_selection_figures import bar
from scripts.gap_figures import OLD, THIRD, legend

METHODS = (
    (INK, "printed", "Printed"),
    (OLD, "current", "Current method"),
    (JOINT, "budget_2024", "Budget"),
)


def mana(data):
    fig, ax, text = canvas(
        "01    /    BODY SIZE BY MANA COST",
        "Both methods stay close to printed sizes up to 6 mana",
        "Average power + toughness, common and uncommon. Printed cards are from 2024 to June 2025.",
    )
    legend(ax, text, [(c, label, 18) for c, _, label in METHODS])
    base, scale = 20, 2.9
    for tick in (0, 5, 10):
        y = base + scale * tick
        ax.plot([8, 96], [y, y], color=TRACK if tick else INK, lw=1, zorder=0)
        text(6.5, y, tick, 9, MUTED, align="right")
    for i in range(7):
        cost, x = str(i + 1), 9.5 + 12.4 * i
        for j, (color, key, _) in enumerate(METHODS):
            value = data["mana"][key][cost]["mean"]
            left = x + 3.4 * j
            bar(ax, left, base + scale * value / 2, 3, scale * value, color)
            text(
                left + 1.5,
                base + scale * value + 2.5,
                f"{value:.1f}",
                8,
                INK,
                align="center",
            )
        text(x + 4.9, 15, "7+" if i == 6 else cost, 10, INK, align="center")
        text(
            x + 4.9,
            11,
            data["mana"]["printed"][cost]["cards"],
            9,
            MUTED,
            align="center",
        )
    text(6.5, 15, "Mana", 9, MUTED, align="right")
    text(6.5, 11, "Printed", 9, MUTED, align="right")
    text(
        4,
        4.5,
        "This budget only knew cards printed before 2024. Generated sets hold more 8+ mana creatures than printed ones.",
        10,
        MUTED,
    )
    return fig


def bodies(data):
    fig, ax, text = canvas(
        "02    /    DO SIMILAR CARDS GET SIMILAR BODIES?",
        "Budgets come closer to unseen 2024–25 cards",
        "Average distance in power + toughness, matched on mana, flying and amount of other text. Shorter is better.",
    )
    for start, builder, label, y0 in (
        ("2024", "budget_2024", "Cards from 2024 on", 63),
        ("2020", "budget_2020", "Cards from 2020 on", 35),
    ):
        rows = data["matched"][start]
        text(4, y0, label, 11, INK, True)
        text(4, y0 - 6, f"Budget knew cards before {start}", 9, MUTED)
        for i, (name, key, color) in enumerate(
            (
                ("Current method", "current", OLD),
                ("Budget", builder, JOINT),
                ("Chance alone", "floor", THIRD),
            )
        ):
            y, value = y0 - 7 * i, rows[key]["distance"]
            text(45, y, name, 10, INK, align="right")
            bar(ax, 47, y, 42, 4, TRACK)
            bar(ax, 47, y, 42 * value / 0.6, 4, color)
            text(96, y, f"{value:.2f}", 11, INK, True, "right")
    late, early = (data["advantage"][k]["distance"] for k in ("2024", "2020"))
    text(
        4,
        10,
        "Gain and 90% range: "
        + ", ".join(
            f"{r['value']:.2f} ({r['range_90'][0]:+.2f} to {r['range_90'][1]:+.2f}) {k}"
            for r, k in ((late, "from 2024"), (early, "from 2020"))
        )
        + ".",
        10,
        INK,
    )
    text(
        4,
        4.5,
        "The current method learned from 2024–25 cards, so it has already seen the later group.",
        10,
        MUTED,
    )
    return fig


def flying(data):
    fig, ax, text = canvas(
        "03    /    WHAT DOES FLYING COST?",
        "Budgets charge about what printed cards pay",
        "Power + toughness given up by flying creatures at the same mana value, from two to five mana",
    )
    for i, (color, key, label) in enumerate(METHODS):
        r = data["effects"]["flying"][key]
        y, value = 58 - 14 * i, -r["value"]
        hi, lo = (-v for v in r["range_90"])
        text(4, y, label, 12, INK, key == "budget_2024")
        bar(ax, 28, y, 58, 6, TRACK)
        bar(ax, 28, y, 58 * value / 1.4, 6, color)
        ax.plot(
            [28 + 58 * lo / 1.4, 28 + 58 * hi / 1.4], [y - 4.5] * 2, color=INK, lw=1.2
        )
        text(96, y, f"{value:.2f}", 13, INK, True, "right")
    text(4, 12, "The thin lines are 90% ranges from resampling whole sets.", 10, MUTED)
    text(
        4,
        6,
        "Flying creatures also differ in rules text, so this is a comparison and not a pure price.",
        10,
        MUTED,
    )
    return fig


def words(data):
    fig, ax, text = canvas(
        "04    /    THE NEXT GAP IS RULES TEXT",
        "Generated creatures say half as much",
        "Common and uncommon creatures. This is the same for both methods, because budgets only change bodies.",
    )
    for title, key, fmt, top, y0 in (
        ("Average words of other rules text", "words", "{:.0f}", 24, 58),
        ("Creatures with no other rules text", "no_text", "{:.0%}", 0.3, 32),
    ):
        text(4, y0 + 7, title, 11, INK, True)
        for i, (label, some, color) in enumerate(
            (("Printed", "printed", INK), ("Generated", "current", OLD))
        ):
            y, value = y0 - 7 * i, data["mix"][some][key]
            text(4, y, label, 10, INK)
            bar(ax, 24, y, 62, 4.4, TRACK)
            bar(ax, 24, y, 62 * value / top, 4.4, color)
            text(96, y, fmt.format(value), 12, INK, True, "right")
    text(
        4,
        8,
        "Priced abilities such as flying are not counted as other rules text.",
        10,
        MUTED,
    )
    return fig


def figures(data, directory):
    directory.mkdir(exist_ok=True, parents=True)
    for make in (mana, bodies, flying, words):
        make(data).savefig(directory / f"generator-{make.__name__}.png")
