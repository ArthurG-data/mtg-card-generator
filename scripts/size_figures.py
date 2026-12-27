"""Review charts rebuilt from the year-aware size study."""

import json
from pathlib import Path

from scripts.affordability_figures import INDEPENDENT, JOINT, NAMES
from scripts.draw_figures import INK, MUTED, TRACK, canvas
from scripts.draw_selection_figures import bar

ROOT = Path(__file__).resolve().parents[1]
TESTED = ROOT / "data/creature_size_reserved_v1.json"
THIRD = "#00B894"


def name(ability):
    return NAMES.get(ability, ability.capitalize())


def prices(data):
    fig, ax, text = canvas(
        "01    /    PRICE BY YEAR",
        "What does each ability cost, and when?",
        "Power + toughness given up by a three-mana common. Shading is the 90% range from resampling sets.",
    )
    years = data["years"]
    order = sorted(
        data["prices"], key=lambda f: -data["prices"][f]["change_since_2005"]
    )
    low, high, tall, wide = -1, 3, 14, 19
    for i, f in enumerate(order):
        p = data["prices"][f]
        clear = p["change_range_90"][0] * p["change_range_90"][1] > 0
        x, y = 5 + 24 * (i % 4), 44 - 30 * (i // 4)

        def px(year, x=x):
            return x + wide * (year - years[0]) / (years[-1] - years[0])

        def py(value, y=y):
            return y + tall * (value - low) / (high - low)

        color = JOINT if clear else MUTED
        text(x, y + 20.5, name(f), 11, INK, True)
        change = (
            f"{p['change_since_2005']:+.1f} since 2005" if clear else "No clear change"
        )
        text(x, y + 16.5, change, 10, INK if clear else MUTED)
        for tick in (0, 2):
            ax.plot([x, x + wide], [py(tick)] * 2, color=TRACK, lw=1, zorder=0)
            text(x - 0.8, py(tick), tick, 9, MUTED, align="right")
        xs = [px(v) for v in years]
        ax.fill_between(
            xs,
            [py(max(low, v)) for v in p["low"]],
            [py(min(high, v)) for v in p["high"]],
            color=color,
            alpha=0.18,
            lw=0,
        )
        ax.plot(xs, [py(v) for v in p["price"]], color=color, lw=2)
        text(x, y - 1.5, years[0], 9, MUTED)
        text(x + wide, y - 1.5, years[-1], 9, MUTED, align="right")
    text(
        4,
        3.5,
        "Blue: the range for the change excludes zero. Grey: no clear change. Below zero, creatures with the ability are larger.",
        10,
        MUTED,
    )
    return fig


def gains(data):
    tested = json.loads(TESTED.read_bytes())
    fig, ax, text = canvas(
        "02    /    DOES THE YEAR HELP?",
        "Following the year predicts new cards better",
        "Error removed on creatures with an ability, each forecast from earlier years. Lines are 90% ranges.",
    )
    periods = (
        ("2010–19, used to choose", data["gains"]["2010s"], MUTED),
        ("2020 to June 2025", data["gains"]["2020_onward"], JOINT),
        ("Reserved sets, opened once", tested["gains"], THIRD),
    )
    rows = (
        ("ability_prices_fixed", "Only ability prices follow the year"),
        ("everything_fixed", "Budget and prices follow the year"),
    )
    x0, scale = 40, 4.2

    for share in (0, 5, 10):
        ax.plot([x0 + scale * share] * 2, [16, 66], color=TRACK, lw=1, zorder=0)
        text(x0 + scale * share, 12.5, f"{share}%", 9, MUTED, align="center")
    for i, (key, title) in enumerate(rows):
        top = 66 - 27 * i
        text(4, top, title, 12, INK, True)
        for j, (label, r, color) in enumerate(periods):
            y = top - 6 - 5.5 * j
            g = r[key]
            lo, mid, hi = (
                100 * v / g["error"]
                for v in (g["range_90"][0], g["gain"], g["range_90"][1])
            )
            text(4, y, label, 10, INK)
            text(37, y, f"{r['cards']} cards", 9, MUTED, align="right")
            ax.plot([x0 + scale * lo, x0 + scale * hi], [y, y], color=color, lw=2)
            ax.plot([x0 + scale * mid], [y], "o", color=color, ms=9, mec="#F8FAFC")
            text(96, y, f"{mid:.1f}%", 11, INK, True, "right")
    text(
        4,
        5,
        "The three reserved sets are Edge of Eternities, Spider-Man and Avatar. Three sets give only a rough range.",
        10,
        MUTED,
    )
    return fig


def forecast(data):
    fig, ax, text = canvas(
        "03    /    AGAINST THE EARLIER METHODS",
        "Smaller errors on recent cards, no loss on older ones",
        "Average error in power + toughness for simple printed cards. Lower is better.",
    )
    rows = (
        ("copy", "Copy a card at the same cost", INDEPENDENT),
        ("fixed", "Previous budget and prices", MUTED),
        ("yearly", "Year-aware model", JOINT),
    )
    for k, (group, title) in enumerate(
        (("ability", "One ability"), ("plain", "No ability"))
    ):
        top = 60 - 25 * k
        text(4, top, title, 12, INK, True)
        for x, period, label in (
            (34, "2010s", "2010–19"),
            (68, "2020_onward", "2020 to June 2025"),
        ):
            r = data["comparison"][period][group]
            if not k:
                text(x, 67, label, 12, INK, True)
            text(x, top, f"{r['n']} cards", 10, MUTED)
            for i, (key, method, color) in enumerate(rows):
                y = top - 5.5 - 5 * i
                if x == 34:
                    text(4, y, method, 10, INK, key == "yearly")
                bar(ax, x, y, 22, 3, TRACK)
                bar(ax, x, y, 22 * r[key]["crps"], 3, color)
                text(
                    x + 28,
                    y,
                    f"{r[key]['crps']:.2f}",
                    11,
                    INK,
                    key == "yearly",
                    "right",
                )
    text(
        4,
        5,
        "The recent groups are small and had been inspected before. Error is the mean CRPS.",
        10,
        MUTED,
    )
    return fig


def finished(data):
    fig, ax, text = canvas(
        "04    /    CARDS THE BUILDER CAN FINISH",
        "Uncommon creatures can now be priced",
        "Share of requested cards that get a price and a legal body, averaged over the study's mana costs",
    )
    for k, rarity in enumerate(("common", "uncommon")):
        top = 58 - 25 * k
        text(4, top, rarity.capitalize(), 12, INK, True)
        for i, (key, label, color) in enumerate(
            (
                ("fixed", "Exact matched pairs", MUTED),
                ("yearly", "Year-aware model", JOINT),
            )
        ):
            y = top - 6 - 6 * i
            share = data["finished"][rarity][key]
            text(4, y, label, 10, INK, key == "yearly")
            bar(ax, 30, y, 56, 3.6, TRACK)
            bar(ax, 30, y, 56 * share, 3.6, color)
            text(96, y, f"{share:.1%}", 11, INK, key == "yearly", "right")
    text(
        4,
        5,
        "The rest cannot pay for the ability, or the historical mix asked for two effects.",
        10,
        MUTED,
    )
    return fig


def figures(data, directory):
    directory.mkdir(exist_ok=True, parents=True)
    for make in (prices, gains, forecast, finished):
        make(data).savefig(directory / f"size-{make.__name__}.png")
