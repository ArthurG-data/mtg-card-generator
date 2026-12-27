# Are extra stats cheaper when mana gets harder to reach?

## Plan

Use only the pinned development catalogue. Keep the [locked model](mana_stats.md), generation and the seven reserved sets unchanged. Separate three questions.

1. **Can the mana be available on time?** Follow the [draft simulator convention](draft_simulation.md). Condition on a specific spell being available by its mana-value turn on the play. Draw the other turn + 5 cards from 39. Count the ways to draw enough lands and colored sources in a 40-card deck with 9 and 8 untapped basics. Show 16 and 18 lands as checks. Ignore mulligans, fixing, ramp, card draw and game length. This measures mana availability alone.
2. **Do printed costs show a discount?** Use creatures with one or two colored symbols so the same deck can support every cost. Estimate the price of an additional stat point in a balanced increase, equivalent to half the cost of +1/+1. Allow a change above eight starting stats and repeat at ten. Adjust for body shape, color, rarity, set, type, colored symbol count, ability tier, keywords and frequent rule facts. Test separate slope differences for two matching symbols, two different symbols, classic keywords, recognized entry effects and mana payments in the rules. Compare the 2010s with 2020–June 2025. Check sensitivity to bodies above 13 and to cycling or explicit cost reductions.
3. **Does mana access improve predictions?** Use earlier out-of-sample errors to correct the locked forecast. Compare ordinary calibration, size and ability interactions, adding land availability, and including color requirements. Control for the predicted cost curve so that general nonlinearity has a chance to explain the effect. Average availability over the forecast distribution. Never look up a test creature's printed mana value to compute its features. Fit on 2010–19 for 2020–23, then 2010–23 for 2024–June 2025. Primary comparison is the change in ranked probability score from adding full availability to the interaction model in the last period. Compare with empirical neighbors as well.

These periods have been explored before. The study can measure associations and prediction errors. It cannot identify design intent or actual game outcomes.

### Follow-up checks

After the development comparison, keep all settings from `532d106`. Separate corrections using only forecast mean, size bends and interactions. Apply the same corrections to empirical neighbors. Recheck the two approaches on EOE, SPM and TLA separately from development. Keep the correction fitted to 2010–23 errors and fit the base forecasts on development designs through June 2025. All three expansions have been used for earlier studies. Treat this as supporting evidence.
