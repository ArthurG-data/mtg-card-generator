"""Review charts rebuilt from the keyword price study."""

from scripts.affordability_figures import JOINT
from scripts.draw_figures import INK, MUTED, TRACK, canvas
from scripts.draw_selection_figures import bar
from scripts.gap_figures import OLD, THIRD

SHOWN = ("flying", "first strike", "lifelink", "flash", "vigilance", "reach")
SPOT = {"1-2": 1.5, "3": 3, "4": 4, "5+": 5.4}


def curves(data, table):
    fig, ax, text = canvas(
        "01    /    PRICE BY MANA COST",
        "Flying costs more on expensive creatures",
        "Power + toughness given up for a keyword. Dots are printed cards since 2005, with standard errors.",
    )
    width, height, scale = 25, 22, 5.6
    for i, name in enumerate(SHOWN):
        x0, y0 = 8 + 31 * (i % 3), 46 - 33 * (i // 3)
        curve, seen = data["curves"][name], data["observed"][name]

        def at(mv, value, x0=x0, y0=y0):
            return x0 + width * (mv - 1) / 5, y0 + 5 + scale * value

        text(x0, y0 + height + 1.5, name.capitalize(), 11, INK, True)
        for tick in (0, 1, 2):
            y = at(1, tick)[1]
            ax.plot(
                [x0, x0 + width], [y, y], color=TRACK if tick else INK, lw=1, zorder=0
            )
            text(x0 - 1.2, y, tick, 8, MUTED, align="right")
        low, high = zip(*curve["range_90"], strict=True)
        xs = [at(m, 0)[0] for m in range(1, 7)]
        ax.fill_between(
            xs,
            [at(1, v)[1] for v in low],
            [at(1, v)[1] for v in high],
            color=JOINT,
            alpha=0.18,
            lw=0,
        )
        ax.plot(xs, [at(1, v)[1] for v in curve["price"]], color=JOINT, lw=2.2)
        for band, spot in seen.items():
            x, y = at(SPOT[band], spot["price"])
            ax.plot(
                [x, x],
                [y - scale * spot["error"], y + scale * spot["error"]],
                color=INK,
                lw=1,
            )
            ax.plot([x], [y], "o", color=INK, ms=4.5)
        for m in (1, 3, 6):
            text(at(m, 0)[0], y0 - 0.5, m, 8, MUTED, align="center")
    text(
        4,
        5,
        "Blue is the price for 2026 with its 90% range. Dots average all years since 2005. Below: mana cost.",
        10,
        MUTED,
    )
    return fig


def accuracy(data, table):
    fig, ax, text = canvas(
        "02    /    DOES IT FORECAST BETTER?",
        "The gain is on creatures with a keyword",
        "Forecast error removed by letting prices change with mana cost. Thin lines are 90% ranges.",
    )
    rows = (
        ("Creatures with flying", "flying"),
        ("With any priced keyword", "with_keyword"),
        ("All creatures", "all"),
    )
    for i, (period, title, color) in enumerate(
        (
            ("2010s", "2010–19, used to choose", OLD),
            ("2020_onward", "2020 to June 2025", JOINT),
        )
    ):
        y0 = 62 - 29 * i
        text(4, y0 + 4, title, 11, INK, True)
        for j, (label, key) in enumerate(rows):
            r = data["periods"][period][key]["error_removed"]
            y, x = y0 - 3 - 7 * j, 36
            text(4, y, label, 10, INK)
            text(34, y, f"{r['cards']:,}", 9, MUTED, align="right")
            bar(ax, x, y, 50, 4, TRACK)
            bar(ax, x, y, 50 * r["value"] / 0.2, 4, color)
            lo, hi = r["range_90"]
            ax.plot(
                [x + 50 * lo / 0.2, x + 50 * hi / 0.2], [y - 2.8] * 2, color=INK, lw=1
            )
            text(96, y, f"{r['value']:.1%}", 11, INK, True, "right")
    text(4, 5, "The bars run from 0 to 20%.", 10, MUTED)
    return fig


def flying(data, table):
    fig, ax, text = canvas(
        "03    /    FLYING IN GENERATED SETS",
        "The new price follows printed flyers",
        "Power + toughness given up by flyers at the same mana value. Printed cards are from 2024 to June 2025.",
    )
    rows = (
        ("Printed cards", "printed", INK),
        ("Usual method", "current", OLD),
        ("Budget, one flat price", "flat", THIRD),
        ("Budget, price by mana", "by_mana", JOINT),
    )
    for i, (span, title) in enumerate((("1-3", "1 to 3 mana"), ("4+", "4 to 6 mana"))):
        y0 = 63 - 30 * i
        text(4, y0, title, 11, INK, True)
        for j, (label, key, color) in enumerate(rows):
            r = data["generated"]["flying"][key][span]
            y, x = y0 - 6 * j, 45
            text(43, y, label, 10, INK, key == "by_mana", "right")
            bar(ax, x, y, 43, 3.6, TRACK)
            bar(ax, x, y, 43 * r["gap"] / 1.7, 3.6, color)
            lo, hi = r["range_90"]
            ax.plot(
                [x + 43 * lo / 1.7, x + 43 * hi / 1.7], [y - 2.5] * 2, color=INK, lw=1
            )
            text(96, y, f"{r['gap']:.2f}", 11, INK, True, "right")
    text(
        4,
        5,
        "Both budgets only knew cards printed before 2024. There are 115 printed flyers here.",
        10,
        MUTED,
    )
    return fig


def kinds(data, table):
    fig, ax, text = canvas(
        "04    /    WHICH KEYWORDS ARE CLASSIC?",
        "Plain keywords first, numbers and costs later",
        "Keywords on common and uncommon creatures, from the database's keyword table",
    )
    rows = (
        ("Plain", "plain", "flying, trample, infect", JOINT),
        ("With a level", "level", "toxic 1, bushido 2, saddle 3", OLD),
        ("With a cost", "cost", "ward {2}, cycling {2}, kicker {4}", OLD),
        ("Labels", "ability word", "landfall, raid, delirium", OLD),
        ("Words in a sentence", "sentence", "scry 2, mill three cards", OLD),
    )
    total = {
        k: sum(v["creatures"] for v in table["keywords"].values() if v["kind"] == k)
        for _, k, _, _ in rows
    }
    top = max(total.values())
    for i, (label, kind, example, color) in enumerate(rows):
        y = 63 - 11.5 * i
        n = sum(v["kind"] == kind for v in table["keywords"].values())
        text(4, y + 1.6, label, 11, INK, kind == "plain")
        text(4, y - 2.6, example, 9, MUTED)
        bar(ax, 36, y, 40, 5, TRACK)
        bar(ax, 36, y, 40 * total[kind] / top, 5, color)
        text(96, y, f"{total[kind]:,} uses, {n} keywords", 10, INK, align="right")
    text(
        4,
        5,
        "The 14 keywords priced today account for most plain uses. A creature can have several keywords.",
        10,
        MUTED,
    )
    return fig


def figures(data, table, directory):
    directory.mkdir(exist_ok=True, parents=True)
    for make in (curves, accuracy, flying, kinds):
        make(data, table).savefig(directory / f"keyword-{make.__name__}.png")
