"""Review charts rebuilt from the two-ability study."""

from matplotlib.patches import Rectangle

from models.joint_affordability import parts
from scripts.affordability_figures import ABILITY, BODY, INDEPENDENT, JOINT, NAMES
from scripts.draw_figures import INK, MUTED, TRACK, canvas
from scripts.draw_selection_figures import bar

LIGHT = "#B8A6F2"


def name(feature):
    names = [NAMES.get(a, a.capitalize()) for a in parts(feature)]
    return " + ".join([names[0], *(n.lower() for n in names[1:])])


def legend(ax, text, items, y, x=4):
    for color, label, width in items:
        bar(ax, x, y, 1.6, 3.2, color)
        text(x + 2.5, y, label, 10, MUTED)
        x += width


def cards(data):
    fig, ax, text = canvas(
        "01    /    TWO ABILITIES, ONE BUDGET",
        "Pay for the pair, spend the rest on the body",
        f"Six {data['sample_cost']} commons from seeds 1 to 6, not selected. Every card spends its whole budget.",
    )
    legend(ax, text, ((ABILITY, "Pair price", 18), (BODY, "Power + toughness", 0)), 66)
    unit = 3.1
    for i, s in enumerate(data["samples"]):
        x, y = 4 + 48 * (i % 2), 54 - 16 * (i // 2)
        ledger = s["card"]["ledger"]
        price, size = sum(ledger["ability_costs"].values()), sum(s["card"]["body"])
        power, toughness = s["card"]["body"]
        text(x, y + 3, f"{power}/{toughness} {name(s['feature'])}", 12, INK, True)
        text(x, y - 3, f"Budget {s['budget']}", 10, MUTED)
        for j in range(price + size):
            ax.add_patch(
                Rectangle(
                    (x + 12 + j * unit, y - 6),
                    unit - 0.4,
                    5.6,
                    fc=ABILITY if j < price else BODY,
                    ec="none",
                )
            )
    text(4, 5, "One block is one point of power or toughness.", 10, MUTED)
    return fig


def discount(data):
    fig, ax, text = canvas(
        "02    /    PRICE OF A PAIR",
        "Two abilities usually cost less than two single prices",
        f"Price in power + toughness for a three-mana common in {data['year']}",
    )
    legend(
        ax,
        text,
        (
            (ABILITY, "Paid separately, first ability", 33),
            (LIGHT, "Second ability", 19),
            (JOINT, "Paid as a pair", 0),
        ),
        66,
    )
    x0, scale = 34, 11.5
    pairs = sorted(data["discounts"].items(), key=lambda kv: -kv[1]["price"])
    for tick in range(5):
        ax.plot([x0 + scale * tick] * 2, [14, 62], color=TRACK, lw=1, zorder=0)
        text(x0 + scale * tick, 11, tick, 9, MUTED, align="center")
    for i, (feature, p) in enumerate(pairs):
        y = 59 - 5.9 * i
        text(4, y, name(feature), 10, INK)
        first, second = sorted(p["alone"].values(), key=lambda v: (v >= 0, -v))
        bar(ax, x0 + min(0, scale * first), y + 1.3, scale * abs(first), 2, ABILITY)
        bar(ax, x0 + scale * max(0, first), y + 1.3, scale * second, 2, LIGHT)
        bar(
            ax,
            x0 + min(0, scale * p["price"]),
            y - 1.3,
            scale * abs(p["price"]),
            2,
            JOINT,
        )
        total = first + second
        text(96, y, f"{total:.1f} → {p['price']:.1f}", 10, INK, True, "right")
    text(
        4,
        4.5,
        "Below zero, defender returns points. An ability that would return points without being a drawback counts as zero.",
        10,
        MUTED,
    )
    return fig


def forecast(data):
    fig, ax, text = canvas(
        "03    /    DOES IT PREDICT REAL CARDS?",
        "Pricing the pair beats adding two prices",
        "Average error in power + toughness for printed cards with two abilities. Lower is better.",
    )
    rows = (
        ("copy", "Copy a card at the same cost", INDEPENDENT),
        ("sum", "Two single prices added up", ABILITY),
        ("pair", "One price for the pair", JOINT),
    )
    for x, period, title in (
        (34, "2010s", "2010–19"),
        (68, "2020_onward", "2020 to June 2025"),
    ):
        r = data["comparison"][period]
        text(x, 66, title, 12, INK, True)
        text(x, 60, f"{r['n']} cards", 10, MUTED)
        for i, (key, label, color) in enumerate(rows):
            y = 50 - 12 * i
            if x == 34:
                text(4, y, label, 10, INK, key == "pair")
            bar(ax, x, y, 22, 4, TRACK)
            bar(ax, x, y, 22 * min(1, r[key]["crps"]), 4, color)
            text(x + 28, y, f"{r[key]['crps']:.2f}", 11, INK, True, "right")
    miss = data["comparison"]["2020_onward"]["pair"]["error"]
    text(
        4,
        13,
        f"Recent pairs are still {miss:.1f} points larger than forecast on average.",
        10,
        INK,
    )
    text(
        4,
        6,
        "Every forecast uses earlier years only. No setting was tuned on pairs. Error is the mean CRPS.",
        10,
        MUTED,
    )
    return fig


def mix(data):
    fig, ax, text = canvas(
        "04    /    ABILITIES PER CARD",
        "The builder keeps the requested share of two-ability cards",
        "The request copies printed cards without other rules text. Averaged equally over 25 mana costs per rarity.",
    )
    shades = ((BODY, "No ability"), (ABILITY, "One ability"), (JOINT, "Two abilities"))
    legend(ax, text, [(c, n, 18) for c, n in shades], 66)
    for k, rarity in enumerate(("common", "uncommon")):
        r = data["finished"][rarity]
        top = 58 - 24 * k
        text(4, top, rarity.capitalize(), 12, INK, True)
        for i, (key, label) in enumerate(
            (("requested", "Requested mix"), ("finished", "Finished cards"))
        ):
            y, x = top - 6.5 - 6.5 * i, 28
            text(4, y, label, 10, INK, key == "finished")
            for (color, _), share in zip(shades, r[key], strict=True):
                bar(ax, x, y, max(0, 68 * share - 0.4), 4.6, color)
                text(x + 34 * share, y, f"{share:.0%}", 10, "white", True, "center")
                x += 68 * share
    built = {k: data["finished"][k]["built"] for k in ("common", "uncommon")}
    text(
        4,
        5,
        f"The builder finishes {built['common']:.1%} of common and {built['uncommon']:.1%} of uncommon requests.",
        10,
        MUTED,
    )
    return fig


def figures(data, directory):
    directory.mkdir(exist_ok=True, parents=True)
    for make in (cards, discount, forecast, mix):
        make(data).savefig(directory / f"pairs-{make.__name__}.png")
