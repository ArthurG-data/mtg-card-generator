# Validating generated creature bodies

## Plan

Freeze the implementation at `1033d7e`. Use the bundled development designs, leave the seven reserved expansions closed and make no changes to generation. Count starting stats with fixed entry counters once, before triggers.

1. **Historical replay.** Fit on designs before 2024. Replay the 735 designs from 2024 through June 2025 with their original cost, rarity, frame and rules. Count actual pairs excluded by the sampling support rule. Compare the distribution using rarity alone and the distribution using color and rarity with the same price model. Trace the five-power deficit in black by mana, rarity and set. Compare the raw frequencies with the probabilities after conditioning on price. Check how much changes when the three-design minimum is relaxed for diagnosis.
2. **Paired generation.** Use seeds 201–240 for 40 complete first drafts of 249 cards. Compare the default generator, a color budget fitted before 2024, and the current color budget. Use identical costs, rules and seeds. Validate every set and include fallback bodies. Measure the effect of the generator's combat and counter restrictions. Only the budget in the earlier fit is restricted to earlier data. The surrounding generator can have seen newer cards.
3. **Primary measure.** Compare exact joint power/toughness distributions using total variation distance within groups of casting color (five monocolors, multicolor, colorless), mana value (six and above pooled) and rarity. Include groups with at least five historical cards. Weight groups by generated count. Lower is better. Compare the earlier fit to default first. Report coverage, both stat means, frequency of five or more power, and breakdowns by color, mana and rarity. Check paired seed batches and resample whole generated and printed sets to assess uncertainty. Scarce reference cards cause distance even for a well calibrated generator.

These are development checks of design distributions. They do not measure gameplay strength.
