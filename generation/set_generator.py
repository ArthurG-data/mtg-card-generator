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
    mythic_ramp_weight: dict | None = None,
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
    power_share_config: dict | None = None,
    keyword_model: dict | None = None,
    cost_model: dict | None = None,
    color_model: dict | None = None,
    set_name: str = "GENERATED_SET",
    rng=None,
    max_cmc: int = 10,
    mana_cost_model: dict | None = None,
    synthesize_cards: bool = True,
    fixed_slots: pd.DataFrame | None = None,
    triple_weights: dict[str, float] | None = None,
    color_caps: dict[str, int] | None = None,
    trace_budget: bool = False,
    budget_builder=None,
) -> pd.DataFrame:
    """
    End-to-end Phase 1/2/2.5/3 generator: samples a full set skeleton plus
    color identity (mono, multicolor, colorless), CMC-conditioned color-pie-legal
    creature keywords & abilities with unbiased stochastic stat budgeting,
    size- and color-aware integer Power/Toughness splits, empirical colored mana
    costs, type lines, self-consistent rules text, Planeswalker loyalty, and
    set-unique card names.

    Phase 3 parameters (`mana_cost_model`, `synthesize_cards`) are appended after
    the Phase 2.5 positional signature for backward compatibility, and Phase 3
    text/cost synthesis runs on a separate derived RNG stream so toggling
    `synthesize_cards` never perturbs skeleton, color, or stat sampling.

    An optional `budget_builder` replaces creature bodies once costs and rules text
    exist. It draws from its own stream, so the rest of the set is unchanged.
    """
    from generation.keyword_sampler import (
        apply_stat_budget,
        compute_kit_stat_cost,
        sample_creature_abilities,
        sample_creature_keywords,
    )
    from generation.name_generator import synthesize_card_name
    from generation.stats_sampler import (
        get_baseline_stats,
        sample_power_toughness_split,
        sample_stats_from_model,
    )
    from generation.text_synthesizer import synthesize_card_rules
    from models.color_model import parse_color_key, sample_card_colors
    from models.mana_cost_model import synthesize_mana_cost
    from utils.constants import (
        COMBAT_ABILITIES_REQUIRE_POWER,
        COMBAT_KEYWORDS_REQUIRE_POWER,
    )

    rng = rng or np.random.default_rng()
    if fixed_slots is not None:
        # Redraw the creature kit or spell effect within an existing slot.
        df = fixed_slots.reset_index(drop=True).copy()
    else:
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
    if not available_colors:
        available_colors = ["W", "U", "B", "R", "G"]

    color_strs = []
    colors_lists = []
    stats_list = []
    powers = []
    toughnesses = []
    keywords_list = []
    abilities_list = []
    kit_costs = []
    traces = []

    for _, row in df.iterrows():
        is_land = row["primary_type"] == "Land" or "Land" in row["type_tags"]
        is_creature = row["primary_type"] == "Creature" or "Creature" in row["type_tags"]
        cmc_val = int(row["cmc"])

        if fixed_slots is not None:
            color, c_list = row["color"], list(row["colors"])
        elif color_model is not None:
            cap = (color_caps or {}).get(row["rarity_name"], cmc_val)
            color, c_list = sample_card_colors(
                color_model=color_model,
                primary_type=row["primary_type"],
                type_tags=row["type_tags"],
                rarity=row["rarity_name"],
                rng=rng,
                max_colors=None if is_land else min(cap, cmc_val),
                cmc=None if is_land else cmc_val,
            )
        elif is_land or cmc_val == 0:
            color, c_list = "C", []
        else:
            color = str(rng.choice(available_colors))
            c_list = parse_color_key(color)

        # Condition only the identity of an existing three-color nonland slot.
        # Draw before the color pie, stat split, mana cost and rules are synthesized.
        if triple_weights and fixed_slots is None and not is_land and len(c_list) == 3:
            color = str(rng.choice(list(triple_weights), p=list(triple_weights.values())))
            c_list = parse_color_key(color)
        color_strs.append(color)
        colors_lists.append(c_list)

        trace = None
        if is_creature:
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
                kws = sample_creature_keywords(
                    keyword_model,
                    color=c_list if c_list else "C",
                    rarity=row["rarity_name"],
                    rng=rng,
                    cmc=cmc_val,
                )
                abs_tags = sample_creature_abilities(
                    keyword_model,
                    color=c_list if c_list else "C",
                    rarity=row["rarity_name"],
                    rng=rng,
                    cmc=cmc_val,
                    keywords=kws,
                )
            else:
                kws = []
                abs_tags = []

            if cost_model is not None and keyword_model is not None:
                trace = {} if trace_budget else None
                total_stats, kit_cost = apply_stat_budget(
                    trace=trace,
                    base_stats=base_stats,
                    keywords=kws,
                    abilities=abs_tags,
                    cost_model=cost_model,
                    rarity=row["rarity_name"],
                    cmc=cmc_val,
                    rng=rng,
                )
            else:
                total_stats = base_stats
                kit_cost = (
                    compute_kit_stat_cost(kws, abs_tags, cost_model, cmc=cmc_val)
                    if cost_model is not None
                    else 0.0
                )

            requires_power = any(k in COMBAT_KEYWORDS_REQUIRE_POWER for k in kws) or any(
                a in COMBAT_ABILITIES_REQUIRE_POWER for a in abs_tags
            )
            min_power = 1 if requires_power else 0

            p, t = sample_power_toughness_split(
                total_stats=total_stats,
                color=color,
                power_share_config=power_share_config,
                has_defender=("Defender" in kws),
                min_power=min_power,
                rng=rng,
            )
            if trace is not None:
                trace["baseline"] = get_baseline_stats(stats_model, row["rarity_name"], cmc_for_stats)
                trace["sample_delta"] = base_stats - trace["baseline"]
                trace["split_delta"] = p + t - total_stats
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
        if trace_budget:
            traces.append(trace)

    if trace_budget:
        df["_stat_trace"] = traces

    df["color"] = color_strs
    df["colors"] = colors_lists
    df["stats"] = pd.Series(stats_list, dtype="Int64")
    df["power"] = pd.Series(powers, dtype="Int64")
    df["toughness"] = pd.Series(toughnesses, dtype="Int64")
    if keyword_model is not None or cost_model is not None:
        df["keywords"] = keywords_list
        df["abilities"] = abilities_list
        df["kit_stat_cost"] = pd.Series(kit_costs, dtype="Float64")

    if synthesize_cards:
        # Independent derived RNG stream so synthesis never alters skeleton/stat draws (M1)
        synth_seed = int(rng.integers(0, 2**32 - 1))
        synth_rng = np.random.default_rng(synth_seed)

        card_names = []
        mana_costs = []
        type_lines = []
        oracle_texts = []
        loyalties = []
        used_names: set[str] = set()

        for i, (_, row) in enumerate(df.iterrows()):
            is_land = row["primary_type"] == "Land" or "Land" in row["type_tags"]
            cmc_val = int(row["cmc"])
            c_list = colors_lists[i]
            kws = keywords_list[i]
            abs_tags = abilities_list[i]

            mc = synthesize_mana_cost(
                cmc=cmc_val,
                colors=c_list,
                rarity=row["rarity_name"],
                mana_cost_model=mana_cost_model,
                is_land=is_land,
                rng=synth_rng,
            )
            rules = synthesize_card_rules(
                primary_type=row["primary_type"],
                type_tags=row["type_tags"],
                colors=c_list,
                cmc=cmc_val,
                rarity=row["rarity_name"],
                keywords=kws,
                abilities=abs_tags,
                rng=synth_rng,
            )
            cname = synthesize_card_name(
                primary_type=row["primary_type"],
                colors=c_list,
                type_tags=row["type_tags"],
                subtype=rules["subtype"],
                rarity=row["rarity_name"],
                used_names=used_names,
                rng=synth_rng,
            )
            mana_costs.append(mc)
            type_lines.append(rules["type_line"])
            oracle_texts.append(rules["oracle_text"])
            loyalties.append(rules["loyalty"])
            card_names.append(cname)

        df["card_name"] = card_names
        df["mana_cost"] = mana_costs
        df["type_line"] = type_lines
        df["oracle_text"] = oracle_texts
        df["loyalty"] = pd.Series(loyalties, dtype="Int64")
        if budget_builder is not None:
            df = budget_builder.apply(df, synth_seed, trace=trace_budget)
    elif budget_builder is not None:
        raise ValueError("A budget needs synthesized costs and rules text")

    return df