# Why the rules budget produces smaller creatures

**Test the frequency of automatic tokens and counters first.** The [rules budget](rules_budget.md) reduces the body by almost one point of power plus toughness (P+T) on the 676 matched creatures with these effects. The other 2,175 gain 0.065 P+T on average. The generator selects the effects before the budget sees the card.

![Shares of creatures that make tokens or gain counters on entry](distributions/rules-gap-entry.png)

For example, the Wolf at position 45 (zero-based) of seed 1 costs `{3}{G}`, has vigilance and makes a 1/1 Saproling on entry. The old budget gives the Wolf 6 P+T. The new one gives it 5. The Saproling contributes another 2 in both versions. Counting only the Wolf misses what the effect buys.

## How those effects get onto the card

The [creature text generator](../generation/text_synthesizer.py#L343) pairs triggers with effects in a fixed order. A creature with a sampled “when this enters” trigger can get a counter or a token that way. When effects outnumber triggers, the generator also gives leftover tokens and counters an automatic entry trigger.

Replaying that pairing shows that **467 of 676** matched creatures with immediate stats got them from leftover effects. Of these, 238 got counters, 178 made tokens and 51 did both. The other 209 had an explicit trigger. Seeds 41–80 give a similar result (485 of 686). The audit checks each inferred leftover against the rendered text.

For the next experiment, choose timing and effect together when a creature has no trigger available. Compare that policy with today's automatic entry fallback on the same seeds. Keep prices fixed and report body size, immediate stats, the share of creatures with no other text and the number of designs that still fit the budget. Simply deleting effects risks increasing the already large share of creatures with little text.

## What was compared

The audit replays both builders on identical designs from 40 sets of 249 cards. It uses their actual body seeds, retains unchanged bodies when a builder fails and reproduces the [original comparison](rules_budget.md#whole-generated-sets). Both budgets train on cards from before 2024. The rest of the generator has seen newer designs. The reference contains 733 common and uncommon creatures across nine development sets from 2024 through June 2025. All seven reserved sets remain closed.

Each generated card receives the average of at least five printed cards at the same mana value (7+ pooled), flying status and number of other words (0, 1–12 or 13+ under the old reader). Of 3,950 eligible creatures, 2,851 match. The 985 generated creatures with no other words have no qualifying group. Only 12 printed creatures have that little text. All gaps below are **generated minus printed** unless labeled as a change between builders. A negative value means a smaller generated body.

## Could mana or creature type explain it?

![Changes in the mean size gap on matched subsets](distributions/rules-gap-controls.png)

The [starting budget](../models/creature_size.py) already uses mana value, colored symbol count and the share of each distinct color. The reader also adjusts flying by color. Matching the entire cost distinguishes `{2}{G}`, `{1}{G}{G}` and `{1}{G}{U}`. It preserves repeated symbols and ignores their order. The sample only includes ordinary generic and colored mana costs. On the 1,350 cards with enough exact matches, the gap moves from −0.400 to −0.391. Matching how the symbols are distributed (generic, single, repeated color or mixed colors) changes it by −0.007 on 2,312 cards.

The [text generator](../generation/text_synthesizer.py) draws creature subtypes from a pool based on the leading color, with a separate pool for colorless artifacts. Both builders price the card as a creature. Neither uses the subtype directly.

- **Card types** matter in some groups. With the same card types, the gap is −0.724 on 137 artifact creatures and −0.259 on 2,402 ordinary creatures. Enchantment creatures lack sufficient support. The aggregate change from matching card types is +0.047, and close to zero with the earlier cutoff.
- **Subtypes** show a modest association. Requiring the full subtype list leaves zero supported cards. Allowing any shared subtype, counting each printed creature once, narrows the gap from −0.309 to −0.227 on 578 creatures. This comparison favors common subtypes. Different colors and effects can still account for part of the change.

For a second check, the audit adds variables to the rules model and predicts each year from earlier cards only. The table reports relative reductions in weighted squared forecast error. Positive is better. The ranges resample whole printed sets 1,000 times. The final column isolates just the new coefficients in the pre-2024 fit and compares their average contributions across the original matched groups.

| Added variables | 2010–19 (2,951) | 2020–June 2025 (2,317) | Recent 90% range | Mix difference, P+T |
|---|---:|---:|---:|---:|
| Cost, colored symbols and pattern | 0.76% | 0.76% | −0.06 to 1.69% | −0.033 |
| Additional card types | −0.30% | −0.17% | −0.57 to 0.15% | −0.002 |
| Individual subtypes | 4.42% | 0.94% | −1.01 to 2.64% | −0.020 |
| All three together | 4.80% | 1.78% | −0.43 to 3.75% | −0.056 |

Subtype information helped in the older period (90% range 2.69–5.99%). All recent ranges include zero. The mix estimates depend on the model and overlap with existing terms. They cannot be added to the matching results.

## Where the stats go

![Body gap and gap including immediate stats on two runs](distributions/rules-gap-body.png)

The narrow count looks for complete, fixed instructions on a single line. It adds the stated P+T of creature tokens created on entry and two points per immediate +1/+1 counter on the creature itself. It misses some printed wordings, especially multi-part sentences. Only 13 of the 733 printed cards satisfy it before weighting. It excludes later triggers, variable quantities and choices. It makes no allowance for removal, blocking with multiple bodies, counter synergies or survival. This is an accounting check. Gameplay strength remains unknown.

Generated creatures add 0.545 P+T on average and the matched printed reference adds 0.077. Counting both changes the gap from −0.323 to +0.145. The chart resamples generated and printed sets separately 1,000 times, pairing both builders and rechecking the five-card threshold. The two runs share a printed reference. With the earlier pre-2020 fit and a 2020–June 2025 reference, the body gap is −0.348 and including immediate stats gives +0.035 (90% range −0.100 to +0.133).

### What if the effect frequency matched?

Within each group, give generated cards with either effect the printed share and the rest the complementary share. Preserve each group's total weight. Drop groups lacking a required design on the generated side. The before and after columns always use the same surviving cards. This changes the mix of existing designs and anything correlated with them. It cannot predict the result of editing a particular card.

| Comparison | Matched | Before | After |
|---|---:|---:|---:|
| Seeds 1–40 | 2,851 | −0.323 | −0.094 |
| Seeds 41–80 | 2,773 | −0.318 | −0.083 |
| Also match exact mana costs, seeds 1–40 | 1,350 | −0.391 | −0.174 |
| Also match card types, seeds 1–40 | 2,539 | −0.284 | −0.056 |
| Broader reader tags, seeds 1–40 | 2,851 | −0.323 | −0.135 |
| Earlier cutoff, seeds 1–40 | 3,748 | −0.349 | −0.195 |

The broader check uses the reader's entry tags for creature creation or self-growth, including some conditional effects. This raises the weighted printed rate from 2.6% to 5.9% while the generated rate stays at 23.7%. The narrower rule can exaggerate the contrast because generated text uses fewer templates.

### Does the effect mix also matter for the distribution?

Swapping the two builders' observed outcomes on selected cards holds costs, effects, seeds and comparison groups fixed. The distance averages absolute differences between corresponding body quantiles within each group. Lower is closer. This experiment locates the regression without proposing separate pricing rules.

| Which cards use the rules budget | Seeds 1–40 | Seeds 41–80 |
|---|---:|---:|
| None | 0.413 | 0.425 |
| Only cards with fixed entry stats | 0.521 | 0.529 |
| Only cards without those stats | 0.376 | 0.395 |
| All | 0.471 | 0.478 |

## Selection, pricing and budget arithmetic

The mean shift between builders is −0.181 P+T (90% range −0.200 to −0.145). The 358 cards with only counters lose 0.779, the 267 with only tokens lose 1.067 and the 51 with both lose 1.863. Both text bands show a deficit under the rules budget, −0.330 on short cards and −0.315 on long cards. Generated creatures have fewer other words (13.77 vs 15.16) and slightly more distinct timing and effect pairs (1.26 vs 1.23). Matching the number of pairs narrows the gap by 0.042 on 2,533 cards.

The following signed contributions reconstruct each mean gap. First forecast the printed reference at the cutoff year. Then change its inputs to the generated mix. Finally follow the builder from its starting distribution to the body. The code reconciles the totals before rounding the table.

| Contribution to mean P+T gap | Word budget | Rules budget |
|---|---:|---:|
| Forecast minus actual on weighted printed cards | −0.173 | −0.195 |
| Mana, color and rarity mix before abilities | +0.057 | +0.058 |
| Classic keywords | +0.019 | +0.017 |
| Generic text | −0.025 | +0.100 |
| Parsed rules, amounts, payments and flying color | 0.000 | −0.344 |
| Starting distribution versus plain forecast | −0.014 | +0.023 |
| Price floors | −0.003 | −0.014 |
| First allowance draw | −0.002 | +0.003 |
| Random rounding of charges | −0.002 | +0.019 |
| Later accepted proposal versus first proposal | +0.010 | +0.015 |
| Unchanged body when construction fails | −0.009 | −0.005 |
| **Mean body gap** | **−0.142** | **−0.323** |

Across all timings, the largest negative rule contributions come from creating creatures (−0.150), growing the creature itself (−0.114), damaging players (−0.069), payment differences (−0.064) and tapping enemies (−0.048). Other effects offset part of this. These terms combine frequency and fitted prices. The raw forecast averages 0.218 too small on 55 printed token makers and 0.039 too small on 69 self-growth cards in the full recent reference. Those cards have other effects too, so these errors cannot determine a fair discount for either ability.

## Reproduce

```bash
OPENBLAS_NUM_THREADS=1 python scripts/audit_rules_gap.py --rebuild --graphs docs/distributions --cards output/rules-gap
python -m pytest -q
```

Graphing alone uses the [saved report](../data/rules_gap_v1.json). The optional CSVs give the 2024 comparison by card, including group, support, mana symbols, types, rules contributions and generated body steps. To refresh the [types and entry stats](../data/creature_types_v1.json) from the pinned development catalogue, add `--extract /path/to/atlas/input/tagged.json`. The audit checks source fingerprints and every set and card name against the existing tables.
