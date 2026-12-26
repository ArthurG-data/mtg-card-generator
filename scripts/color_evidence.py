"""Compare printed color signals with color-pair preferences among drafters."""

import argparse
import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from generation.archetype_planner import GUILD_PAIRS
from models.limited_atlas import load_atlas, training_pool
from scripts.fit_draft_quality import bounds, identities, key, read_counts

# Subtypes and keywords retain set-specific mechanics. Exclude mechanical boilerplate.
SKIP = {
    "Creature",
    "Instant",
    "Enchantment",
    "Sorcery",
    "Land",
    "Artifact",
    "Reprint",
    "Multicolor",
    "Class bridge",
    "Kind · Human",
    "Kind · Wizard",
    "Kind · Soldier",
    "Artifact or enchantment",
    "Colorless nonland",
    "Two faces",
    "Legendary",
    "Kind · Warrior",
    "Kind · Rogue",
}


# Include payoffs that mention an action without carrying its keyword.
LINKS = {
    "Scry payoff": r"whenever you scry",
    "Card draw payoff": r"whenever you draw",
    "Sacrifice payoff": r"whenever you sacrifice",
    "Second spell": r"second spell",
    "Life gain payoff": r"whenever you gain life",
    "Vehicle": r"\bvehicles?\b",
    "Enchantment": r"\benchantments?\b",
    "Graveyard": r"\bgraveyards?\b",
    "Noncreature spells": r"noncreature spell",
    "Token payoff": r"whenever [^.,]*token",
    "Counters": r"\+1/\+1 counter",
    "Artifact": r"\bartifacts?\b",
    "Land arrival": r"land [^.,]*enters",
}


def motifs(card):
    result = {
        t.removeprefix("Ability · ") for t in card["tags"] if t.startswith("Ability · ")
    }
    result.update(t for t, p in LINKS.items() if re.search(p, card["text"]))
    return result


def compare(obs, color, pair, fold):
    pairs = ["".join(c for c in "WUBRG" if c in g) for g in GUILD_PAIRS if color in g]
    here = "".join(c for c in "WUBRG" if c in pair)
    n, y = obs.get((here, fold), (0, 0))[:2]
    others = [obs.get((p, fold), (0, 0)) for p in pairs if p != here]
    m = sum(item[0] for item in others)
    z = sum(item[1] for item in others)
    if n < 50 or m < 100:
        return None
    return {
        "owned": n,
        "used": y,
        "other_owned": m,
        "other_used": z,
        "rate": round(y / n, 5),
        "other_rate": round(z / m, 5),
        "gap_pp": round(100 * (y / n - z / m), 2),
        "separated": bounds(y, n)[0] > bounds(z, m)[1],
    }


