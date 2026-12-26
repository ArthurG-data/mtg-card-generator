"""Review charts rebuilt from the joint affordability study."""

from collections import Counter

from matplotlib.patches import Rectangle

from models.joint_affordability import design, prepare
from scripts.draw_figures import INK, MUTED, TRACK, canvas
from scripts.draw_selection_figures import bar

INDEPENDENT, JOINT = "#F47230", "#257DE0"
BODY, ABILITY = "#8A97A8", "#6A4CE2"
NAMES = {
    "vanilla": "No ability",
    "draw": "Draw on entry",
    "flying_draw": "Flying + draw",
    "draw_loss": "Draw + lose life",
}


def supported(data, rarity="common"):
    return [c for c in data["cells"] if c["rarity"] == rarity and c["outlook"]]


def average(cells, get):
    """Equal weight for every printed cost."""
    total = Counter()
    for c in cells:
        for k, v in get(c).items():
            total[k] += v / len(cells)
    return total


def features(cells, method, limit="none"):
    return average(cells, lambda c: c["outlook"][limit][method]["features"])


def expected(mass):
    return sum(float(k) * p for k, p in mass.items())


def printed(cells, limit="none"):
    """Weight every printed card equally, and random draws to the same costs."""
    real, random, n = Counter(), Counter(), 0
    for c in cells:
        o = c["outlook"][limit]
        size = o["printed"]["cards"]
        n += size
        for total, share in ((real, o["printed"]["outcomes"]), (random, o["outcomes"])):
            for k, v in share.items():
                total[k] += v * size
    return n, *({k: v / n for k, v in t.items()} for t in (real, random))


def key(ax, text, x, y):
    for dx, color, label in ((0, INDEPENDENT, "Independent"), (17, JOINT, "Joint")):
        bar(ax, x + dx, y, 1.6, 3.2, color)
        text(x + dx + 2.5, y, label, 10, MUTED)


def ledger(data, prices, designs):
    context = prepare(
        prices, designs, cost="{1}{G}", rarity="common", family="expansion", year=2026
    )
    r = design(context, 42)
    source = r["reference"]["draw"]
    fig, ax, text = canvas(
        "01    /    ONE CARD, ONE BUDGET",
        "What does a {1}{G} common buy?",
        f"Seed 42   •   reference {source['variant']}, {source['body'][0]}/{source['body'][1]}   •   both methods see the same budget and prices",
    )
    unit = 7.6
    for y, method, color in (
        (51, "independent", INDEPENDENT),
        (24, "joint", JOINT),
    ):
        p = r[method]
        entry = p["ledger"]
        budget = entry["starting_allowance"]
        cost = sum(entry["ability_costs"].values())
        size = sum(p["body"])
        bar(ax, 4, y + 9, 1.6, 3.2, color)
        text(6.5, y + 9, method.capitalize(), 12, INK, True)
        text(4, y + 2, f"{p['body'][0]}/{p['body'][1]} {p['feature']}", 14, INK, True)
        left = entry["remainder"]
        verdict = (
            f"{-left} P+T over budget"
            if left < 0
            else f"{left} P+T left"
            if left
            else "Spends exactly 5"
        )
        text(4, y - 5, verdict, 11, MUTED)
        for i in range(size + cost):
            ax.add_patch(
                Rectangle(
                    (31 + i * unit, y - 4),
                    unit - 0.5,
                    10,
                    fc=BODY if i < size else ABILITY,
                    ec="none",
                )
            )
        text(31, y + 9, f"Body {size}", 10, MUTED)
        text(
            31.7 + size * unit, y + 9, f"{p['feature'].capitalize()} {cost}", 10, MUTED
        )
        x = 31 + budget * unit - 0.25
        ax.plot([x, x], [y - 7, y + 12], color=INK, lw=1.6)
        text(x + 1, y - 6.5, f"Budget {budget}", 10, INK, True)
    text(
        4,
        7,
        "5 allowance + 0 bonus + 0 credits  =  power + toughness + ability cost + 0 rounding + remainder",
        10,
        MUTED,
    )
    return fig


