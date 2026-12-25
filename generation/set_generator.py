from typing import Optional
import numpy as np
import pandas as pd


def sample_set(
    n_cards: int,
    rarity_counts: dict,
    primary_model: dict,
    combo_models: dict,
    set_name: str = "GENERATED_SET",
    rng=None,
) -> pd.DataFrame:
    rng = rng or np.random.default_rng()

    if sum(rarity_counts.values()) != n_cards:
        raise ValueError(f"rarity_counts sums to {sum(rarity_counts.values())}, expected {n_cards}")

    rows = []
    primaries = primary_model["primaries"]
    for rarity, n in rarity_counts.items():
        for _ in range(n):
            probs = primary_model["posterior_mean"].loc[rarity, primaries].values
            primary = str(rng.choice(primaries, p=probs))

            combos = combo_models["combos_by_primary"].get(primary, ["none"])
            combo_probs = combo_models["combo_post"][primary].loc[rarity, combos].values
            combo = str(rng.choice(combos, p=combo_probs))

            tags = [] if combo == "none" else combo.split("+")

            rows.append(
                {
                    "set_name": set_name,
                    "rarity_name": rarity,
                    "primary_type": primary,
                    "type_tags": tags,
                    "combo_key": combo,
                }
            )

    return pd.DataFrame(rows)


def _sample_tail_cmc(cmc_model: dict, tail_floor: int, max_cmc: int, rng: np.random.Generator) -> int:
    """Sample CMC for the open-ended tail bin ('6+') from empirical frequencies when available."""
    if "tail_cmc_values" in cmc_model and "tail_cmc_probs" in cmc_model:
        vals = np.asarray(cmc_model["tail_cmc_values"], dtype=int)
        probs = np.asarray(cmc_model["tail_cmc_probs"], dtype=float)
        if len(vals) > 0 and probs.sum() > 0:
            probs = probs / probs.sum()
            return int(rng.choice(vals, p=probs))
    return int(rng.integers(tail_floor, max(tail_floor, max_cmc) + 1))


def sample_set_with_cmc(
    rarity_counts: dict[str, int],
    primary_model: dict,
    combo_models: dict,
    cmc_model: dict,
    mythic_ramp_weight: Optional[dict] = None,
    set_name: str = "GENERATED_SET",
    rng=None,
    max_cmc: int = 10,
) -> pd.DataFrame:
    """
    Generate a set skeleton with rarity, primary_type, type_tags, combo_key, cmc_bin, and cmc.

    Note: mythic_ramp_weight defaults to None because cmc_model is already rarity-conditioned.
    Pass a weight dict explicitly only if you intentionally want to override mythic CMC weights.
    """
    from generation.card_sampler import sample_mythic_cmc_ramp

    rng = rng or np.random.default_rng()
    bin_labels = cmc_model["cmc_labels"]
    primaries = primary_model["primaries"]
    tail_label = next((b for b in bin_labels if "+" in str(b)), None)
    tail_floor = int(str(tail_label).replace("+", "")) if tail_label else 6

    rows = []
    for rarity, n in rarity_counts.items():
        for _ in range(n):
            p_primary = primary_model["posterior_mean"].loc[rarity, primaries].values
            primary = str(rng.choice(primaries, p=p_primary))

            combos = combo_models["combos_by_primary"].get(primary, ["none"])
            p_combo = combo_models["combo_post"][primary].loc[rarity, combos].values
            combo = str(rng.choice(combos, p=p_combo))
            tags = [] if combo == "none" else combo.split("+")

            if primary == "Land" or "Land" in tags:
                cmc_bin = "0"
                cmc = 0
            else:
                row_key = (rarity, primary)
                if row_key in cmc_model["posterior_mean"].index:
                    p_cmc = cmc_model["posterior_mean"].loc[row_key, bin_labels].values
                elif primary in cmc_model["base_prior_p_by_primary"]:
                    base_p = cmc_model["base_prior_p_by_primary"][primary]
                    p_cmc = base_p / base_p.sum()
                else:
                    p_cmc = np.ones(len(bin_labels)) / len(bin_labels)

                if rarity == "mythic" and mythic_ramp_weight is not None:
                    cmc_bin = str(sample_mythic_cmc_ramp(p_cmc, bin_labels, mythic_ramp_weight, rng))
                else:
                    cmc_bin = str(rng.choice(bin_labels, p=p_cmc))

                if tail_label is not None and cmc_bin == tail_label:
                    cmc = _sample_tail_cmc(cmc_model, tail_floor=tail_floor, max_cmc=max_cmc, rng=rng)
                else:
                    cmc = int(cmc_bin)

            rows.append(
                {
                    "set_name": set_name,
                    "rarity_name": rarity,
                    "primary_type": primary,
                    "combo_key": combo,
                    "type_tags": tags,
                    "cmc_bin": cmc_bin,
                    "cmc": cmc,
                }
            )

    return pd.DataFrame(rows)


