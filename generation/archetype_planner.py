"""Phase 4 Limited set archetype planner, subtype enrichment (M5), and set-health diagnostics."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from generation.art_prompt_synthesizer import (
    synthesize_art_prompt,
    synthesize_flavor_text,
)
from generation.text_synthesizer import synthesize_card_rules, synthesize_type_line
from models.color_model import format_color_key, parse_color_key
from models.subtype_model import sample_structural_subtype, sample_vehicle_stats
from models.synergy import TRIPLES
from utils.constants import MAX_TAGS_BY_RARITY
from utils.feature_extraction_utils import parse_list_field

GUILD_PAIRS: tuple[str, ...] = ("WU", "UB", "BR", "RG", "GW", "WB", "UR", "BG", "RW", "GU")


@dataclass(frozen=True)
class GuildArchetype:
    guild: str
    name: str
    focus_keywords: tuple[str, ...]
    focus_abilities: tuple[str, ...]
    focus_subtypes: tuple[str, ...] = ()


@dataclass(frozen=True)
class SetThemeConfig:
    key: str
    plane_name: str
    plane_style: str
    subtype_boost: dict[str, float]
    archetypes: dict[str, GuildArchetype]


SET_THEMES: dict[str, SetThemeConfig] = {
    "classic_core": SetThemeConfig(
        key="classic_core",
        plane_name="Aethelgard",
        plane_style="high-fantasy painterly oil illustration in classic Magic: The Gathering style",
        subtype_boost={"Aura": 1.0, "Saga": 1.0, "Equipment": 1.0, "Vehicle": 1.0},
        archetypes={
            "WU": GuildArchetype("WU", "Skyward Tempo", ("Flying", "Vigilance", "Flash"), ("self_etb", "draw")),
            "UB": GuildArchetype("UB", "Shadow Control", ("Flying", "Deathtouch", "Flash"), ("draw", "scry_surveil", "creature_removal")),
            "BR": GuildArchetype("BR", "Cinder Sacrifice", ("Menace", "Haste", "Deathtouch"), ("dies", "creature_removal", "loot_rummage")),
            "RG": GuildArchetype("RG", "Wildwood Stompy", ("Trample", "Haste", "Reach"), ("ramp", "counters")),
            "GW": GuildArchetype("GW", "Sunlit Go-Wide", ("Vigilance", "Lifelink", "Trample"), ("tokens", "counters", "other_etb")),
            "WB": GuildArchetype("WB", "Oathbound Attrition", ("Lifelink", "Deathtouch", "Flying"), ("lifegain", "dies", "tokens")),
            "UR": GuildArchetype("UR", "Aether Spellslinger", ("Prowess", "Flying", "Haste"), ("draw", "loot_rummage", "scry_surveil")),
            "BG": GuildArchetype("BG", "Undergrowth Recursion", ("Deathtouch", "Reach", "Trample"), ("dies", "counters", "graveyard_hate")),
            "RW": GuildArchetype("RW", "Forged Armory", ("First strike", "Double strike", "Haste", "Vigilance"), ("attack", "tokens"), ("Equipment", "Vehicle")),
            "GU": GuildArchetype("GU", "Verdant Ramp", ("Reach", "Flying", "Trample", "Ward"), ("ramp", "draw", "counters")),
        },
    ),
    "artifacts_matter": SetThemeConfig(
        key="artifacts_matter",
        plane_name="Kaladria",
        plane_style="luminous clockwork-and-aether fantasy illustration with intricate brass filigree",
        subtype_boost={"Aura": 0.7, "Saga": 0.9, "Equipment": 1.5, "Vehicle": 1.5},
        archetypes={
            "WU": GuildArchetype("WU", "Skyship Artificers", ("Flying", "Vigilance", "Ward"), ("self_etb", "tokens"), ("Vehicle",)),
            "UB": GuildArchetype("UB", "Clockwork Espionage", ("Flying", "Flash", "Deathtouch"), ("scry_surveil", "draw", "activated")),
            "BR": GuildArchetype("BR", "Scrapyard Foundry", ("Menace", "Haste"), ("dies", "tokens", "loot_rummage"), ("Equipment",)),
            "RG": GuildArchetype("RG", "Siege Engines", ("Trample", "Haste", "Reach"), ("ramp", "attack"), ("Vehicle",)),
            "GW": GuildArchetype("GW", "Gilded Constructs", ("Vigilance", "Lifelink"), ("counters", "tokens", "other_etb")),
            "WB": GuildArchetype("WB", "Relic Tithe", ("Lifelink", "Flying"), ("dies", "lifegain", "activated")),
            "UR": GuildArchetype("UR", "Aetherworks Inventors", ("Prowess", "Flying"), ("draw", "activated", "tokens")),
            "BG": GuildArchetype("BG", "Reclaimed Relics", ("Deathtouch", "Trample"), ("dies", "counters", "ramp")),
            "RW": GuildArchetype("RW", "Pilots & Blades", ("First strike", "Double strike", "Haste"), ("attack", "tokens"), ("Equipment", "Vehicle")),
            "GU": GuildArchetype("GU", "Biomancer Engines", ("Ward", "Trample", "Flying"), ("ramp", "counters", "draw")),
        },
    ),
    "graveyard_gothic": SetThemeConfig(
        key="graveyard_gothic",
        plane_name="Vesperia",
        plane_style="moody gothic chiaroscuro oil painting with moonlit mist and candlelit spires",
        subtype_boost={"Aura": 1.3, "Saga": 1.4, "Equipment": 0.9, "Vehicle": 0.6},
        archetypes={
            "WU": GuildArchetype("WU", "Spectral Vigil", ("Flying", "Flash", "Vigilance"), ("self_etb", "scry_surveil"), ("Aura",)),
            "UB": GuildArchetype("UB", "Crypt Schemers", ("Flying", "Deathtouch"), ("scry_surveil", "draw", "graveyard_hate")),
            "BR": GuildArchetype("BR", "Bloodmoon Raiders", ("Menace", "Haste", "First strike"), ("dies", "attack", "loot_rummage")),
            "RG": GuildArchetype("RG", "Howlpack Hunt", ("Trample", "Haste", "Reach"), ("attack", "counters")),
            "GW": GuildArchetype("GW", "Coven Blessing", ("Vigilance", "Lifelink"), ("tokens", "counters", "lifegain"), ("Aura", "Saga")),
            "WB": GuildArchetype("WB", "Cathedral Requiem", ("Lifelink", "Deathtouch"), ("dies", "lifegain", "tokens")),
            "UR": GuildArchetype("UR", "Stormbound Alchemy", ("Prowess", "Flying"), ("draw", "loot_rummage", "scry_surveil")),
            "BG": GuildArchetype("BG", "Barrow Harvest", ("Deathtouch", "Reach", "Trample"), ("dies", "graveyard_hate", "counters")),
            "RW": GuildArchetype("RW", "Dawnblade Crusade", ("First strike", "Haste", "Vigilance"), ("attack", "tokens"), ("Equipment",)),
            "GU": GuildArchetype("GU", "Mirebound Lore", ("Reach", "Ward", "Flash"), ("ramp", "scry_surveil", "draw"), ("Saga",)),
        },
    ),
}

_CREW_RE = re.compile(r"Crew\s+\d+", re.IGNORECASE)


def get_theme_config(theme: str | SetThemeConfig = "classic_core") -> SetThemeConfig:
    """Resolve a theme name or SetThemeConfig instance."""
    if isinstance(theme, SetThemeConfig):
        return theme
    if theme not in SET_THEMES:
        raise ValueError(f"Unknown set theme '{theme}'. Choose from: {sorted(SET_THEMES.keys())}")
    return SET_THEMES[theme]


def _canonical_guild_key(colors: list[str]) -> str | None:
    if len(colors) != 2:
        return None
    s = set(colors)
    for g in GUILD_PAIRS:
        if set(g) == s:
            return g
    return None


def _row_colors(row: pd.Series) -> list[str]:
    if "colors" in row and isinstance(row["colors"], list):
        return [str(c) for c in row["colors"] if str(c) in "WUBRG"]
    if "color" in row and isinstance(row["color"], str) and row["color"]:
        try:
            return parse_color_key(row["color"])
        except ValueError:
            return []
    return []


def _assign_archetype_tag(row: pd.Series, cfg: SetThemeConfig) -> str:
    pt = str(row.get("primary_type", ""))
    tags = parse_list_field(row.get("type_tags", []))
    if pt == "Land" or "Land" in tags:
        return "Mana Fixing / Utility"

    colors = _row_colors(row)
    if not colors:
        if "Equipment" in tags or "Vehicle" in tags:
            rw = cfg.archetypes["RW"]
            return f"RW: {rw.name}"
        return "Colorless Utility"

    if len(colors) == 3:
        triple = format_color_key(colors)
        return f"{triple}: {TRIPLES[triple]}"

    guild = _canonical_guild_key(colors)
    if guild is not None and guild in cfg.archetypes:
        arch = cfg.archetypes[guild]
        return f"{guild}: {arch.name}"

    # Score candidate guilds containing the card's color(s) by mechanical affinity
    c_set = set(colors)
    kws = set(parse_list_field(row.get("keywords", [])))
    abs_tags = set(parse_list_field(row.get("abilities", [])))
    tag_set = set(tags)

    candidates = [g for g in GUILD_PAIRS if c_set & set(g)]
    best_guild = candidates[0] if candidates else "WU"
    best_score = -1
    for g in candidates:
        arch = cfg.archetypes[g]
        score = (
            2 * len(kws & set(arch.focus_keywords))
            + 2 * len(abs_tags & set(arch.focus_abilities))
            + 3 * len(tag_set & set(arch.focus_subtypes))
            + len(c_set & set(g))
        )
        if score > best_score:
            best_score = score
            best_guild = g

    arch = cfg.archetypes[best_guild]
    return f"{best_guild}: {arch.name}"


def _collector_sort_key(row: pd.Series) -> tuple[int, str]:
    pt = str(row.get("primary_type", ""))
    tags = parse_list_field(row.get("type_tags", []))
    name = str(row.get("card_name", ""))
    if pt == "Land" or "Land" in tags:
        return (7, name)
    colors = _row_colors(row)
    if len(colors) == 0:
        return (6, name)
    if len(colors) >= 2:
        return (5, name)
    mono_order = {"W": 0, "U": 1, "B": 2, "R": 3, "G": 4}
    return (mono_order.get(colors[0], 6), name)


def apply_phase4_enrichment(
    generated_df: pd.DataFrame,
    theme: str | SetThemeConfig = "classic_core",
    subtype_model: dict[str, Any] | None = None,
    rng: np.random.Generator | None = None,
    include_subtypes: bool = True,
    enforce_signposts: bool = True,
    max_tags_by_rarity: dict[str, int] | None = None,
    refine_cards: Callable[[pd.DataFrame], pd.DataFrame] | None = None,
) -> pd.DataFrame:
    """
    Enrich a Phase 3 synthesized set DataFrame with Phase 4 Limited set design metadata:
    1. Empirical structural subtypes (Aura, Saga, Equipment, Vehicle + Vehicle P/T) when `subtype_model` is provided (M5).
    2. 10-guild Limited archetype tags & signpost uncommon markers.
    3. Card-coherent visual art prompts (`art_prompt`) and plane-themed `flavor_text`.
    4. Canonical MTG WUBRG-ordered `collector_number` strings (e.g. '001'..'249').

    Does not mutate `generated_df`; returns a validated-compatible enriched copy.
    """
    cfg = get_theme_config(theme)
    rng = rng if rng is not None else np.random.default_rng()
    enrich_rng = np.random.default_rng(int(rng.integers(0, 2**32 - 1)))
    caps = max_tags_by_rarity if max_tags_by_rarity is not None else MAX_TAGS_BY_RARITY

    df = generated_df.copy()

    # 1. Empirical structural subtypes (Aura, Saga, Equipment, Vehicle) + Vehicle P/T (M5)
    _SUBTYPE_NOUNS: dict[str, tuple[str, ...]] = {
        "Vehicle": ("Skyship", "Dreadnought", "Chariot", "Cruiser", "Skiff", "Juggernaut", "Galleon", "Airship", "Barge", "Colossus"),
        "Equipment": ("Blade", "Greatsword", "Halberd", "Aegis", "Gauntlets", "Spear", "Hammer", "Shield", "Cloak", "Lance"),
        "Saga": ("Chronicle", "Ballad", "Triumph", "Reckoning", "Oath", "Fall", "Awakening", "Song"),
    }
    used_names: set[str] = set(df["card_name"].dropna().astype(str)) if "card_name" in df.columns else set()

    if include_subtypes and subtype_model is not None:
        for idx, row in df.iterrows():
            pt = str(row["primary_type"])
            if pt not in ("Artifact", "Enchantment"):
                continue
            tags = parse_list_field(row["type_tags"])
            cmc_val = int(row["cmc"])
            rar = str(row["rarity_name"])
            sampled_sub = sample_structural_subtype(
                subtype_model=subtype_model,
                primary_type=pt,
                type_tags=tags,
                rarity=rar,
                cmc=cmc_val,
                rng=enrich_rng,
                max_tags_by_rarity=caps,
                subtype_boost=cfg.subtype_boost,
            )
            if sampled_sub is None:
                continue

            new_tags = tags + [sampled_sub]
            colors = _row_colors(row)
            df.at[idx, "type_tags"] = new_tags

            # Refresh card name for Vehicle/Equipment/Saga so flavor matches structural subtype
            if sampled_sub in _SUBTYPE_NOUNS and "card_name" in df.columns:
                old_name = str(row.get("card_name", "")).strip()
                prefix = old_name.split(" ", 1)[0] if old_name else "Forged"
                nouns = _SUBTYPE_NOUNS[sampled_sub]
                for attempt in range(len(nouns)):
                    noun = nouns[int(enrich_rng.integers(0, len(nouns)))]
                    cand = (
                        f"The {noun} of {cfg.plane_name}"
                        if sampled_sub == "Saga" and attempt == 0
                        else f"{prefix} {noun}"
                    )
                    if cand not in used_names:
                        used_names.discard(old_name)
                        used_names.add(cand)
                        df.at[idx, "card_name"] = cand
                        break

            new_tl, _ = synthesize_type_line(
                primary_type=pt,
                type_tags=new_tags,
                colors=colors,
                rarity=rar,
                rng=enrich_rng,
            )
            rules = synthesize_card_rules(
                primary_type=pt,
                type_tags=new_tags,
                colors=colors,
                cmc=cmc_val,
                rarity=rar,
                rng=enrich_rng,
            )
            oracle_text = rules["oracle_text"]

            if sampled_sub == "Vehicle":
                v_pow, v_tou, crew_n = sample_vehicle_stats(cmc_val, rar, rng=enrich_rng)
                if "power" in df.columns:
                    df.at[idx, "power"] = float(v_pow)
                if "toughness" in df.columns:
                    df.at[idx, "toughness"] = float(v_tou)
                if _CREW_RE.search(oracle_text):
                    oracle_text = _CREW_RE.sub(f"Crew {crew_n}", oracle_text, count=1)
                else:
                    oracle_text = f"{oracle_text}\nCrew {crew_n}"

            df.at[idx, "type_line"] = new_tl
            df.at[idx, "oracle_text"] = oracle_text

    if refine_cards is not None:
        df = refine_cards(df)

    # 2. Assign archetype tags and mark 10-guild signpost uncommons
    archetype_tags: list[str] = []
    is_signpost: list[bool] = [False] * len(df)
    pos_by_index = {idx: pos for pos, idx in enumerate(df.index)}

    for idx, row in df.iterrows():
        archetype_tags.append(_assign_archetype_tag(row, cfg))

    if enforce_signposts:
        claimed_guilds: set[str] = set()
        # Pass 1: prefer 2-color uncommon Creatures for each guild
        for prefer_creature in (True, False):
            for idx, row in df.iterrows():
                if str(row.get("rarity_name", "")).lower() != "uncommon":
                    continue
                is_cr = str(row.get("primary_type", "")) == "Creature"
                if prefer_creature and not is_cr:
                    continue
                guild = _canonical_guild_key(_row_colors(row))
                if guild is not None and guild not in claimed_guilds:
                    claimed_guilds.add(guild)
                    is_signpost[pos_by_index[idx]] = True

    df["archetype_tag"] = archetype_tags
    df["is_signpost"] = is_signpost

    # 3. Synthesize flavor text & structured visual art prompts
    flavor_texts: list[str] = []
    art_prompts: list[str] = []
    for idx, row in df.iterrows():
        arch_tag = str(df.at[idx, "archetype_tag"])
        arch_name = arch_tag.split(": ", 1)[1] if ": " in arch_tag else arch_tag
        row_dict = row.to_dict()
        flavor_texts.append(
            synthesize_flavor_text(row_dict, plane_name=cfg.plane_name, archetype_name=arch_name, rng=enrich_rng)
        )
        art_prompts.append(
            synthesize_art_prompt(row_dict, plane_style=cfg.plane_style, archetype_name=arch_name, rng=enrich_rng)
        )

    df["flavor_text"] = flavor_texts
    df["art_prompt"] = art_prompts

    # 4. Canonical MTG collector numbers (WUBRG -> Multicolor -> Colorless -> Land, alphabetical)
    sort_order = sorted(df.index.tolist(), key=lambda i: _collector_sort_key(df.loc[i]))
    pad = max(3, len(str(len(df))))
    cnum_map = {idx: str(rank).zfill(pad) for rank, idx in enumerate(sort_order, start=1)}
    df["collector_number"] = [cnum_map[idx] for idx in df.index]

    return df


def compute_limited_set_report(
    enriched_df: pd.DataFrame,
    theme: str | SetThemeConfig = "classic_core",
) -> dict[str, Any]:
    """Compute a structured Limited draft format health report for a Phase 4 enriched set."""
    cfg = get_theme_config(theme)
    subtype_counts = {"Aura": 0, "Saga": 0, "Equipment": 0, "Vehicle": 0}
    for raw_tags in enriched_df.get("type_tags", []):
        for t in parse_list_field(raw_tags):
            if t in subtype_counts:
                subtype_counts[t] += 1

    creatures = enriched_df[enriched_df["primary_type"] == "Creature"]
    curve = {
        "1": int((creatures["cmc"] <= 1).sum()),
        "2": int((creatures["cmc"] == 2).sum()),
        "3": int((creatures["cmc"] == 3).sum()),
        "4": int((creatures["cmc"] == 4).sum()),
        "5": int((creatures["cmc"] == 5).sum()),
        "6+": int((creatures["cmc"] >= 6).sum()),
    }

    ot_series = enriched_df.get("oracle_text", pd.Series("", index=enriched_df.index)).fillna("").astype(str)
    removal_mask = ot_series.str.contains(
        r"destroy target|exile target|deals \d+ damage to target|gets -\d+/-\d+|fights|counter target spell",
        case=False,
        regex=True,
    )
    lands = enriched_df[enriched_df["primary_type"] == "Land"]
    fixing_mask = lands.get("oracle_text", pd.Series("", index=lands.index)).fillna("").astype(str).str.contains(
        r"Add \{[WUBRG]\} or \{[WUBRG]\}|Add one mana of any color",
        case=False,
        regex=True,
    )

    signposts = (
        enriched_df[enriched_df["is_signpost"] == True]
        if "is_signpost" in enriched_df.columns
        else enriched_df.iloc[0:0]
    )
    signpost_guilds = sorted(
        {
            g
            for _, r in signposts.iterrows()
            if (g := _canonical_guild_key(_row_colors(r))) is not None
        }
    )

    arch_counts = (
        enriched_df["archetype_tag"].value_counts().to_dict()
        if "archetype_tag" in enriched_df.columns
        else {}
    )
    flavor_cov = (
        float((enriched_df["flavor_text"].fillna("").astype(str).str.strip() != "").mean())
        if "flavor_text" in enriched_df.columns and len(enriched_df) > 0
        else 0.0
    )

    return {
        "theme": cfg.key,
        "plane_name": cfg.plane_name,
        "total_cards": len(enriched_df),
        "subtype_counts": subtype_counts,
        "signpost_count": len(signposts),
        "signpost_guilds_covered": signpost_guilds,
        "signpost_cards": [
            {
                "card_name": str(r["card_name"]),
                "mana_cost": str(r["mana_cost"]),
                "type_line": str(r["type_line"]),
                "archetype_tag": str(r["archetype_tag"]),
            }
            for _, r in signposts.iterrows()
        ],
        "archetype_counts": arch_counts,
        "creature_curve": curve,
        "removal_count": int(removal_mask.sum()),
        "fixing_land_count": int(fixing_mask.sum()),
        "flavor_text_coverage": round(flavor_cov, 3),
    }
