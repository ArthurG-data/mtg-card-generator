"""Measure three-color draft preferences and index historical mechanical links."""

import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from generation.archetype_planner import GUILD_PAIRS
from models.color_model import format_color_key
from models.limited_atlas import load_atlas, training_pool
from models.synergy import SNAPSHOT, TRIPLES, connections, roles, subpairs
from scripts.color_evidence import save
from scripts.fit_draft_quality import MIN_OWNERS, bounds, identities, key, read_counts


def routes(path):
    totals = Counter()
    by_base = defaultdict(Counter)
    with path.open() as fp:
        for r in csv.DictReader(fp):
            base, splash, n = r["pair"], r["splash"], int(r["decks"])
            group = format_color_key(base + splash)
            if not splash:
                totals[group] += n
            elif len(base) == 2 and len(splash) == 1 and group in TRIPLES:
                by_base[group][base] += n
    return totals, by_base


def test_home(obs, cost, triple, fold):
    """Compare against every castable constituent pair, including the strongest."""
    n, y = obs.get((triple, fold), (0, 0))[:2]
    if n < MIN_OWNERS:
        return None
    low = bounds(y, n)[0]
    record = {"owned": n, "used": y, "rate": round(y / n, 5)}
    if cost == triple:
        return dict(record, kind="gold", passed=low > 0.5)
    baselines = {}
    for p in subpairs(triple):
        if set(cost) <= set(p):
            m, z = obs.get((p, fold), (0, 0))[:2]
            if m < MIN_OWNERS:
                return None
            baselines[p] = [m, z]
    if not baselines:
        return None
    gap = min(y / n - z / m for m, z in baselines.values())
    return dict(
        record,
        kind="preference",
        pairs=baselines,
        gap_pp=round(100 * gap, 2),
        passed=gap >= 0.10
        and all(low > bounds(z, m)[1] for m, z in baselines.values()),
    )


def signatures(cards, groups):
    """Replicated keyword density against other unsplashed triples in the same set."""
    sizes = Counter()
    with groups.open() as f:
        for r in csv.DictReader(f):
            if r["pair"] in TRIPLES:
                sizes[r["pair"], int(r["fold"])] += int(r["decks"])
    densities = defaultdict(Counter)
    for counts, markers in cards:
        for (group, fold), (_, used, *_) in counts.items():
            if group in TRIPLES and used:
                for marker in markers:
                    densities[marker][group, fold] += used
    result = defaultdict(list)
    for group in TRIPLES:
        for marker, counts in densities.items():
            for fold in (0, 1):
                n = sizes[group, fold]
                m = sum(sizes[g, fold] for g in TRIPLES if g != group)
                if n < 100 or m < 100:
                    break
                rate = counts[group, fold] / n
                other = sum(counts[g, fold] for g in TRIPLES if g != group) / m
                if rate < 0.25 or rate - other < 0.15 or rate < 1.5 * other:
                    break
            else:
                result[group].append(
                    {
                        "marker": marker,
                        "decks": n,
                        "other_decks": m,
                        "per_deck": round(rate, 3),
                        "other": round(other, 3),
                    }
                )
        result[group].sort(key=lambda r: (r["other"] - r["per_deck"], r["marker"]))
    return result


