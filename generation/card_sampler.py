import numpy as np


def sample_combo_tags(combo_models, rarity_name: str, primary: str, rng=None):
    rng = rng or np.random.default_rng()

    combos = combo_models["combos_by_primary"].get(primary, ["none"])
    probs = combo_models["combo_post"][primary].loc[rarity_name, combos].values
    combo = rng.choice(combos, p=probs)

    tags = [] if combo == "none" else combo.split("+")
    return combo, tags


def sample_primary(primary_model, rarity_name: str, rng=None) -> str:
    rng = rng or np.random.default_rng()
    primaries = primary_model["primaries"]
    df = primary_model["posterior_mean"]
    primaries = [p for p in primaries if p in df.columns]

    probs = df.loc[rarity_name, primaries].to_numpy()
    return rng.choice(primaries, p=probs)


def sample_primary_and_tags_with_combo(
    primary_models,
    combo_models,
    spell_primaries,
    rarity_name: str,
    rng=None,
):
    rng = rng or np.random.default_rng()

    primaries = primary_models["primaries"]
    post_df = primary_models.get("posterior_mean", primary_models.get("primary_post"))
    if post_df is None:
        raise KeyError("primary_models must contain 'posterior_mean'")
    primary_probs = post_df.loc[rarity_name, primaries].to_numpy()
    primary = rng.choice(primaries, p=primary_probs)

    if primary in spell_primaries:
        return primary, []

    _, tags = sample_combo_tags(combo_models, rarity_name, primary, rng=rng)
    return primary, tags


def sample_mythic_cmc_ramp(p_cmc, bin_labels, mythic_ramp_weight, rng):
    weighted = np.array(
        [p_cmc[i] * mythic_ramp_weight.get(b, 1.0) for i, b in enumerate(bin_labels)],
        dtype=float,
    )

    if weighted.sum() == 0:
        weighted = np.array([mythic_ramp_weight.get(b, 1.0) for b in bin_labels], dtype=float)

    weighted = weighted / weighted.sum()
    return rng.choice(bin_labels, p=weighted)