import numpy as np

def sample_combo_tags(combo_models
                      , rarity_name: str
                      , primary: str, rng=None):
    rng = rng or np.random.default_rng()

    combos = combo_models["combos_by_primary"].get(primary, ["none"])
    probs = combo_models["combo_post"][primary].loc[rarity_name, combos].values
    combo = rng.choice(combos, p=probs)

    tags = [] if combo == "none" else combo.split("+")
    return combo, tags

def sample_primary(primary_model
                   , rarity_name: str
                   , rng=None) -> str:
    rng = rng or np.random.default_rng()
    primaries = primary_model["primaries"]
    df = primary_model["posterior_mean"]
    primaries = [p for p in primaries if p in df.columns]

    probs = df.loc[rarity_name, primaries].to_numpy()
    return rng.choice(primaries, p=probs)

def sample_primary_and_tags_with_combo(primary_models
                                       , combo_models
                                       , spell_primaries
                                       , rarity_name: str, rng=None):
    rng = rng or np.random.default_rng()

    primaries = primary_models["primaries"]
    primary_probs = primary_models["primary_post"].loc[rarity_name].values
    primary = rng.choice(primaries, p=primary_probs)

    # force spells to have none
    if primary in spell_primaries:
        return primary, []

    _, tags = sample_combo_tags(combo_models, rarity_name, primary, rng=rng)
    return primary, tags

def sample_mythic_cmc_ramp(p_cmc, bin_labels, mythic_ramp_weight, rng):
    # apply ramp weights
    weighted = np.array([
        p_cmc[i] * mythic_ramp_weight[b]
        for i, b in enumerate(bin_labels)
    ])

    # safety: if everything zeroed, fallback
    if weighted.sum() == 0:
        weighted = np.array(list(mythic_ramp_weight.values()))

    weighted = weighted / weighted.sum()
    return rng.choice(bin_labels, p=weighted)