def build(atlas, pools, out, snapshot):
    raw = json.loads((atlas / "input/tagged.json").read_bytes())
    products = {}
    triples, tests, edges, nodes, markers_out = [], [], [], [], []
    for code in training_pool(load_atlas()):
        path = pools / f"{code}.csv"
        obs = read_counts(path) if path.exists() else {}
        totals, splashes = routes(path.with_suffix(".routes.csv")) if obs else ({}, {})
        ids = identities(atlas, code)
        graph = []
        cards = []
        marker_cards = []
        mana = set()
        for c in raw[code]:
            if (
                c["src"] != code
                or c["rarity"] not in ("common", "uncommon")
                or "Land" in c["front"]
            ):
                continue
            name = c["name"]
            cost = c["color"].replace("C", "")
            if len(cost) > 3:
                continue
            a, b = roles(c["text"], c["kw"], c["front"] + c["subs"], c["power"])
            if a or b:
                graph.append([name, cost, a, b])
                nodes.append(
                    {
                        "code": code,
                        "card": name,
                        "color": cost or "C",
                        "enables": " | ".join(a),
                        "rewards": " | ".join(b),
                    }
                )
            counts = obs.get(key(name)) or obs.get(key(name.split(" // ")[0]))
            if counts:
                markers = set(c["kw"]) | (
                    set(c["tags"])
                    & {
                        "Counters +1",
                        "Graveyard setup",
                        "Creature sacrifice",
                        "Token making",
                        "Artifact sacrifice",
                        "Food source",
                        "Clue source",
                        "Energy gain",
                        "Spells matter",
                        "Land arrival",
                        "Face up",
                    }
                )
                marker_cards.append((counts, markers))
            if (
                set(c["tags"]) & {"Any-color mana", "Treasure source"}
                or "basic land card" in c["text"]
                or any(k.endswith("cycling") and k != "Cycling" for k in c["kw"])
            ):
                mana.add(name)
            eligible = (
                ids.get(c["scry"]) == c["color"]
                and "/" not in c["cost"]
                and "Lesson" not in c["subs"]
            )
            cards.append((name, cost, counts if eligible else None))
        themes = (
            signatures(marker_cards, path.with_suffix(".groups.csv")) if obs else {}
        )
        products[code] = {"nodes": graph, "triples": {}}
        for colors in (*GUILD_PAIRS, *TRIPLES):
            for mechanic, e in connections(graph, colors).items():
                edges.append(
                    dict(
                        code=code,
                        colors=colors,
                        mechanic=mechanic,
                        **{k: v for k, v in e.items() if k != "example"},
                        source=e["example"][0],
                        payoff=e["example"][1],
                    )
                )
        for triple, label in TRIPLES.items():
            markers_out.extend(
                {"code": code, "triple": triple, **r} for r in themes.get(triple, [])
            )
            gold = []
            evidence = []
            tested = Counter()
            for name, cost, counts in cards:
                if not set(cost) <= set(triple):
                    continue
                if cost == triple:
                    gold.append(name)
                if not counts:
                    continue
                a, b = [test_home(counts, cost, triple, i) for i in (0, 1)]
                if not a or not b:
                    continue
                tested[a["kind"]] += 1
                if not a["passed"]:
                    continue
                b["mana_support"] = name in mana
                tests.append(
                    {
                        "code": code,
                        "triple": triple,
                        "card": name,
                        "color": cost or "C",
                        "kind": a["kind"],
                        "mana_support": name in mana,
                        "train_rate": a["rate"],
                        "train_gap_pp": a.get("gap_pp"),
                        "owned": b["owned"],
                        "used": b["used"],
                        "rate": b["rate"],
                        "gap_pp": b.get("gap_pp"),
                        "pairs": json.dumps(b.get("pairs", {})),
                        "repeated": b["passed"],
                    }
                )
                if b.pop("passed"):
                    evidence.append(dict(card=name, color=cost or "C", **b))
            base = {k: splashes[triple][k] for k in subpairs(triple)} if obs else None
            n = totals[triple] if obs else None
            products[code]["triples"][triple] = {
                "name": label,
                "gold": gold,
                "decks": n,
                "splash_bases": base,
                "signatures": themes.get(triple, []),
                "tested": dict(tested),
                "evidence": evidence,
            }
            triples.append(
                {
                    "code": code,
                    "triple": triple,
                    "name": label,
                    "decks": n,
                    "splashes": sum(base.values()) if obs else None,
                    "splash_bases": " | ".join(
                        f"{k} + {next(x for x in triple if x not in k)} ({v})"
                        for k, v in base.items()
                    )
                    if base
                    else "",
                    "signatures": " | ".join(
                        r["marker"] for r in themes.get(triple, [])
                    ),
                    "gold": " | ".join(gold),
                    "tested_gold": tested["gold"] if obs else None,
                    "tested_preferences": tested["preference"] if obs else None,
                    "repeated_gold": " | ".join(
                        r["card"] for r in evidence if r["kind"] == "gold"
                    ),
                    "mana_support": " | ".join(
                        r["card"]
                        for r in evidence
                        if r["kind"] == "preference" and r["mana_support"]
                    ),
                    "preferences": " | ".join(
                        r["card"]
                        for r in evidence
                        if r["kind"] == "preference" and not r["mana_support"]
                    ),
                }
            )
    out.mkdir(exist_ok=True, parents=True)
    for name, rows in [
        ("triples", triples),
        ("tests", tests),
        ("signatures", markers_out),
        ("links", edges),
        ("nodes", nodes),
    ]:
        if rows:
            save(out / f"{name}.csv", rows)
        print(name, len(rows))
    print(Counter((t["kind"], t["repeated"]) for t in tests))
    snapshot.write_text(
        json.dumps(products, ensure_ascii=False, separators=(",", ":")) + "\n"
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ["atlas", "pools", "out"]:
        p.add_argument(k, type=Path)
    p.add_argument("--snapshot", type=Path, default=SNAPSHOT)
    build(**vars(p.parse_args()))
