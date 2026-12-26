"""Phase 4 empirical structural subtype model (Aura, Saga, Equipment, Vehicle) and Vehicle stats."""

from __future__ import annotations

import re
from typing import Any

import numpy as np
import pandas as pd

from utils.constants import MAX_TAGS_BY_RARITY, VALID_RARITIES
from utils.feature_extraction_utils import parse_list_field

_AURA_RE = re.compile(r"^Enchant\s+", re.MULTILINE)
_SAGA_RE = re.compile(r"^I(?:\s*,\s*II)?\s*—", re.MULTILINE)
_EQUIP_RE = re.compile(r"\bEquip\b", re.IGNORECASE)
_VEHICLE_RE = re.compile(r"\bCrew\s+\d+", re.IGNORECASE)

SUBTYPES_BY_PRIMARY: dict[str, tuple[str, ...]] = {
    "Enchantment": ("none", "Aura", "Saga"),
    "Artifact": ("none", "Equipment", "Vehicle"),
}


def detect_structural_subtype(primary_type: str, oracle_text: str | None) -> str:
    """Detect structural subtype ('Aura', 'Saga', 'Equipment', 'Vehicle', or 'none') from oracle text."""
    text = str(oracle_text) if isinstance(oracle_text, str) else ""
    if primary_type == "Enchantment":
        if _SAGA_RE.search(text):
            return "Saga"
        if _AURA_RE.search(text):
            return "Aura"
        return "none"
    if primary_type == "Artifact":
        if _VEHICLE_RE.search(text):
            return "Vehicle"
        if _EQUIP_RE.search(text):
            return "Equipment"
        return "none"
    return "none"


def fit_subtype_model(
    cards_df: pd.DataFrame,
    alpha_rarity: float = 8.0,
) -> dict[str, Any]:
    """
    Fit Dirichlet-smoothed structural subtype distributions P(subtype | primary_type, rarity)
    empirically from training card oracle text.
    """
    df = cards_df.copy()
    df["rarity_name"] = df["rarity_name"].astype(str).str.lower()

    global_by_primary: dict[str, dict[str, float]] = {}
    by_primary_rarity: dict[tuple[str, str], dict[str, float]] = {}
    counts_summary: dict[str, dict[str, int]] = {}

    for ptype, labels in SUBTYPES_BY_PRIMARY.items():
        sub = df[df["primary_type"] == ptype].copy()
        if len(sub) == 0:
            uniform = {lbl: 1.0 / len(labels) for lbl in labels}
            global_by_primary[ptype] = uniform
            counts_summary[ptype] = {lbl: 0 for lbl in labels}
            for rar in VALID_RARITIES:
                by_primary_rarity[(ptype, rar)] = dict(uniform)
            continue

        detected = [detect_structural_subtype(ptype, ot) for ot in sub.get("oracle_text", "")]
        sub["_subtype"] = detected
        raw_counts = {lbl: int((sub["_subtype"] == lbl).sum()) for lbl in labels}
        counts_summary[ptype] = raw_counts

        total = float(sum(raw_counts.values()))
        # Mild Laplace smoothing at primary level so rare subtypes remain representable
        g_probs = {lbl: (raw_counts[lbl] + 0.5) / (total + 0.5 * len(labels)) for lbl in labels}
        global_by_primary[ptype] = g_probs

        for rar in VALID_RARITIES:
            rsub = sub[sub["rarity_name"] == rar]
            rcnt = {lbl: int((rsub["_subtype"] == lbl).sum()) for lbl in labels}
            rtot = float(sum(rcnt.values()))
            post = {
                lbl: (rcnt[lbl] + alpha_rarity * g_probs[lbl]) / (rtot + alpha_rarity)
                for lbl in labels
            }
            norm = sum(post.values())
            by_primary_rarity[(ptype, rar)] = {lbl: p / norm for lbl, p in post.items()}

    return {
        "subtypes_by_primary": {k: list(v) for k, v in SUBTYPES_BY_PRIMARY.items()},
        "global_by_primary": global_by_primary,
        "by_primary_rarity": by_primary_rarity,
        "counts_summary": counts_summary,
        "n_samples": int(len(df[df["primary_type"].isin(SUBTYPES_BY_PRIMARY.keys())])),
    }


