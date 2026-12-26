"""Review charts rebuilt from the temporal price snapshot."""

from models.temporal_prices import forecast
from scripts.draw_figures import INK, MUTED, NEW, OLD, TRACK, canvas
from scripts.draw_selection_figures import bar

LABELS = {
    "body": "Vanilla P+T",
    "stats": "P+T given up",
    "mana": "Extra mana",
    "timing": "Instant timing",
}


def distributions(data):
    fig, ax, text = canvas(
        "01    /    PRICE DISTRIBUTIONS",
        "What can the model sample?",
        "Common expansion cards   •   2026 forecast from development products through June 2025",
    )
    specs = [
        ("body", "vanilla", "Vanilla body for {1}{G}", "P+T"),
        ("stats", "draw", "Draw one on entry", "P+T given up"),
        ("timing", "instant", "Instant vs sorcery", "Extra mana"),
    ]
    for i, (axis, feature, title, unit) in enumerate(specs):
        x = 4 + 32 * i
        q = forecast(
            data,
            axis=axis,
            feature=feature,
            year=2026,
            seed=42,
            family="expansion",
            rarity="common",
            cost="{1}{G}" if i == 0 else None,
        )
        text(x, 65, title, 12, INK, True)
        text(x, 58, unit, 10, MUTED)
        for j, (v, p) in enumerate(q["probabilities"].items()):
            y = 50 - 7 * j
            text(x + 2, y, v, 11, INK, True, "right")
            bar(ax, x + 4, y, 16, 3.6, TRACK)
            bar(ax, x + 4, y, p * 16, 3.6, NEW)
            text(x + 27, y, f"{p:.1%}", 10, INK, align="right")
        count = q["observations"] if i == 0 else q["groups"]
        text(
            x,
            13,
            f"{count} " + ("reference cards" if i == 0 else "matched groups"),
            10,
            MUTED,
            True,
        )
    text(
        4,
        5,
        "Ability and timing prices pool exact comparisons across costs. Each column is a separate forecast.",
        10,
        MUTED,
    )
    return fig


def validation(data):
    fig, ax, text = canvas(
        "02    /    FORECASTS FOR 2020–JUNE 2025",
        "How much weight should older designs get?",
        "Half-lives chosen on 2010–19. Each forecast uses earlier years only. Lower CRPS means less error.",
    )
    for x, label in [
        (4, "Forecast"),
        (25, "Half-life"),
        (43, "Equal weights"),
        (61, "Selected"),
        (76, "Scored"),
        (90, "80% hit rate"),
    ]:
        text(x, 65, label, 10, MUTED, True, "left" if x == 4 else "center")
    for i, (axis, label) in enumerate(LABELS.items()):
        r = data["evaluation"][axis]
        half = data["fitted"][axis]["half_life"]
        y = 55 - i * 10
        text(4, y, label, 11, INK, True)
        text(25, y, f"{half} years" if half else "No decay", 10, INK, align="center")
        for x, key, color in [(43, "uniform", OLD), (61, "weighted", NEW)]:
            loss = r[key]["crps"]
            bar(ax, x - 7, y - 3, 14, 1.3, TRACK)
            bar(ax, x - 7, y - 3, 14 * loss / 0.75, 1.3, color)
            text(x, y + 1, f"{loss:.3f}", 11, color, True, "center")
        text(
            76,
            y,
            f"{r['weighted']['n']} / {data['eligible'][axis]}",
            11,
            INK,
            align="center",
        )
        text(90, y, f"{r['weighted']['coverage']:.1%}", 11, INK, True, "center")
    text(
        4,
        13,
        "Scored cases need earlier evidence. Component cases also need an earlier card for comparison.",
        10,
        MUTED,
    )
    text(
        4,
        6,
        "Hit rate measures how often payments fell inside the predicted middle 80%, averaging within cases.",
        10,
        MUTED,
    )
    return fig


def packages(data):
    fig, ax, text = canvas(
        "03    /    EXISTING ABILITIES",
        "Does matching the other keywords help?",
        "Same 2020–25 test cases in both runs. Lower CRPS is better. The model changes one feature at a time.",
    )
    for i, axis in enumerate(("stats", "mana")):
        x = 4 + 48 * i
        r = data["evaluation"][axis]
        text(x, 64, f"{LABELS[axis]}   ·   {r['plain']['n']} cases", 12, INK, True)
        for j, (key, label, color) in enumerate(
            [
                ("plain", "Vanilla only", OLD),
                ("with_packages_on_common", "Also match\nother abilities", NEW),
            ]
        ):
            y = 52 - 13 * j
            val = r[key]["crps"]
            text(x, y, label, 10, INK)
            bar(ax, x + 15, y, 21, 4, TRACK)
            bar(ax, x + 15, y, 21 * val / 0.75, 4, color)
            text(x + 43, y, f"{val:.3f}", 11, color, True, "right")
        low, high = r["package_improvement_range"]
        text(x, 26, f"Error reduction    {low:.3f} to {high:.3f}", 11, INK, True)
    ax.plot([4, 96], [20, 20], color=TRACK)
    text(
        4,
        13,
        "Ranges omit one test product at a time, keeping the original forecasts fixed.",
        10,
        MUTED,
    )
    text(
        4,
        6,
        "One additional mana case could only be priced with other abilities included. It is excluded above.",
        10,
        MUTED,
    )
    return fig


def figures(data, directory):
    directory.mkdir(exist_ok=True, parents=True)
    for make in (distributions, validation, packages):
        make(data).savefig(directory / f"prices-{make.__name__}.png")
