"""Mana contrasts with the rest of the instructions held fixed."""

import itertools
import re
from collections import Counter, defaultdict
from statistics import mean

import numpy as np

from models.mana_layers import ability_text
from models.mechanics import normalize
from models.rules_core import NUMBERS, REMINDER
from scripts.effect_text import RULES

DRAW = re.compile(
    r"(?:^|(?<=\. )|(?<=\n))(?:when (?:this (?:aura|enchantment|creature)|~) enters, )?(?:you )?draw a card\.(?=\s|$)"
)


def skeletons(row):
    """Compare full text. Normalize whitespace and omit reminder text only."""
    text = row["text"]
    if row["host"] == "Creature":
        text = ability_text(text)
    text = "\n".join(
        " ".join(line.split())
        for line in REMINDER.sub("", normalize(text)).splitlines()
    ).strip()
    match = DRAW.search(text)
    if (
        text.count("draw a card") == 1
        and match
        and (row["host"] in ("Instant", "Sorcery") or match[0].startswith("when "))
    ):
        remaining = " ".join(DRAW.sub("", text).split())
        if remaining or row["host"] == "Creature":
            yield "add_draw", remaining, 1
    elif "draw" not in text:
        yield "add_draw", " ".join(text.split()), 0
    if row["host"] in ("Instant", "Sorcery"):
        yield "instant_minus_sorcery", text, int(row["host"] == "Instant")
    for family in ("damage", "shrink", "draw"):
        hits = list(RULES[family].finditer(text))
        if len(hits) != 1:
            continue
        m = hits[0]
        n = int(m["n"]) if m["n"].isdigit() else NUMBERS.get(m["n"])
        if not n or n > 7:
            continue
        if family == "shrink":
            if m["power"] != "-" + str(n):
                continue
            start = m.start("power")
        else:
            start = m.start("n")
        end = m.end() if family == "draw" else m.end("n")
        yield family + "_step", text[:start] + "#" + text[end:], n


def contrasts(rows):
    """Each group votes once. Average adjacent observed increments within group."""
    groups = defaultdict(lambda: defaultdict(list))
    for r in rows:
        for test, text, x in skeletons(r):
            host = "spell" if test == "instant_minus_sorcery" else r["host"]
            key = (test, host, text, r.get("pt"), r.get("frame", host))
            for level, context in (
                ("text", ()),
                ("color", (frozenset(r["pips"]),)),
                ("exact", (r["pips"], r["rarity"])),
            ):
                groups[level, key, context][x].append(r)
    votes = defaultdict(list)
    for (level, key, _), by in groups.items():
        test, host = key[:2]
        if len(by) < 2:
            continue
        costs = {x: mean(r["mv"] for r in by[x]) for x in by}
        levels = sorted(costs)
        slope = mean(
            (costs[b] - costs[a]) / (b - a) for a, b in itertools.pairwise(levels)
        )
        votes[test, host, level].append(
            {
                "mana": slope,
                "cards": {str(x): [r["name"] for r in by[x]] for x in levels},
            }
        )
    out = {}
    for (test, host, level), entries in votes.items():
        values = [r["mana"] for r in entries]
        out.setdefault(test, {}).setdefault(host, {})[level] = {
            "groups": len(values),
            "mean": mean(values),
            "quantiles": np.quantile(values, [0.1, 0.5, 0.9]).tolist(),
            "matches": entries,
        }
    return out


def spell_draw(matches):
    """Use only spell pairs to obtain an external distribution for a cantrip."""
    return [
        g["mana"]
        for h in ("Instant", "Sorcery")
        for g in matches.get("add_draw", {})
        .get(h, {})
        .get("exact", {})
        .get("matches", [])
    ]


def shift_draw(keyword, steps, pips):
    """Convolve each keyword forecast with observed increments at fixed colored pips."""
    if not steps:
        raise ValueError("Missing draw matches")
    support = np.arange(1, keyword.shape[-1] + 1)
    values = np.clip(support[:, None] + steps, max(1, len(pips)), len(support))
    # Split fractional increments linearly between the adjacent mana values.
    kernel = np.maximum(0, 1 - np.abs(values[:, :, None] - support)).mean(axis=1)
    return keyword @ kernel


def sensitivity(matches, rows):
    """Equal weight per matched group, also limiting pairs to nearby release years."""
    by_name = {r["name"]: r for r in rows}
    out = {}
    for test in ("add_draw", "instant_minus_sorcery"):
        samples = defaultdict(list)
        for host, levels in matches.get(test, {}).items():
            for group in levels.get("exact", {}).get("matches", []):
                a, b = ([by_name[n] for n in group["cards"][key]] for key in ("0", "1"))
                nearby = [
                    right["mv"] - left["mv"]
                    for left in a
                    for right in b
                    if abs(right["year"] - left["year"]) <= 5
                ]
                for label in (host, "all"):
                    samples[label, "full"].append(group["mana"])
                    if nearby:
                        samples[label, "five_years"].append(mean(nearby))
        out[test] = {}
        for (host, scope), values in samples.items():
            out[test].setdefault(host, {})[scope] = {
                "n": len(values),
                "mean": mean(values),
                "quantiles": np.quantile(values, [0.1, 0.5, 0.9]).tolist(),
                "histogram": dict(
                    sorted(Counter(str(round(v, 4)) for v in values).items())
                ),
            }
    return out
