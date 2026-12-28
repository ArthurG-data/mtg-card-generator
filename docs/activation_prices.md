# What changes when the same effect requires activation?

## Plan

Keep the vanilla and keyword reference from `40226bc` and the color frequencies fixed. Use development data only. Leave the seven reserved expansions closed.

1. Identify creatures with a single non-keyword paragraph. Compare literal entry effects against activated effects with the same normalized instructions after the trigger or payment. Exclude variable and unrecognized payments. Separate fixed mana, tapping, sacrificing the source, and sacrificing something else. A reusable source can still face other restrictions. Count exact matches on stats, symbols, rarity, frame and keywords. Where these are scarce, compare printed mana minus the frozen keyword quote within shared effects. Show the available evidence before interpreting a payment difference.
2. Check the 2020–23 and 2024–June 2025 periods separately. Report the error in the predicted mana addition by payment. For context, compare earlier designs as well. Do not infer a separate repeatability price when a payment already determines whether the source survives.
3. Compare the current forecast with keeping 0%, 25%, 50%, 75% or 100% of the final ability adjustment on eligible activations. Use the [previous selection rule](ability_pricing.md) on 2020–23 only. Also try selecting by payment group with a minimum of 20 observations and the pooled choice elsewhere. Leave entry effects alone. Compare to the exploratory 75% weight on single-paragraph commons. Check both mana RPS and joint power/toughness Brier scores in the later period with paired 90% intervals resampling sets.
4. Check the same policies on paired generated sets with pre-2024 prices and identical random draws. Compare exact pair frequencies in the [validation groups](color_validation.md). Keep fallback slots and verify legality. No change to generation in this study.
