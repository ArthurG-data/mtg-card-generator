# Learning when creature effects happen

## Plan

Follow the [ability distribution audit](ability_distribution.md) at `baeb89d`. Keep the selected effects, colors, costs, keywords and frozen price models fixed. Test whether learning the rest of an ability together can correct the timing errors. This is a study only.

1. Link an effect to the trigger, prerequisite and amount in its own rules paragraph. Start with draw, creature tokens, +1/+1 counters, life gain and scry or surveil. Separate entry, death, attack, activation, other entries and other events. Keep unknown rules distinct from empty text. Exclude fixed starting counters and distinguish filtering from pure draw.
2. Score printed instructions from 2020–21, 2022–23 and 2024–June 2025 using only earlier designs for each fit. Compare separate distributions with successively linking timing to the effect, adding mana value, linking prerequisites to timing and linking quantity to timing. Pool sparse observations. Use joint log loss conditional on the effect, with paired uncertainty by printed set. Check results by family and period.
3. Replay 40 fresh first drafts (441–480) under the current renderer, linked timing, timing with prerequisites and the full model including quantity. Use the pre-2024 fit, shared random draws and bounded templates. Keep unsupported instructions intact and record coverage. Check each complete set and rebuild starting bodies with the same pre-2024 pricing model and random seeds.
4. Match printed 2024–June 2025 creatures to generated slots by casting color, mana value (6+ pooled) and rarity, requiring five printed designs. Check entry frequency by mana, unconditional and total draw, blanks, duplicate entry triggers, changes to repeatable effects and the joint distribution of starting power and toughness. Prefer improvements that survive the printed and draft checks. Leave the seven reserved expansions and production unchanged.
