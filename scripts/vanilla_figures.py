"""Offline review figures for the vanilla and timing comparisons."""

from statistics import mean

from scripts.draw_figures import INK, MUTED, NEW, OLD, TRACK, canvas
from scripts.draw_selection_figures import bar


def baseline(data):
    counts = data["vanilla_rarity"]
    fig, ax, text = canvas(
        "01    /    VANILLA CREATURES",
        "What does the mana cost buy?",
        f"{sum(counts.values())} original designs    •    "
        + "    /    ".join(
            f"{counts[r]} {r}" for r in ("common", "uncommon", "rare", "mythic")
        ),
    )
    text(4, 65, "Common bodies with one coloured pip", 12, INK, True)
    text(4, 58, "Mana", 10, MUTED)
    text(12, 58, "Mean power + toughness", 10, MUTED)
    text(46, 58, "Cards", 10, MUTED, align="right")
    for mv in range(1, 6):
        pts = [
            sum(c["pt"])
            for c in data["cards"].values()
            if c["kind"] == "vanilla"
            and c["mv"] == mv
            and c["rarity"] == "common"
            and len(c["pips"]) == 1
        ]
        y = 51 - (mv - 1) * 8
        text(6, y, mv, 12, INK, True)
        value = mean(pts)
        bar(ax, 12, y, 24, 4, TRACK)
        bar(ax, 12, y, value * 2.4, 4, NEW)
        text(37, y, f"{value:.1f}", 11, INK, True)
        text(46, y, len(pts), 11, MUTED, align="right")
    ax.plot([50, 50], [14, 67], color=TRACK)
    text(54, 65, "Change one feature at fixed mana", 12, INK, True)
    text(54, 58, "Matched comparison", 10, MUTED)
    text(85, 58, "Δ P+T", 10, MUTED, align="right")
    text(96, 58, "Groups", 10, MUTED, align="right")
    for i, (key, label) in enumerate(
        [
            ("second_pip", "Second pip, same colour"),
            ("uncommon", "Uncommon vs common"),
            ("rare", "Rare vs common"),
            ("mythic", "Mythic vs common"),
        ]
    ):
        r = data["comparisons"][key]["same_family"]
        y = 51 - i * 8
        text(54, y, label, 10.5)
        text(85, y, f"{r['mean']:+.2f}" if r["groups"] else "—", 11, NEW, True, "right")
        text(96, y, r["groups"], 11, MUTED, align="right")
    text(54, 16, "—   No comparable common body", 10, MUTED)
    text(
        4,
        6,
        "Left groups colours and products together. Right matches colour, card types and product family.",
        10,
        MUTED,
    )
    return fig


def tradeoffs(data):
    fig, ax, text = canvas(
        "02    /    CREATURE COMPONENTS",
        "Two ways to measure the same trade-off",
        "Each row changes one feature. Negative values indicate a larger body or a cheaper spell.",
    )
    text(4, 66, "Feature added", 11, INK, True)
    for x, title in [
        (29, "P+T given up at fixed mana"),
        (65, "Mana added at fixed P/T"),
    ]:
        text(x, 66, title, 11, INK, True)
        text(x + 30, 60, "Groups", 9, MUTED, align="right")
        ax.plot([x + 8, x + 8], [11, 59], color=OLD, lw=0.8)
    rows = [
        ("draw", "Draw one on entry"),
        ("flying_draw", "Draw on a flyer"),
        ("flying", "Flying"),
        ("trample", "Trample"),
        ("lifelink", "Lifelink"),
        ("reach", "Reach"),
        ("haste", "Haste"),
        ("vigilance", "Vigilance"),
        ("defender", "Defender"),
        ("draw_loss", "Lose 1 life with draw"),
    ]
    for i, (key, label) in enumerate(rows):
        y = 56 - i * 4.8
        text(4, y, label, 10.5, INK, i == 0)
        for x, axis, scale in [(29, "stats", 3.8), (65, "mana", 5.6)]:
            r = data["comparisons"][f"{key}_{axis}"]["same_family"]
            v = r["mean"]
            if v is not None:
                bar(ax, x + 8, y, v * scale, 2.5, NEW if v >= 0 else OLD)
            text(
                x + 25, y, f"{v:+.2f}" if v is not None else "—", 10, INK, True, "right"
            )
            text(x + 30, y, r["groups"], 10, MUTED, align="right")
    text(
        4,
        5,
        "The columns use different matches. Never add them together. A dash means no match.",
        10,
        MUTED,
    )
    return fig


