"""Card-to-mechanic graphs shared by historical analysis and draft planning."""

from __future__ import annotations

import json
import re
from collections import defaultdict
from itertools import combinations
from pathlib import Path

from models.color_model import format_color_key, parse_color_key

SNAPSHOT = Path(__file__).resolve().parents[1] / "data/synergy_v1.json"
TRIPLES = {
    "WUB": "Esper",
    "UBR": "Grixis",
    "BRG": "Jund",
    "WRG": "Naya",
    "WUG": "Bant",
    "WBG": "Abzan",
    "WUR": "Jeskai",
    "UBG": "Sultai",
    "WBR": "Mardu",
    "URG": "Temur",
}


def subpairs(triple):
    return ["".join(pair) for pair in combinations(triple, 2)]


def roles(text, keywords, types, power):
    """Directed connections. A keyword alone is not generically both roles."""
    t = text.lower()
    kw, types = set(keywords), set(types)
    try:
        large = int(power) >= 4
    except (ValueError, TypeError):
        large = False
    sources, payoffs = [], []

    def link(name, makes, uses):
        if makes:
            sources.append(name)
        if uses:
            payoffs.append(name)

    def match(pattern):
        return re.search(pattern, t)

    link("Scry", match(r"\bscry \d"), "whenever you scry" in t)
    link(
        "Life gain",
        "Lifelink" in kw or match(r"\bgain (?:\d+|x|that much) life"),
        "whenever you gain life" in t,
    )
    link(
        "Graveyard",
        kw & {"Mill", "Surveil"} or match(r"\b(?:mill|surveil) \d|discard a card"),
        kw & {"Delve", "Renew", "Harmonize", "Escape", "Flashback", "Threshold"}
        or match(r"(?:cards? (?:from|in)|creature from) your graveyard"),
    )
    link(
        "Noncreature spells",
        bool(types & {"Sorcery", "Instant", "Artifact", "Enchantment", "Planeswalker"})
        and "Creature" not in types,
        "Prowess" in kw
        or match(r"whenever you cast (?:a noncreature|an instant or sorcery)"),
    )
    link(
        "Creature sacrifice",
        match(r"create [^.]*creature tokens?")
        or kw & {"Mobilize", "Amass", "Fabricate"},
        "Casualty" in kw
        or match(
            r"sacrifice (?:a|another) (?:artifact or )?creature|whenever you sacrifice"
        ),
    )
    link("Power 4+", large, "Ferocious" in kw or "power 4 or greater" in t)
    link(
        "Counters",
        kw & {"Outlast", "Endure", "Connive", "Bolster", "Adapt"}
        or match(r"(?:put|distribute|enters with) [^.]*\+1/\+1 counters?"),
        match(
            r"(?:with|has) (?:a |one or more )?\+1/\+1 counters? on|modified creatures you control"
        ),
    )
    link(
        "Artifacts",
        "Artifact" in types
        or match(r"create [^.]*(?:treasure|clue|food|artifact) tokens?")
        or "Investigate" in kw,
        match(
            r"(?:sacrifice (?:an|another) artifact|artifacts? you control|whenever (?:an|another) artifact|affinity for artifacts)"
        ),
    )
    link(
        "Face down",
        kw & {"Morph", "Megamorph", "Disguise", "Manifest", "Cloak"},
        match(r"face-down creatures you control|whenever [^.]*turned face up"),
    )
    link(
        "Dragons",
        "Dragon" in types,
        match(r"(?:behold a dragon|dragons? you control|dragon spells? you cast)"),
    )
    link(
        "Attack",
        "Haste" in kw or "Mobilize" in kw,
        "Raid" in kw or "if you attacked this turn" in t,
    )
    link("Energy", match(r"get(?:s)? \{e\}"), match(r"pay \{e\}"))
    return sources, payoffs


def connections(nodes, colors):
    """Project card → mechanic → distinct card paths onto a playable color subset."""
    links = defaultdict(lambda: [[], []])
    for name, cost, sources, payoffs in nodes:
        if not set(cost) <= set(colors):
            continue
        for side, roles_ in enumerate((sources, payoffs)):
            for role in roles_:
                links[role][side].append((name, cost))
    result = {}
    for role, (a, b) in links.items():
        edges = [(x, y) for x in a for y in b if x[0] != y[0]]
        if not edges:
            continue
        full = [(x, y) for x, y in edges if set(x[1] + y[1]) == set(colors)]
        x, y = (full or edges)[0]
        result[role] = {
            "enablers": len(a),
            "payoffs": len(b),
            "paths": len(edges),
            "all_colors_paths": len(full),
            "example": [x[0], y[0]],
        }
    return result


def load_graph():
    return json.loads(SNAPSHOT.read_bytes())


def color_weights(graph, profile, requested):
    """Use the same sampled product mix as the curve, plus one count per option."""
    keys = [format_color_key(parse_color_key(s.upper())) for s in requested]
    if any(k not in TRIPLES for k in keys) or len(set(keys)) != len(keys):
        raise ValueError("Supply distinct three-color combinations such as WBG WUR")
    weights = {
        k: 1
        + sum(
            w * len(graph[code]["triples"][k]["gold"])
            for code, w in profile["product_weights"].items()
        )
        for k in sorted(keys)
    }
    return {k: v / sum(weights.values()) for k, v in weights.items()}


def describe_graph(graph, references, pairs):
    result = {}
    for code in references:
        item = graph[code]
        result[code] = {
            "triples": item["triples"],
            "mechanics": {k: connections(item["nodes"], k) for k in (*pairs, *TRIPLES)},
        }
    return result


def generated_graph(cards, pairs):
    """Count possible mechanical links after synthesis without changing the draw."""
    nodes = []
    gold = {k: [] for k in TRIPLES}
    for r in cards.to_dict("records"):
        types = [r["primary_type"], *r["type_tags"]]
        if "Land" in types or r["rarity_name"] not in {"common", "uncommon"}:
            continue
        cost = format_color_key(r["colors"]).replace("C", "")
        if cost in gold:
            gold[cost].append(r["card_name"])
        sources, payoffs = roles(
            r["oracle_text"], r["keywords"], types + r["type_line"].split(), r["power"]
        )
        if sources or payoffs:
            nodes.append([r["card_name"], cost, sources, payoffs])
    return {
        "gold": gold,
        "mechanics": {k: connections(nodes, k) for k in (*pairs, *TRIPLES)},
    }
