"""Review charts rebuilt from the size gap study."""

from scripts.affordability_figures import JOINT
from scripts.draw_figures import INK, MUTED, TRACK, canvas
from scripts.draw_selection_figures import bar

THIRD = "#00B894"
OLD = "#8A97A8"
METHODS = ((OLD, "first", "Before"), (JOINT, "current", "After"))


def legend(ax, text, items, y=66, x=4):
    for color, label, width in items:
        bar(ax, x, y, 1.6, 3.2, color)
        text(x + 2.5, y, label, 10, MUTED)
        x += width


def mana(data, reused):
    fig, ax, text = canvas(
        "01    /    THE GAP BY MANA COST",
        "The model lagged behind expensive creatures",
        "Average printed minus forecast power + toughness. Zero is a perfect average. Lines are 90% ranges.",
    )
    legend(ax, text, [(c, label, 12) for c, _, label in METHODS])
    panels = (
        ("2020 to June 2025", data["periods"]["2020_onward"]["by_mana"], 16),
        ("Three sets opened earlier", reused["by_mana"], 62),
    )
    scale, base = 32, 26
    for title, rows, x0 in panels:
        text(x0, 60, title, 12, INK, True)
        for tick in (0, 0.5):
            y = base + scale * tick
            ax.plot([x0, x0 + 34], [y, y], color=INK if not tick else TRACK, lw=1)
            text(x0 - 1.5, y, f"{tick:+.1f}" if tick else "0", 9, MUTED, align="right")
        for i, (cost, r) in enumerate(rows.items()):
            x = x0 + 1.5 + 6.8 * i
            for j, (color, key, _) in enumerate(METHODS):
                value = r[key]["value"] if isinstance(r[key], dict) else r[key]
                left = x + 2.4 * j
                low = base + min(0, scale * value)
                bar(
                    ax, left, low + abs(scale * value) / 2, 2, abs(scale * value), color
                )
                if isinstance(r[key], dict):
                    lo, hi = r[key]["range_90"]
                    ax.plot(
                        [left + 1] * 2,
                        [base + scale * lo, base + scale * hi],
                        color=INK,
                        lw=1,
                    )
            text(x + 2.2, 13, cost, 10, INK, align="center")
            cards = r["cards"] if "cards" in r else r["current"]["cards"]
            text(x + 2.2, 9.5, cards, 9, MUTED, align="center")
        text(x0 - 1.5, 13, "Mana", 9, MUTED, align="right")
        text(x0 - 1.5, 9.5, "Cards", 9, MUTED, align="right")
    text(
        4,
        4,
        "The three opened sets had already been used for one test, and each group there is small.",
        10,
        MUTED,
    )
    return fig


def years(data, reused):
    fig, ax, text = canvas(
        "02    /    THE GAP BY YEAR",
        "Whole years swing up and down",
        "Average printed minus forecast power + toughness for all creatures of a year, forecast from earlier years",
    )
    x0, base, scale = 10, 36, 48
    for tick in (-0.4, -0.2, 0, 0.2, 0.4):
        y = base + scale * tick
        ax.plot([x0, 96], [y, y], color=TRACK if tick else INK, lw=1, zorder=0)
        text(x0 - 1.5, y, f"{tick:+.1f}" if tick else "0", 9, MUTED, align="right")
    rows = sorted(data["years"].items())
    for i, (year, r) in enumerate(rows):
        x = x0 + 1 + 5.3 * i
        value = scale * r["current"]
        bar(ax, x, base + value / 2, 3.8, abs(value), JOINT)
        text(x + 1.9, 11.5, year, 9, MUTED, align="center")
    average = data["periods"]["2020_onward"]["average"]["current"]
    lo, hi = average["range_90"]
    text(
        4,
        4.5,
        f"Since 2020 the average gap is {average['value']:+.2f}, with a 90% range of {lo:+.2f} to {hi:+.2f} from resampling years.",
        10,
        INK,
    )
    return fig


def floor(data, reused):
    t = data["twins"]
    fig, ax, text = canvas(
        "03    /    HOW GOOD CAN IT GET?",
        "Part of the miss is chance, part is still the model",
        f"Typical miss in power + toughness on {t['cards']} simple creatures that have a near-identical printed twin",
    )
    rows = (
        ("Forecast from the model", "current", JOINT),
        ("Spread between printed twins", "floor", THIRD),
    )
    for i, (label, key, color) in enumerate(rows):
        y = 55 - 11 * i
        text(4, y, label, 11, INK, key == "current")
        bar(ax, 34, y, 54, 5, TRACK)
        bar(ax, 34, y, 54 * t[key], 5, color)
        text(96, y, f"{t[key]:.2f}", 12, INK, True, "right")
    text(
        4,
        34,
        "Twins share a cost, a rarity and all abilities, and were printed within five years of each other.",
        10,
        MUTED,
    )
    text(4, 25, "Average miss on all creatures, 2010–19", 11, INK, True)
    miss = data["periods"]["2010s"]["absolute_miss"]["current"]
    for i, (label, key) in enumerate(
        (
            ("Only priced abilities", "without_text"),
            ("With other rules text", "with_text"),
        )
    ):
        y = 18 - 6.5 * i
        text(4, y, label, 10, INK)
        bar(ax, 34, y, 54, 3.6, TRACK)
        bar(ax, 34, y, 54 * miss[key], 3.6, JOINT)
        text(96, y, f"{miss[key]:.2f}", 11, INK, True, "right")
    text(
        4,
        4.5,
        "The model sees only the length of other rules text, not what it does.",
        10,
        MUTED,
    )
    return fig


def figures(data, reused, directory):
    directory.mkdir(exist_ok=True, parents=True)
    for make in (mana, years, floor):
        make(data, reused).savefig(directory / f"gap-{make.__name__}.png")
