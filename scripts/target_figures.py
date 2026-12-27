"""Review charts rebuilt from the target budget study."""

from collections import Counter

from matplotlib.patches import Rectangle

from scripts.affordability_figures import ABILITY, BODY, INDEPENDENT, JOINT, NAMES
from scripts.draw_figures import INK, MUTED, TRACK, canvas
from scripts.draw_selection_figures import bar

THIRD = "#00B894"


def compared(data):
    return [c for c in data["cells"] if c["rarity"] == "common" and c["limit"]]


def average(cells, get):
    total = Counter()
    for c in cells:
        for k, v in get(c).items():
            total[k] += v / len(cells)
    return total


def legend(ax, text, items, y, x=4):
    for color, label, width in items:
        bar(ax, x, y, 1.6, 3.2, color)
        text(x + 2.5, y, label, 10, MUTED)
        x += width


def cards(data):
    fig, ax, text = canvas(
        "01    /    BUDGET AS A TARGET",
        "Pick the ability, pay for it, spend the rest on the body",
        "Six {1}{G} commons from seeds 1 to 6, not selected. Every card spends its whole budget.",
    )
    legend(
        ax, text, ((ABILITY, "Ability price", 20), (BODY, "Power + toughness", 0)), 66
    )
    unit = 5.2
    for i, s in enumerate(data["samples"]):
        x, y = 4 + 48 * (i % 2), 54 - 16 * (i // 2)
        card = s["card"]
        if card is None:
            text(x, y, f"{s['feature']}: {s['status']}", 12, INK, True)
            continue
        ledger = card["ledger"]
        price = sum(ledger["ability_costs"].values())
        size = sum(card["body"])
        name = "" if s["feature"] == "vanilla" else f" {s['feature']}"
        text(x, y + 1.5, f"{card['body'][0]}/{card['body'][1]}{name}", 12, INK, True)
        text(x, y - 4, f"Budget {s['budget']}", 10, MUTED)
        for j in range(price + size):
            ax.add_patch(
                Rectangle(
                    (x + 14 + j * unit, y - 4.5),
                    unit - 0.5,
                    8,
                    fc=ABILITY if j < price else BODY,
                    ec="none",
                )
            )
    text(4, 5, "One block is one point of power or toughness.", 10, MUTED)
    return fig


def mix(data):
    cells = compared(data)
    methods = (
        (INDEPENDENT, "Requested", lambda c: c["limit"]["independent"]["features"]),
        (JOINT, "Budget as a limit", lambda c: c["limit"]["joint"]["features"]),
        (THIRD, "Budget as a target", lambda c: c["target"]["built_mix"]),
    )
    shares = [average(cells, get) for *_, get in methods]
    fig, ax, text = canvas(
        "02    /    ABILITY MIX",
        "Does the set keep the abilities it asked for?",
        f"Share of finished cards by ability, averaged equally over {len(cells)} common costs",
    )
    legend(ax, text, [(c, n, 20) for c, n, _ in methods], 66)
    for i, f in enumerate(sorted(shares[0], key=shares[0].get, reverse=True)[:9]):
        y = 58 - 5.6 * i
        text(18, y, NAMES.get(f, f.capitalize()), 10, INK, align="right")
        for j, (color, *_) in enumerate(methods):
            bar(ax, 20, y + 1.5 - 1.5 * j, 48 * shares[j][f] / 0.75, 1.3, color)
        for x, share in zip((78, 87, 96), shares, strict=True):
            text(x, y, f"{share[f]:.1%}", 10, INK, x == 96, "right")
    status = average(cells, lambda c: c["target"]["status"])
    text(
        4,
        5,
        f"The target method finishes {status['built']:.0%} of cards. {status['cannot_pay']:.0%} cannot pay and {status['unsupported']:.0%} ask for two effects.",
        10,
        MUTED,
    )
    return fig


def forecast(data):
    fig, ax, text = canvas(
        "03    /    DOES IT PREDICT REAL CARDS?",
        "How large should a card with an ability be?",
        "Average error in power + toughness for printed cards with one ability. Lower is better.",
    )
    rows = (
        ("same_cost", "Copy a card at the same cost", INDEPENDENT),
        ("budget_only", "Budget, ability ignored", BODY),
        ("budget_minus_price", "Budget minus ability price", JOINT),
    )
    for x, period, title in (
        (34, "2010s", "2010–19"),
        (68, "2020_onward", "2020 to June 2025"),
    ):
        r = data["sizes"][period]
        text(x, 66, title, 12, INK, True)
        text(x, 60, f"{r['compared']} cards", 10, MUTED)
        for i, (name, label, color) in enumerate(rows):
            y = 50 - 12 * i
            if x == 34:
                text(4, y, label, 10, INK, name == "budget_minus_price")
            bar(ax, x, y, 22, 4, TRACK)
            bar(ax, x, y, 22 * r[name]["crps"], 4, color)
            text(x + 28, y, f"{r[name]['crps']:.2f}", 11, INK, True, "right")
    miss = data["sizes"]["2020_onward"]["budget_minus_price"]["mean_error"]
    text(
        4,
        13,
        f"Recent cards are {miss:.1f} points larger than budget minus price. Their abilities cost less than older cards suggest.",
        10,
        INK,
    )
    text(
        4,
        6,
        "Every forecast uses earlier years only. Error is the mean CRPS.",
        10,
        MUTED,
    )
    return fig


def shape(data):
    fig, ax, text = canvas(
        "04    /    BODY SHAPE",
        "Do the bodies suit their abilities?",
        "Power as a share of power + toughness. Printed commons against cards built at the same costs.",
    )
    legend(ax, text, ((INK, "Printed", 14), (JOINT, "Built", 0)), 66)
    rows = sorted(data["balance"].items(), key=lambda kv: kv[1]["printed"])
    x0, scale = 34, 130

    def at(share):
        return x0 + scale * (share - 0.25)

    for share in (0.3, 0.4, 0.5, 0.6):
        ax.plot([at(share)] * 2, [13, 60], color=TRACK, lw=1)
        text(at(share), 10, f"{share:.0%}", 9, MUTED, align="center")
    for i, (f, r) in enumerate(rows):
        y = 57 - 5.4 * i
        text(4, y, NAMES.get(f, f.capitalize()), 10, INK)
        noun = "card" if r["cards"] == 1 else "cards"
        text(29, y, f"{r['cards']} {noun}", 9, MUTED, align="right")
        ax.plot([at(r["printed"]), at(r["built"])], [y, y], color=TRACK, lw=3)
        ax.plot([at(r["printed"])], [y], "o", color=INK, ms=8, mec="#F8FAFC")
        ax.plot([at(r["built"])], [y], "o", color=JOINT, ms=8, mec="#F8FAFC")
        text(96, y, f"{r['printed']:.0%} → {r['built']:.0%}", 10, INK, align="right")
    text(
        4,
        4,
        "The printed cards also supplied the shapes, so this checks consistency rather than prediction.",
        10,
        MUTED,
    )
    return fig


def figures(data, directory):
    directory.mkdir(exist_ok=True, parents=True)
    for make in (cards, mix, forecast, shape):
        make(data).savefig(directory / f"target-{make.__name__}.png")
