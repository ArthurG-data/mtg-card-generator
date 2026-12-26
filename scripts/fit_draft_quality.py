"""Fit the draft screen from anonymous ownership counts and the tagged atlas."""

from __future__ import annotations

import argparse
import csv
import json
import math
import re
import sys
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import LeaveOneGroupOut

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from models.draft_quality import entry_stats, features
from models.limited_atlas import load_atlas, training_pool
from models.synergy import SNAPSHOT
from utils.constants import type_priority

PAIRS = ["".join(x) for x in combinations("WUBRG", 2)]
MIN_OWNERS = 50
LOW = 0.40


def bounds(hits, n):
    # 95% Wilson interval. All plausible color homes must independently clear the test.
    z = 1.96
    p = hits / n
    base = (hits + z * z / 2) / (n + z * z)
    delta = z * math.sqrt(n * p * (1 - p) + z * z / 4) / (n + z * z)
    return base - delta, base + delta


def key(s):
    return re.sub("[^a-z0-9]", "", s.lower())


def identities(atlas, code):
    cards = json.loads((atlas / "input/sets" / f"{code}.json").read_bytes())["cards"]
    return {
        r["scryfallId"]: "".join(c for c in "WUBRG" if c in r["colorIdentity"]) or "C"
        for r in cards
        if r.get("scryfallId") and "colorIdentity" in r
    }


def read_counts(path):
    counts = defaultdict(dict)
    with path.open() as f:
        for r in csv.DictReader(f):
            pair = "".join(x for x in "WUBRG" if x in r["pair"])
            idx = (pair, int(r["fold"]))
            m = counts[key(r["card"])]
            if idx in m:
                raise ValueError(f"Ambiguous name {r['card']} in {path}")
            m[idx] = [
                int(r[x] or 0)
                for x in ("owned", "played", "wins", "opened", "opening_wins")
            ]
    return counts


def assess(counts, homes, fold):
    observations = []
    for pair in homes:
        n, y, w, op, ow = counts.get((pair, fold), (0,) * 5)
        if n < MIN_OWNERS:
            return None
        lo, hi = bounds(y, n)
        observations.append((y / n, pair, n, y, lo, hi, w, op, ow))
    if not observations:
        return None
    rate, best, _, _, _, _, _, _, _ = max(observations)
    all_rate = sum(r[3] for r in observations) / sum(r[2] for r in observations)
    upper = max(r[5] for r in observations)
    lower = max(r[4] for r in observations)
    preferred = []
    for r in observations:
        alt = [v for v in observations if v[1] != r[1]]
        n = sum(v[2] for v in alt)
        y = sum(v[3] for v in alt)
        if n >= 100 and r[0] - y / n >= 0.10 and r[4] > bounds(y, n)[1]:
            preferred.append(r[1])
    return {
        "best": best,
        "rate": rate,
        "pooled": all_rate,
        "upper": upper,
        "preferred": preferred,
        "low": upper < LOW,
        "specialist": all_rate < LOW and lower > 0.50,
    }


def opening_delta(counts, homes):
    # Compare possession in the opening hand vs elsewhere in the deck within pair.
    delta = weight = 0
    for pair in homes:
        _, n, w, op, ow = np.sum(
            [counts.get((pair, i), [0] * 5) for i in range(2)], axis=0
        )
        if min(op, n - op) < 25:
            continue
        delta += op * (ow / op - (w - ow) / (n - op))
        weight += op
    return round(100 * delta / weight, 3) if weight >= 200 else None