def rejections(data):
    cells = supported(data)
    n, real, random = printed(cells)
    fig, ax, text = canvas(
        "02    /    OVERSPENDING",
        "How often does an unplanned card exceed its budget?",
        f"Common expansion creatures with one coloured symbol   •   {data['cards_per_cell']:,} seeded budgets per cost",
    )
    text(4, 66, "Independent draws over budget", 12, INK, True)
    index = {(c["colour"], c["mana_value"]): c for c in cells}
    for j in range(1, 6):
        text(9 + 9 * j, 59, j, 10, MUTED, True, "center")
    text(4, 59, "Mana value", 10, MUTED)
    for i, colour in enumerate("WUBRG"):
        y = 51 - 9 * i
        text(6, y, colour, 11, INK, True)
        for j in range(1, 6):
            x = 9 + 9 * j
            c = index.get((colour, j))
            if c is None:
                text(x, y, "no reference", 8, MUTED, align="center")
                continue
            share = c["outlook"]["none"]["outcomes"].get("overspend", 0)
            ax.add_patch(
                Rectangle(
                    (x - 4.2, y - 3.9), 8.4, 7.8, fc=JOINT, alpha=share * 0.9, ec="none"
                )
            )
            text(x, y, f"{share:.0%}", 11, INK, align="center")
    text(65, 66, "Would printed cards pass?", 12, INK, True)
    for y, label, share, color in (
        (50, "Independent draws", random["overspend"], INDEPENDENT),
        (33, f"{n} cards actually printed", real["overspend"], INK),
    ):
        text(65, y + 5, label, 10, INK)
        bar(ax, 65, y, 23, 3.6, TRACK)
        bar(ax, 65, y, 23 * share / 0.4, 3.6, color)
        text(96, y, f"{share:.0%}", 12, INK, True, "right")
    text(65, 23, "Share over budget. Scale ends at 40%.", 9, MUTED)
    text(65, 17, "Printed cards also set the prices.", 9, MUTED)
    text(
        4,
        5,
        "The reference is one sampled vanilla, so a strong printed card can exceed a weak reference.",
        10,
        MUTED,
    )
    return fig


def abilities(data):
    cells = supported(data)
    before, after = (features(cells, m) for m in ("independent", "joint"))
    fig, ax, text = canvas(
        "03    /    HIDDEN DESIGN CHANGE",
        "What disappears when unaffordable cards are rejected?",
        f"Share of cards by ability, averaged equally over {len(cells)} common costs   •   joint selection, any remainder",
    )
    key(ax, text, 62, 66)
    order = sorted(before, key=before.get, reverse=True)
    for i, f in enumerate(order):
        y = 58 - 4.6 * i
        text(24, y, NAMES.get(f, f.capitalize()), 10, INK, align="right")
        for dy, share, color in (
            (0.95, before[f], INDEPENDENT),
            (-0.95, after[f], JOINT),
        ):
            bar(ax, 26, y + dy, 50 * share / 0.75, 1.6, color)
        change = f"×{after[f] / before[f]:.2f}" if after[f] else "blocked"
        text(
            88,
            y,
            f"{before[f]:.1%}  →  {after[f]:.1%}",
            10,
            INK,
            True,
            "right",
        )
        text(96, y, change, 10, MUTED, align="right")
    text(
        4,
        4,
        "Two-effect designs cannot be priced here. Cards with unrecognized rules are outside this mix.",
        10,
        MUTED,
    )
    return fig