def sample_structural_subtype(
    subtype_model: dict[str, Any],
    primary_type: str,
    type_tags: list[str] | None,
    rarity: str,
    cmc: int,
    rng: np.random.Generator | None = None,
    max_tags_by_rarity: dict[str, int] | None = None,
    subtype_boost: dict[str, float] | None = None,
) -> str | None:
    """
    Sample a structural subtype ('Aura', 'Saga', 'Equipment', 'Vehicle') or None.

    Respects MTG legality and tag-cap constraints:
    - Only applies to non-creature, non-land Enchantment / Artifact cards without an existing structural subtype.
    - Respects `max_tags_by_rarity` so adding the tag never breaks rarity tag caps.
    - Vehicles and Sagas require cmc >= 2; Equipment requires cmc >= 1; Auras require cmc >= 1.
    """
    if primary_type not in SUBTYPES_BY_PRIMARY:
        return None
    tags = parse_list_field(type_tags)
    if any(t in ("Creature", "Land", "Aura", "Saga", "Equipment", "Vehicle") for t in tags):
        return None

    caps = max_tags_by_rarity if max_tags_by_rarity is not None else MAX_TAGS_BY_RARITY
    if len(tags) >= caps.get(str(rarity).lower(), 2):
        return None

    rng = rng if rng is not None else np.random.default_rng()
    rar = str(rarity).lower()
    dist = dict(
        subtype_model.get("by_primary_rarity", {}).get(
            (primary_type, rar),
            subtype_model.get("global_by_primary", {}).get(primary_type, {"none": 1.0}),
        )
    )

    # Apply CMC feasibility gates
    if cmc < 1:
        for k in ("Aura", "Saga", "Equipment", "Vehicle"):
            dist.pop(k, None)
    elif cmc < 2:
        dist.pop("Vehicle", None)
        dist.pop("Saga", None)

    # Optional theme multiplier (e.g., artifacts_matter boosts Equipment/Vehicle)
    if subtype_boost:
        for k, mult in subtype_boost.items():
            if k in dist:
                dist[k] = max(0.0, float(dist[k]) * float(mult))

    labels = list(dist.keys())
    weights = np.array([max(0.0, float(dist[k])) for k in labels], dtype=float)
    total = float(weights.sum())
    if total <= 0.0:
        return None
    probs = weights / total
    choice = str(rng.choice(labels, p=probs))
    return None if choice == "none" else choice


def sample_vehicle_stats(
    cmc: int,
    rarity: str,
    rng: np.random.Generator | None = None,
) -> tuple[int, int, int]:
    """
    Sample realistic MTG Vehicle (power, toughness, crew_cost).

    Vehicles are above-rate bodies balanced by requiring creatures to crew them:
    - CMC 2: ~3/3 (Crew 1)
    - CMC 3: ~4/3 or 4/4 (Crew 2)
    - CMC 4: ~5/4 or 5/5 (Crew 2-3)
    - CMC 5+: ~6/5 to 7/6 (Crew 3)
    """
    rng = rng if rng is not None else np.random.default_rng()
    rarity_bonus = {"common": 0, "uncommon": 1, "rare": 1, "mythic": 2}.get(str(rarity).lower(), 0)
    eff_cmc = max(2, min(7, int(cmc)))

    # Total P+T is ~2*cmc + 2 + rarity_bonus with +/- 1 stochastic jitter
    jitter = int(rng.choice([-1, 0, 0, 1]))
    total_stats = max(5, min(15, 2 * eff_cmc + 2 + rarity_bonus + jitter))

    # Vehicles skew slightly power-forward or square (e.g., 4/3, 5/4, 4/4)
    power = int(np.ceil(total_stats / 2))
    toughness = total_stats - power
    if int(rng.integers(0, 3)) == 0 and power > 2:
        power -= 1
        toughness += 1

    power = max(2, power)
    toughness = max(2, toughness)
    crew_cost = max(1, min(4, (eff_cmc // 2) + (1 if total_stats >= 10 else 0)))
    return power, toughness, crew_cost
