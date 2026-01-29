import pandas as pd
import numpy as np

def sample_set(
    n_cards: int,
    rarity_counts: dict,          # e.g. {"common": 101, "uncommon": 80, "rare": 53, "mythic": 15}
    primary_model: dict,          # output of fit_primary_model(...)
    combo_models: dict, 
       # output of fit_combo_model(...)
    set_name: str = "GENERATED_SET",
    rng=None
) -> pd.DataFrame:
    rng = rng or np.random.default_rng()

    # Sanity: rarity counts should sum to n_cards
    if sum(rarity_counts.values()) != n_cards:
        raise ValueError(f"rarity_counts sums to {sum(rarity_counts.values())}, expected {n_cards}")

    rows = []
    for rarity, n in rarity_counts.items():
        for _ in range(n):
            # sample primary
            primaries = primary_model["primaries"]
            probs = primary_model["posterior_mean"].loc[rarity, primaries].values
            primary = rng.choice(primaries, p=probs)

            # sample tags via combo model (spells will naturally map to 'none' if you set allowed combos)
            combos = combo_models["combos_by_primary"].get(primary, ["none"])
            combo_probs = combo_models["combo_post"][primary].loc[rarity, combos].values
            combo = rng.choice(combos, p=combo_probs)

            tags = [] if combo == "none" else combo.split("+")

            rows.append({
                "set_name": set_name,
                "rarity_name": rarity,
                "primary_type": primary,
                "type_tags": tags,
                "combo_key": combo
            })

    return pd.DataFrame(rows)

def sample_set_with_cmc(
    rarity_counts: dict[str, int],
    primary_model: dict,
    combo_models: dict,
    cmc_model: dict,
    mythic_ramp_weight: dict,
    set_name: str = "GENERATED_SET",
    rng=None,
    max_cmc: int = 10,  # cap for sampling from 6+
):
    from generation.card_sampler import sample_mythic_cmc_ramp
    rng = rng or np.random.default_rng()

    bin_labels = cmc_model["cmc_labels"]
    primaries = primary_model["primaries"]

    rows = []
    for rarity, n in rarity_counts.items():
        for _ in range(n):
            # 1) sample primary
            p_primary = primary_model["posterior_mean"].loc[rarity, primaries].values
            primary = rng.choice(primaries, p=p_primary)
            
            # 2) sample combo -> tags
            combos = combo_models["combos_by_primary"].get(primary, ["none"])
            p_combo = combo_models["combo_post"][primary].loc[rarity, combos].values
            combo = rng.choice(combos, p=p_combo)
            tags = [] if combo == "none" else combo.split("+")



    
            # 3) sample cmc_bin -> cmc
            if primary == "Land":
                        cmc_bin = "0"
                        cmc = 0
            else:
                row_key = (rarity, primary)

                if row_key in cmc_model["posterior_mean"].index:
                    p_cmc = cmc_model["posterior_mean"].loc[row_key, bin_labels].values
                else:
                    # fallback: use base prior for this primary (if available), else uniform
                    if primary in cmc_model["base_prior_p_by_primary"]:
                        base_p = cmc_model["base_prior_p_by_primary"][primary]
                        p_cmc = base_p / base_p.sum()
                    else:
                        p_cmc = np.ones(len(bin_labels)) / len(bin_labels)
                if rarity == "mythic":
                    cmc_bin = sample_mythic_cmc_ramp(p_cmc, bin_labels,mythic_ramp_weight, rng)
                else:
                    cmc_bin = rng.choice(bin_labels, p=p_cmc)

            if cmc_bin == "6+":
                cmc = int(rng.integers(6, max_cmc + 1))  # 6..max_cmc
            else:
                cmc = int(cmc_bin)

            rows.append({
                "set_name": set_name,
                "rarity_name": rarity,
                "primary_type": primary,
                "combo_key": combo,
                "type_tags": tags,
                "cmc_bin": cmc_bin,
                "cmc": cmc,
            })
                              

    return pd.DataFrame(rows)