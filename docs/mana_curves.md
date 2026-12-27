# Can nonlinear vanilla prices improve modern mana forecasts?

## Comparison plan

Preserve the locked model’s vanilla Student’s t fit, release year, color, colored symbols, rarity, product family and frame. Change only the stat features. Refit the usual Gaussian keyword adjustment and empirical ability residuals after each change. Always score the same cards against the [lock and empirical neighbors](recent_mana.md).

Compare five curves. Three allow the slope to change after three points of power, toughness or both independently. The fourth adds color-specific deviations from both slope changes, sharing multicolor effects equally and shrinking them toward the pooled fit. All four retain the locked green power term. The fifth tests diminishing returns directly. Above three, each additional amount x becomes log(1 + x), including for green power. Use the same threshold throughout to separate ordinary bodies from the sparse upper range. Fit no thresholds on outcomes.

Pick the curve with the lowest full-card ranked probability score on 2020–23. Use 2024–June 2025 to check that choice against both references. Train each forecast only on earlier years. The 2010s are historical context. These are development periods already explored in earlier work. Leave later products and all seven reserved sets out. Do not retune or change generation.

Also report signed bias, absolute error, paired set resampling, and support by stage. Separate eight to ten combined stats from more extreme bodies. Probe a common 2024 expansion creature with one colored symbol, fixing one stat at three and varying the other. Check for implausible price decreases and distinguish fitted effects from actual matched pairs.