def sample_set_with_stats(
    rarity_counts: dict[str, int],
    primary_model: dict,
    combo_models: dict,
    cmc_model: dict,
    stats_model: dict,
    power_share_config: Optional[dict] = None,
    keyword_model: Optional[dict] = None,
    cost_model: Optional[dict] = None,
    set_name: str = "GENERATED_SET",
    rng=None,
    max_cmc: int = 10,
) -> pd.DataFrame:
    """
    End-to-end Phase 1/2 generator: samples a full set skeleton plus color
    assignment, optional color-pie-legal creature keywords & abilities with
    mean-centered stat-budget tradeoffs, and valid integer Power/Toughness.
    """
    from generation.keyword_sampler import (
        apply_stat_budget,
        compute_kit_stat_cost,
        sample_creature_abilities,
        sample_creature_keywords,
    )
    from generation.power_share_sampler import sample_power_share
    from generation.stats_sampler import sample_stats_from_model, split_stats_to_power_toughness

    rng = rng or np.random.default_rng()
    df = sample_set_with_cmc(
        rarity_counts=rarity_counts,
        primary_model=primary_model,
        combo_models=combo_models,
        cmc_model=cmc_model,
        mythic_ramp_weight=None,
        set_name=set_name,
        rng=rng,
        max_cmc=max_cmc,
    )

    available_colors = (
        [c for c in ["W", "U", "B", "R", "G"] if c in power_share_config]
        if power_share_config
        else ["W", "U", "B", "R", "G"]
    )

    colors = []
    stats_list = []
    powers = []
    toughnesses = []
    keywords_list = []
    abilities_list = []
    kit_costs = []

    for _, row in df.iterrows():
        is_land = row["primary_type"] == "Land" or "Land" in row["type_tags"]
        is_creature = row["primary_type"] == "Creature" or "Creature" in row["type_tags"]

        if is_land:
            color = "C"
        else:
            color = str(rng.choice(available_colors))
        colors.append(color)

        if is_creature:
            cmc_val = int(row["cmc"])
            cmc_for_stats = str(max(1, cmc_val)) if cmc_val < 7 else "7+"
            base_stats = int(
                sample_stats_from_model(
                    stats_model=stats_model,
                    rarity=row["rarity_name"],
                    cmc_bin=cmc_for_stats,
                    n_samples=1,
                    rng=rng,
                )[0]
            )

            if keyword_model is not None:
                kws = sample_creature_keywords(keyword_model, color=color, rarity=row["rarity_name"], rng=rng)
                abs_tags = sample_creature_abilities(keyword_model, color=color, rarity=row["rarity_name"], rng=rng)
            else:
                kws = []
                abs_tags = []

            if cost_model is not None and keyword_model is not None:
                total_stats, kit_cost = apply_stat_budget(
                    base_stats=base_stats,
                    keywords=kws,
                    abilities=abs_tags,
                    cost_model=cost_model,
                    rarity=row["rarity_name"],
                    cmc=cmc_val,
                )
            else:
                total_stats = base_stats
                kit_cost = compute_kit_stat_cost(kws, abs_tags, cost_model) if cost_model is not None else 0.0

            if power_share_config and color in power_share_config:
                share = float(sample_power_share(color, power_share_config, n=1, rng=rng))
            else:
                share = 0.5

            # Defenders naturally skew toward toughness (walls rarely have power > toughness)
            if "Defender" in kws:
                share = min(share * 0.45, 0.35)

            p, t = split_stats_to_power_toughness(total_stats, share)
            stats_list.append(p + t)
            powers.append(p)
            toughnesses.append(t)
            keywords_list.append(kws)
            abilities_list.append(abs_tags)
            kit_costs.append(kit_cost)
        else:
            stats_list.append(None)
            powers.append(None)
            toughnesses.append(None)
            keywords_list.append([])
            abilities_list.append([])
            kit_costs.append(None)

    df["color"] = colors
    df["stats"] = pd.Series(stats_list, dtype="Int64")
    df["power"] = pd.Series(powers, dtype="Int64")
    df["toughness"] = pd.Series(toughnesses, dtype="Int64")
    if keyword_model is not None or cost_model is not None:
        df["keywords"] = keywords_list
        df["abilities"] = abilities_list
        df["kit_stat_cost"] = pd.Series(kit_costs, dtype="Float64")
    return df