def timing(data):
    results = data["comparisons"]["instant"]
    report = results["same_family"]
    recent = results["within_5_years"]
    values = report["group_means"]
    fig, ax, text = canvas(
        "03    /    INSTANT VS SORCERY",
        "What does instant timing cost?",
        f"{report['matched']} of {report['eligible']:,} instants matched {report['controls']} sorceries on full rules, coloured pips, rarity and product family.",
    )
    text(4, 65, "Mana difference by matched group", 12, INK, True)
    for i, (label, count) in enumerate(
        [
            ("Instant costs less", sum(x < 0 for x in values)),
            ("Same mean cost", values.count(0)),
            ("Instant costs more", sum(x > 0 for x in values)),
        ]
    ):
        y = 53 - i * 11
        text(4, y, label, 11)
        bar(ax, 25, y, 24, 5, TRACK)
        bar(ax, 25, y, 24 * count / len(values), 5, NEW if i == 2 else OLD)
        text(51, y, f"{count} / {len(values)}", 11, INK, True)
    text(63, 65, "Mean extra mana", 12, INK, True)
    text(63, 53, f"{report['mean']:+.2f}", 22, NEW, True)
    text(75, 53, "all matched groups", 10, MUTED)
    text(63, 41, f"{recent['mean']:+.2f}", 18, INK, True)
    text(75, 41, f"{recent['groups']} groups within 5 years", 10, MUTED)
    lo, hi = report["leave_one_set_out"]
    text(63, 30, f"{lo:+.2f} to {hi:+.2f} leaving out one set", 10, MUTED)
    ax.plot([4, 96], [22, 22], color=TRACK)
    text(4, 15, "Example pairs, sorcery → instant", 10, INK, True)
    for x, instant in [(4, "Spin Out"), (36, "Deadly Derision"), (70, "Cruel Truths")]:
        a, _b, d = next(
            pair
            for group in report["matches"]
            for pair in group
            if data["cards"][pair[1]]["name"] == instant
        )
        text(x, 7, f"{data['cards'][a]['name']} → {instant}  ({d:+})", 9.5, MUTED)
    return fig


def reprints(data):
    panel = data["reprints"]
    total = sum(r["total"] for r in panel["all"])
    down = sum(r["down"] for r in panel["all"])
    fig, ax, text = canvas(
        "04    /    REPRINTS OVER TIME",
        "Same card, different rarity",
        f"{len(panel['histories']):,} designs with multiple printings    •    {down:,} downshifts in {total:,} consecutive observed pairs",
    )
    text(4, 66, "Core sets and expansions only", 12, INK, True)
    text(4, 59, "Later printing", 10, MUTED)
    eras = [
        ("before_2010", "Before 2010"),
        ("2010s", "2010–19"),
        ("2020_onward", "2020–Jun 2025"),
    ]
    for i, (period, label) in enumerate(eras):
        y = 51 - 9 * i
        text(4, y, label, 11)
        matrices = [r["matrix"] for r in panel["regular"] if r["era"] == period]
        for x, source, target in [(22, "rare", "uncommon"), (61, "uncommon", "common")]:
            if not i:
                text(x, 59, f"{source.capitalize()} → {target}", 10, MUTED)
            n = sum(sum(m[source].values()) for m in matrices)
            k = sum(m[source][target] for m in matrices)
            bar(ax, x, y, 16, 4, TRACK)
            bar(ax, x, y, 16 * k / n / 0.2, 4, NEW if x == 22 else OLD)
            text(x + 17, y, f"{k / n:.1%}", 11, INK, True)
            text(x + 25, y, f"{k} / {n}", 10, MUTED)
    ax.plot([4, 96], [26, 26], color=TRACK)
    text(4, 19, "Direct rare → common moves across all product families", 11, INK, True)
    for x, family, label in [
        (4, "masters", "Masters"),
        (26, "draft_innovation", "Draft innovation"),
        (55, "core", "Core"),
        (74, "expansion", "Expansion"),
    ]:
        count = sum(
            r["matrix"]["rare"]["common"] for r in panel["all"] if r["family"] == family
        )
        text(x, 10, f"{label}   {count}", 11, MUTED)
    return fig


def figures(data, directory):
    directory.mkdir(exist_ok=True, parents=True)
    for make in (baseline, tradeoffs, timing, reprints):
        make(data).savefig(directory / f"vanilla-{make.__name__}.png")
