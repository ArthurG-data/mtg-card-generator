# What do printed creatures do most often, and does the generator do it?

## Plan

The kicker studies ([price](kicker_price.md), spell price and cost colour) spent three rounds on a mechanic that 67 creatures carry. This census ranks everything a creature's rules can do by how often print does it, so that work starts with the most common kinds. Kicker is set aside. Keep it offline, keep production defaults and the `color_power_v2` forecasts fixed and leave the seven reserved expansions closed.

1. **Fix the two samples.** Printed: common and uncommon creatures from 2024 to June 2025 in the development catalogue. Generated: common and uncommon creatures in the first drafts of seeds 521–560 under the generator's defaults. Add the `vocabulary` variant of the [set mechanic replay](set_mechanics.md) on the same drafts, as the latest offline experiment.
2. **Read every text the same way.** Use the package reader that the fixed price model uses. Record for each creature: each classic keyword, each named mechanic and ability word, each timing, each effect and each pair of timing and effect. Add blank text, unread text and the number of abilities from the [count study](creature_ability_counts.md).
3. **Compare on matched slots.** Match by colour, mana value and rarity, in cells with at least five printed designs, and weight the printed designs to the generated mix. Report creatures per 100, the gap generated minus printed, and 90% intervals from reweighting whole printed sets and seeds. Report the printed rate of 2020–23 beside it, as a check that a kind is common in more than one period.
4. **Rank by how common a kind is in print.** Call a kind common when at least 5 of 100 printed creatures have it. List the common kinds of each family: keywords, timings, effects and pairs. List kinds the generator makes on at least 5 of 100 creatures that print rarely has.
5. **Count named mechanics and ability words over the whole sample.** For 2010 to June 2025, give creatures, sets and years for each. This shows which ones recur across sets and which belong to one set.
6. **Decide where to start.** Start with the common kind whose gap is largest and whose interval excludes zero. Give the order of the next ones. Say for each whether the generator can write it today, and whether the fixed model prices it. Deliver code, tests, saved results and graphs.
