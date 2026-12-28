# How the generator distributes creature abilities

## Plan

Trace the [draw study](draw_variants.md) discrepancy upstream of body pricing at `b8e3295`. Keep every model, generator setting and reserved expansion unchanged. Work with common and uncommon creatures in validated first drafts.

1. Reproduce seeds 361–400 and check the findings on fresh seeds 401–440. Compare with the same 735 printed development designs from 2024 through June 2025. Use 2020–23 as a second reference. Observe keyword and ability selection, pairing of triggers with effects, and final rules before the body budget.
2. Count abilities, timing, conditions, effect families and common combinations on both sides using the same readers. Show coverage, including blank text and rules outside the supported vocabulary. Check whether a primary-effect rule hides draw in multi-effect designs.
3. Compare rates per creature at matched casting color, mana value (six and above pooled) and rarity. Require five printed examples per group and weight by generated exposure. Report absolute differences and 90% intervals from resampling printed sets and draft seeds. Check color, cost and rarity separately. Keep raw shares among draw cards separate from rates across all creatures.
4. Trace the origin of each self-entry instruction. Distinguish explicitly paired tags, triggers receiving a default effect and leftover effects assigned to entry. Measure whether the excess survives when only explicit entry triggers count. Inspect whether printed conditions survive the tag representation and whether the current renderer can express them. Treat any removal of rules as a counting diagnostic. No generated cards or prices change.