def compile_data(atlas, pools):
    raw = json.loads((atlas / "input/tagged.json").read_bytes())
    audits = []
    profiles = {}
    decks = 0
    pace = {}
    bodies = defaultdict(list)
    for code, meta in training_pool(load_atlas()).items():
        path = pools / f"{code}.csv"
        counts = read_counts(path) if path.exists() else {}
        ids = identities(atlas, code) if counts else {}
        if counts:
            with path.with_suffix(".groups.csv").open() as f:
                groups = list(csv.DictReader(f))
                total = sum(int(r["decks"]) for r in groups)
                decks += total
                pace[code] = round(sum(int(r["fast"]) for r in groups) / total, 5)
        rows = []
        for c in raw[code]:
            rar = c["rarity"]
            if c["src"] != code or rar not in {"common", "uncommon", "rare", "mythic"}:
                continue
            pt = min(c["front"], key=lambda t: type_priority.get(t, 100), default=None)
            if pt not in type_priority or pt == "Battle":
                continue
            tags = set(c["color"]) - {"C"}
            text = c["text"]
            stats = (
                entry_stats(c["power"], c["toughness"], text)
                if pt == "Creature"
                else None
            )
            f = features(pt, rar, c["mv"], tags, text, c["power"], c["toughness"])
            if (
                stats
                and meta["family"] == "expansion"
                and int(meta["release"][:4]) >= 2020
                and "Land" not in c["front"]
            ):
                bodies[f"{rar}/{min(int(c['mv']), 7)}"].append(sum(stats))
            rows.append(
                {
                    "rarity": rar,
                    "words": len(text.split()),
                    "board": int(f["repeat"] or f["activated"]),
                    "cheap_answer": int(f["answer"] and c["mv"] <= 2),
                    "mv": c["mv"],
                    "pt": sum(stats) if stats else None,
                    "synergy": f["synergy"],
                }
            )
            if (
                not counts
                or "Land" in c["front"]
                or len(tags) > 2
                or "Lesson" in c["subs"]
                or f["gold"]
                and "/" in c["cost"]
            ):
                continue
            obs = counts.get(key(c["name"])) or counts.get(
                key(c["name"].split(" // ")[0])
            )
            if not obs:
                continue
            homes = [p for p in PAIRS if tags.issubset(p)]
            a, b = [assess(obs, homes, i) for i in (0, 1)]
            if a is None or b is None:
                continue
            outcome = opening_delta(obs, homes)
            preferred = sorted(set(a["preferred"]) & set(b["preferred"]))
            audits.append(
                {
                    "pair_preference": " ".join(preferred),
                    "code": code,
                    "year": int(meta["release"][:4]),
                    "name": c["name"],
                    "rarity": rar,
                    "primary": pt,
                    "color": c["color"],
                    "identity": ids.get(c["scry"]),
                    "mana": c["mv"],
                    "per_pack": c["weight"],
                    "train_best": a["best"],
                    "train_rate": a["rate"],
                    "test_best": b["best"],
                    "test_rate": b["rate"],
                    "test_pooled": b["pooled"],
                    "train_low": a["low"],
                    "test_low": b["low"],
                    "specialist": a["specialist"],
                    "test_specialist": b["specialist"],
                    "opening_delta_pp": outcome,
                    "protected": bool(
                        "Ability · Learn" in c["tags"]
                        or ids.get(c["scry"]) != c["color"]
                        or c["nfaces"] > 1
                        or "Land" in c["types"]
                        or (outcome is not None and outcome > 0)
                    ),
                    "features": f,
                }
            )
        profiles[code] = {}
        for rarity in ("common", "uncommon", "rare", "mythic"):
            subset = [r for r in rows if r["rarity"] == rarity]
            if not subset:
                continue
            stats = [r["pt"] for r in subset if r["pt"] is not None and r["mv"] == 2]
            profiles[code][rarity] = {
                "n": len(subset),
                "words": np.mean([r["words"] for r in subset]),
                "p90": float(np.percentile([r["words"] for r in subset], 90)),
                "board": np.mean([r["board"] for r in subset]),
                "interaction": np.mean([r["cheap_answer"] for r in subset]),
                "synergy": np.mean([r["synergy"] for r in subset]),
                "mv2_pt": np.mean(stats) if stats else None,
            }
    return (
        pd.DataFrame(audits),
        profiles,
        decks,
        pace,
        {
            k: np.percentile(v, [10, 50, 90]).tolist()
            for k, v in bodies.items()
            if len(v) >= 25
        },
    )