def bodies(data):
    cells = supported(data)
    example = next(c for c in cells if c["cost"] == "{1}{G}")
    fig, ax, text = canvas(
        "04    /    UNSPENT BUDGET",
        "Does a card have to spend everything?",
        "Requiring full spending enlarges bodies and rejects more combinations. Neither setting restores the ability mix.",
    )
    text(4, 66, "Power + toughness, {1}{G} common", 12, INK, True)
    series = (
        ("Independent", INDEPENDENT, example["outlook"]["none"]["independent"]),
        ("Joint, any remainder", JOINT, example["outlook"]["none"]["joint"]),
        ("Joint, spend it all", "#00B894", example["outlook"]["zero"]["joint"]),
    )
    totals = sorted({int(k) for *_, o in series for k in o["stats"]})
    for i, total in enumerate(totals):
        y = 51 - 10 * i
        text(6, y, total, 11, INK, True, "right")
        for j, (_, color, o) in enumerate(series):
            share = o["stats"].get(str(total), 0)
            dy = 2.7 - 2.7 * j
            bar(ax, 8, y + dy, 30 * share / 0.8, 2.2, color)
            text(9 + 30 * share / 0.8, y + dy, f"{share:.0%}", 8, INK)
    for j, (label, color, _) in enumerate(series):
        x = (4, 17, 34)[j]
        bar(ax, x, 59, 1.4, 2.6, color)
        text(x + 2, 59, label, 9, MUTED)
    text(55, 66, f"Average over {len(cells)} common costs", 12, INK, True)
    columns = (
        (71, "Combinations\nthat fit"),
        (80, "P+T"),
        (88, "Unspent"),
        (96, "No ability"),
    )
    for x, label in columns:
        text(x, 57, label, 9, MUTED, True, "right")
    base = average(
        cells, lambda c: {"v": expected(c["outlook"]["none"]["independent"]["stats"])}
    )["v"]
    rows = [
        (
            "Independent",
            [
                "—",
                f"{base:.2f}",
                "—",
                f"{features(cells, 'independent')['vanilla']:.0%}",
            ],
        )
    ]
    for name, label in (
        ("none", "Joint, any"),
        ("one", "Joint, ≤1 left"),
        ("zero", "Joint, 0 left"),
    ):
        o = average(
            cells,
            lambda c, name=name: {
                "fit": c["outlook"][name]["outcomes"]["accepted"],
                "stats": expected(c["outlook"][name]["joint"]["stats"]),
                "left": expected(c["outlook"][name]["joint"]["remainder"]),
                "vanilla": c["outlook"][name]["joint"]["features"]["vanilla"],
            },
        )
        rows.append(
            (
                label,
                [
                    f"{o['fit']:.0%}",
                    f"{o['stats']:.2f}",
                    f"{o['left']:.2f}",
                    f"{o['vanilla']:.0%}",
                ],
            )
        )
    for i, (label, values) in enumerate(rows):
        y = 46 - 9 * i
        ax.plot([55, 96], [y + 4.5, y + 4.5], color=TRACK, lw=1)
        text(55, y, label, 10, INK, True)
        for (x, _), value in zip(columns, values, strict=True):
            text(x, y, value, 11, INK, align="right")
    text(
        4,
        5,
        "Every cost has equal weight. The limit is a designer setting with no fitted default.",
        10,
        MUTED,
    )
    return fig


def groups(data):
    cells = supported(data)
    fig, ax, text = canvas(
        "05    /    COLOUR, COST AND RARITY",
        "Where does the shift appear, and where does evidence stop?",
        "Left and centre: share of common creatures with no ability. Right: costs with any vanilla reference.",
    )
    key(ax, text, 4, 66)
    panels = (
        (4, "By colour", "colour", list("WUBRG")),
        (37, "By mana value", "mana_value", list(range(1, 6))),
    )
    for x, title, field, values in panels:
        text(x, 58, title, 12, INK, True)
        for i, value in enumerate(values):
            y = 49 - 8.4 * i
            chosen = [c for c in cells if c[field] == value]
            text(x, y, value, 11, INK, True)
            for dy, method, color in (
                (1.6, "independent", INDEPENDENT),
                (-1.6, "joint", JOINT),
            ):
                share = features(chosen, method)["vanilla"]
                bar(ax, x + 4, y + dy, 18 * share, 2.6, color)
                text(x + 5 + 18 * share, y + dy, f"{share:.0%}", 9, INK)
    text(70, 58, "By rarity", 12, INK, True)
    for i, rarity in enumerate(("common", "uncommon", "rare", "mythic")):
        y = 47 - 10.5 * i
        everything = [c for c in data["cells"] if c["rarity"] == rarity]
        found = supported(data, rarity)
        text(70, y + 3.6, rarity.capitalize(), 10, INK)
        bar(ax, 70, y, 17, 2.6, TRACK)
        bar(ax, 70, y, 17 * len(found) / len(everything), 2.6, INK)
        text(96, y, f"{len(found)} / {len(everything)}", 11, INK, True, "right")
    blocked = average(
        supported(data, "uncommon"), lambda c: c["outlook"]["none"]["outcomes"]
    )["unpriced"]
    text(
        4,
        5,
        f"Both supported uncommon costs lack every ability price, blocking {blocked:.0%} of draws. Nothing is filled in.",
        10,
        MUTED,
    )
    return fig


def figures(data, prices, designs, directory):
    directory.mkdir(exist_ok=True, parents=True)
    ledger(data, prices, designs).savefig(directory / "affordability-ledger.png")
    for make in (rejections, abilities, bodies, groups):
        make(data).savefig(directory / f"affordability-{make.__name__}.png")
