"""Reserve the Arrakis playtest cycles while preserving the sampled rarity totals."""

import json
from collections import Counter
from pathlib import Path

import numpy as np
from scipy.optimize import linear_sum_assignment

from generation.archetype_planner import GuildArchetype, SetThemeConfig
from models.color_model import (
    extract_color_identity_list,
    format_color_key,
    parse_color_key,
)
from utils.feature_extraction_utils import parse_mana_cost_cmc

TEMPLATE = Path(__file__).resolve().parents[1] / "design/arrakis_factions.json"

FOCUS = {
    "WU": (("Flying", "Flash"), ("scry_surveil",)),
    "UB": (("Flash", "Flying"), ("draw", "loot_rummage")),
    "BR": (("Menace",), ("dies", "creature_removal")),
    "RG": (("Trample", "Haste"), ("ramp",)),
    "GW": (("Vigilance", "Ward"), ("tokens", "other_etb")),
    "WB": (("Lifelink",), ("dies", "lifegain")),
    "UR": (("Prowess",), ("scry_surveil", "draw")),
    "BG": (("Deathtouch",), ("dies", "self_etb")),
    "RW": (("First strike", "Haste"), ("attack", "tokens")),
    "GU": (("Reach",), ("ramp", "counters")),
}


def load_template(rarities, selected=None):
    plan = json.loads(TEMPLATE.read_bytes())
    if selected:
        keys = [format_color_key(parse_color_key(k.upper())) for k in selected]
        if len(set(keys)) != len(keys) or not set(keys) <= set(plan["factions"]):
            raise ValueError(
                "Choose distinct Arrakis factions from " + ", ".join(plan["factions"])
            )
        plan["factions"] = {k: v for k, v in plan["factions"].items() if k in keys}
        plan["cards"] = [
            c for c in plan["cards"] if "faction" not in c or c["faction"] in keys
        ]
    for r, n in Counter(c["rarity"] for c in plan["cards"]).items():
        if rarities.get(r, 0) < n:
            raise ValueError(
                f"Arrakis requires room for {n} {r} cards. Increase --size."
            )
    return plan


def theme_config(plan):
    return SetThemeConfig(
        "arrakis",
        "Arrakis",
        "Painterly desert science fiction, practical clothing and weathered machinery",
        {"Vehicle": 1.3, "Equipment": 1.1, "Saga": 0.8, "Aura": 0.8},
        {
            key: GuildArchetype(key, info["strategy"], *FOCUS[key])
            for key, info in plan["strategies"].items()
        },
    )


def as_slot(card):
    cost = card["mana_cost"]
    colors = extract_color_identity_list(cost)
    mv = parse_mana_cost_cmc(cost)
    types = card["type_line"].split(" — ")[0].split()
    primary = types[-1]
    tags = types[:-1]
    pt = [int(card[k]) if k in card else None for k in ("power", "toughness")]
    return {
        "card_name": card["name"],
        "mana_cost": cost,
        "cmc": mv,
        "cmc_bin": str(mv) if mv < 6 else "6+",
        "primary_type": primary,
        "type_tags": tags,
        "combo_key": "+".join(tags) or "none",
        "type_line": card["type_line"],
        "colors": colors,
        "color": format_color_key(colors),
        "power": pt[0],
        "toughness": pt[1],
        "stats": sum(pt) if None not in pt else None,
        "abilities": [],
        "keywords": card.get("keywords", []),
        "kit_stat_cost": None,
        "loyalty": None,
        "oracle_text": card["oracle_text"],
        "reserved": True,
    }


def reserve(df, plan):
    """Match by rarity, then minimize changes to type, curve and colors together."""
    df = df.copy()
    df["reserved"] = False
    # Give travelers original names shared by their subtype, card and art brief.
    travelers = df.index[df["primary_type"] == "Planeswalker"]
    for i, idx in enumerate(travelers):
        root = ("Ivrani", "Veyso", "Tessiran", "Neyvar", "Orselle")[i % 5]
        name = root if i < 5 else f"{root}{i // 5 + 1}"
        df.at[idx, "card_name"] = f"{name}, Surveyor of the Deep"
        df.at[idx, "type_line"] = f"Legendary Planeswalker — {name}"
    for rarity in {c["rarity"] for c in plan["cards"]}:
        slots = [as_slot(c) for c in plan["cards"] if c["rarity"] == rarity]
        pool = df[df["rarity_name"] == rarity]
        rows = pool.to_dict("records")
        # Prefer replacing the same type, particularly an existing land for a dual.
        penalties = np.array(
            [
                [
                    12 * (s["primary_type"] != r["primary_type"])
                    + abs(s["cmc"] - r["cmc"])
                    + 2 * len(set(s["colors"]) ^ set(r["colors"]))
                    for r in rows
                ]
                for s in slots
            ]
        )
        for i, j in zip(*linear_sum_assignment(penalties), strict=True):
            for col, val in slots[i].items():
                df.at[pool.index[j], col] = val
    return df


def describe(plan):
    cards = plan["cards"]
    pairs = {}
    for pair, strategy in plan["strategies"].items():
        picks = [c for c in cards if pair in c["pairs"]]
        pairs[pair] = {
            **strategy,
            "signpost": next(
                c["name"]
                for c in picks
                if c["rarity"] == "uncommon"
                and len(extract_color_identity_list(c["mana_cost"])) == 2
            ),
            "fixing": next(
                c["name"] for c in picks if c["type_line"].startswith("Land")
            ),
            "shared_commons": [
                c["name"]
                for c in picks
                if c["rarity"] == "common" and len(c["pairs"]) > 1
            ],
            "factions": [k for k in plan["factions"] if set(pair) <= set(k)],
        }
    factions = {}
    for key, info in plan["factions"].items():
        bases = [pair for pair in pairs if set(pair) <= set(key)]
        factions[key] = {
            **info,
            "pairs": bases,
            "fixing": [pairs[p]["fixing"] for p in bases],
        }
    return {
        "reserved": len(cards),
        "spice": plan["token"],
        "pairs": pairs,
        "factions": factions,
    }


def finish(df, plan):
    """Keep the draft labels and shot descriptions of the authored cards."""
    designs = {c["name"]: c for c in plan["cards"] + plan.get("support", [])}
    for i, r in df.iterrows():
        c = designs.get(r["card_name"])
        if c and c.get("faction"):
            key = c["faction"]
            df.at[i, "archetype_tag"] = f"{key}: {plan['factions'][key]['name']}"
        elif c and len(r["colors"]) < 2 and r["primary_type"] != "Land":
            df.at[i, "archetype_tag"] = " / ".join(c["pairs"])
        if c:
            shot = c["art_prompt"]
            if "faction" in c:
                shot += " " + plan["factions"][c["faction"]]["visual"] + "."
        else:
            detail = r["type_line"].split(" — ")[-1]
            view = (
                "Overhead view",
                "Close study",
                "Wide view",
                "Low angle",
                "Distant silhouette",
            )[int(r["collector_number"]) % 5]
            shot = f"{view} of {r['card_name']} ({detail}) in the desert. {r['archetype_tag']}."
        df.at[i, "art_prompt"] = (
            f"{shot} Painterly science fiction, weathered equipment, ochre canvas with a double seam. No lettering or borders."
        )
        df.at[i, "flavor_text"] = ""
    return df