def fit(df):
    X = pd.DataFrame(df.features.tolist())
    y = df.train_low.to_numpy()
    pred = np.empty(len(y))
    # Exclude reprints of any held-out name as well as the entire product.
    for train, test in LeaveOneGroupOut().split(X, y, df.code):
        train = train[~df.iloc[train].name.isin(df.iloc[test].name).to_numpy()]
        pred[test] = (
            LogisticRegression(C=0.25, max_iter=1000)
            .fit(X.iloc[train], y[train])
            .predict_proba(X.iloc[test])[:, 1]
        )
    model = LogisticRegression(C=0.25, max_iter=1000).fit(X, y)
    df["heldout_risk"] = pred
    return {
        "intercept": float(model.intercept_[0]),
        "weights": dict(zip(X.columns, model.coef_[0], strict=True)),
        "auc": float(roc_auc_score(df.test_low, pred)),
    }


def export(atlas, pools, out, snapshot, graph=SNAPSHOT):
    data, profiles, decks, pace, bodies = compile_data(atlas, pools)
    df = data[data.rarity.isin(["common", "uncommon"])].copy()
    model = fit(df)
    # A low-use card for all pairs can still serve a three-color deck.
    specialists = {
        (code, item["card"])
        for code, product in json.loads(graph.read_bytes()).items()
        for group in product["triples"].values()
        for item in group["evidence"]
        if item["kind"] == "preference"
    }
    df["triple_preference"] = [(r.code, r.name) in specialists for r in df.itertuples()]
    df["discount"] = (
        df.train_low & df.test_low & ~df.protected & (df.pair_preference == "")
    )
    saved = int((df.discount & df.triple_preference).sum())
    df["discount"] &= ~df.triple_preference
    # Store deductions only. Preserve the original atlas as the control.
    discounts = Counter(
        (r.code, r.rarity, r.primary, min(int(r.mana), 6))
        for r in df[df.discount].itertuples()
    )
    metrics = {
        "decks": decks,
        "products": len(pace),
        "designs": len(df),
        "train_low": int(df.train_low.sum()),
        "replicated": int((df.train_low & df.test_low).sum()),
        "discounted": int(df.discount.sum()),
        "triples_saved": saved,
        "specialists": int(df.specialist.sum()),
        "replicated_specialists": int((df.specialist & df.test_specialist).sum()),
        "pairs_saved": int(
            (
                df.train_low & df.test_low & ~df.protected & (df.pair_preference != "")
            ).sum()
        ),
        "screened": int((df.heldout_risk >= 0.2).sum()),
        "confirmed": int(((df.heldout_risk >= 0.2) & df.test_low).sum()),
    }
    print(metrics, model["auc"])
    out.mkdir(parents=True, exist_ok=True)
    df.drop(columns="features").to_csv(out / "audit.csv", index=False)
    data.drop(columns="features").to_csv(out / "all.csv", index=False)
    counts = []
    for code, g in df.groupby("code"):
        counts.append(
            {
                "code": code,
                "eligible": len(g),
                "low_in_both": int((g.train_low & g.test_low).sum()),
                "pair_preference": int((g.pair_preference != "").sum()),
                "discounted": int(g.discount.sum()),
                "discount_as_fan": round(g.loc[g.discount, "per_pack"].sum(), 4),
            }
        )
    pd.DataFrame(counts).to_csv(out / "sets.csv", index=False)
    # Opponent and player data never enter the generator snapshot.
    for code, tables in profiles.items():
        for rarity, values in tables.items():
            observed = data[
                (data.code == code) & (data.rarity == rarity)
            ].opening_delta_pp.dropna()
            if len(observed) >= 8:
                values["opening_p90_pp"] = observed.quantile(0.90)
            for k, v in values.items():
                if v is not None:
                    values[k] = round(float(v), 5) if k != "n" else int(v)
    bundle = {
        "model": model,
        "profiles": profiles,
        "metrics": metrics,
        "pace": pace,
        "bodies": bodies,
        "discounts": [[*key, n] for key, n in sorted(discounts.items())],
    }
    snapshot.write_text(json.dumps(bundle, sort_keys=True, allow_nan=False) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("atlas", type=Path)
    parser.add_argument("pools", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument(
        "--snapshot", type=Path, default=ROOT / "data/draft_quality_v1.json"
    )
    parser.add_argument("--graph", type=Path, default=SNAPSHOT)
    args = parser.parse_args()
    export(args.atlas, args.pools, args.out, args.snapshot, args.graph)