def save(path, rows):
    with path.open("w", encoding="utf8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def build(atlas, pools, out, snapshot):
    raw = json.loads((atlas / "input/tagged.json").read_bytes())
    mono = {}
    sides = []
    signs = {}
    identity_rows = []
    observed = set()
    for code in training_pool(load_atlas()):
        path = pools / f"{code}.csv"
        counts = read_counts(path) if path.exists() else {}
        ids = identities(atlas, code)
        if counts:
            observed.add(code)
        for c in raw[code]:
            if c["src"] == code:
                identity_rows.append(
                    {
                        "code": code,
                        "name": c["name"],
                        "front": c["color"],
                        "color_identity": ids.get(c["scry"]),
                        "rarity": c["rarity"],
                    }
                )
        cards = [
            c
            for c in raw[code]
            if c["src"] == code
            and c["rarity"] in ("common", "uncommon")
            and "Land" not in c["front"]
        ]
        for color in "WUBRG":
            group = [c for c in cards if c["color"] == color]
            tags = Counter(t for c in group for t in c["tags"] if t not in SKIP)
            mono[code, color] = (len(group), tags)
        for pair in GUILD_PAIRS:
            signs[code, pair] = [
                c["name"]
                for c in cards
                if c["rarity"] == "uncommon" and set(c["color"]) == set(pair)
            ]
            if not counts:
                continue
            for color in pair:
                candidates = []
                for c in cards:
                    if c["color"] != color or ids.get(c["scry"]) != color:
                        continue
                    obs = counts.get(key(c["name"])) or counts.get(
                        key(c["name"].split(" // ")[0])
                    )
                    if not obs:
                        continue
                    train = compare(obs, color, pair, 0)
                    if train and train["gap_pp"] >= 10 and train["separated"]:
                        candidates.append((train["gap_pp"], c["name"], c, obs))
                if not candidates:
                    continue
                # Select exclusively in fold zero, then verify in the other drafts.
                gap, name, c, obs = max(candidates, key=lambda r: r[:2])
                test = compare(obs, color, pair, 1)
                if test is None:
                    continue
                sides.append(
                    dict(
                        code=code,
                        pair=pair,
                        color=color,
                        card=name,
                        train_gap_pp=gap,
                        **test,
                        repeated=bool(test["gap_pp"] >= 10 and test["separated"]),
                        motifs=" | ".join(sorted(motifs(c))),
                        markers=" | ".join(t for t in c["tags"] if t not in SKIP),
                    )
                )
    singles = []
    signals = []
    for (code, color), (n, tags) in mono.items():
        others = [
            (size, values)
            for (k, col), (size, values) in mono.items()
            if col == color and k != code and size
        ]
        other_colors = [
            (size, values)
            for (k, col), (size, values) in mono.items()
            if k == code and col != color and size
        ]
        local = []
        for tag, number in tags.items():
            ref = sum(values[tag] / size for size, values in others) / len(others)
            elsewhere = sum(values[tag] for _, values in other_colors) / max(
                1, sum(size for size, _ in other_colors)
            )
            signals.append(
                {
                    "code": code,
                    "color": color,
                    "signal": tag,
                    "designs": number,
                    "pool": n,
                    "pct": round(100 * number / n, 2),
                    "same_color_history_pct": round(100 * ref, 2),
                    "other_colors_in_set_pct": round(100 * elsewhere, 2),
                }
            )
            if number >= 2 and number / n > ref and number / n > elsewhere:
                local.append((number / n - (ref + elsewhere) / 2, tag))
        singles.append(
            {
                "code": code,
                "color": color,
                "designs": n,
                "distinguishing_signals": " | ".join(
                    t for _, t in sorted(local, reverse=True)[:5]
                ),
            }
        )
    pairs = []
    for (code, pair), gold in signs.items():
        evidence = [
            r
            for r in sides
            if r["code"] == code and r["pair"] == pair and r["repeated"]
        ]
        shared = (
            set.intersection(*(set(r["motifs"].split(" | ")) for r in evidence))
            if len(evidence) == 2
            else set()
        )
        pairs.append(
            {
                "code": code,
                "pair": pair,
                "gold_uncommons": " | ".join(gold),
                "draft_sample": code in observed,
                "verified_sides": len(evidence),
                "common_motifs": " | ".join(sorted(shared)),
                "supported_cards": " | ".join(r["card"] for r in evidence),
            }
        )
    for name, rows in [
        ("identities", identity_rows),
        ("colors", singles),
        ("signals", signals),
        ("pairs", pairs),
        ("verified", sides),
    ]:
        save(out / f"{name}.csv", rows)
    products = {
        k: {"draft_sample": k in observed, "colors": {}, "pairs": {}}
        for k in training_pool(load_atlas())
    }
    for item in singles:
        products[item["code"]]["colors"][item["color"]] = item["distinguishing_signals"]
    for item in pairs:
        products[item["code"]]["pairs"][item["pair"]] = {
            "gold_uncommons": item["gold_uncommons"],
            "common_motifs": item["common_motifs"],
            "evidence": [],
        }
    for item in sides:
        if item["repeated"]:
            products[item["code"]]["pairs"][item["pair"]]["evidence"].append(
                {
                    k: item[k]
                    for k in (
                        "card",
                        "color",
                        "motifs",
                        "markers",
                        "gap_pp",
                        "owned",
                        "used",
                        "other_owned",
                        "other_used",
                        "rate",
                        "other_rate",
                    )
                }
            )
    snapshot.write_text(json.dumps(products, sort_keys=True, ensure_ascii=False) + "\n")
    print(
        len(sides),
        sum(r["repeated"] for r in sides),
        Counter(r["verified_sides"] for r in pairs),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("atlas", type=Path)
    p.add_argument("pools", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument(
        "--snapshot", type=Path, default=ROOT / "data/color_evidence_v1.json"
    )
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    build(args.atlas, args.pools, args.out, args.snapshot)
