# Does the affinity budget transfer to other cost reductions?

## Plan

Repeat the [affinity experiment](flex_cost.md) on original common and uncommon designs in the development catalogue. Measure starting power plus toughness (P+T) after fixing entry counters once. Remove only the cost-reduction line and its associated keyword metadata before quoting the remaining rules. Exclude assist, which depends on another player, and cards combining the discount with cycling. Keep affinity as a reference and exclude it from the primary transfer score.

- Separate convoke, delve, improvise, emerge and affinity. Classify explicit reductions on the spell itself by graveyard dependence (including mixed conditions), battlefield state including devotion or party, or other events such as attacks and deaths.
- Use the same ordinary comparison pool and quadratic rules-adjusted P+T forecast as before. For 2013–19, fit on comparison cards from 2010 through the preceding year. For 2020–23 and 2024–June 2025, freeze the fits at the respective cutoffs. Test printed mana value and one, two or three generic mana lower, respecting colored symbols.
- Primary comparison on non-affinity designs at four through seven mana in 2020–June 2025: does a fixed one-mana reduction beat printed cost on mean squared error? Report absolute error, signed bias, counts and paired 90% intervals from resampling whole sets. Compare a shared discount with separate discounts and partial pooling. Fit all choices using earlier forecast errors only. Include affinity in the earlier pool. Break ties toward smaller discounts. For partial pooling add the average loss of five pooled examples to each group's sum of losses. Fall back to the shared choice for unseen mechanisms.
- Repeat on the separate mana slot model. Report earlier-only examples as descriptive checks. For a separate three-to-nine-mana sensitivity check, extend the final six-to-seven slope linearly above seven and report how it behaves on ordinary expensive cards. Keep extrapolations separate from the main conclusion.

A discount here is a candidate starting-body budget in mana units. The data contain no record of actual mana spent. No generation settings change and the seven reserved expansions stay closed.
