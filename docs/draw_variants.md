# Pricing draw on entry by what the player must do

## Plan

Follow the [body frequency study](effect_bodies.md) at `2c91000`. Retain its 110 draw designs and frozen price layers. Keep production behavior and the seven reserved expansions untouched. Earlier studies have examined these development cards.

1. Split by instructions on the draw trigger. Distinguish drawing without a prerequisite, drawing then discarding, conditional or variable draw, and paying before drawing. Keep flags for overlaps, additional rules and quantity. Discarding to draw belongs to the payment group. Losing life alongside a draw is a drawback. An unrelated activated payment cannot gate the draw.
2. Forecast each 2010–June 2025 design once, using only cards from earlier calendar years. Use annual fits from 2005–09 to initialize calibration. Measure the distribution of printed mana above the frozen body and keyword expectation. Compare a card with its original rules, with the draw trigger in isolation and with just its stated draw quantity. Retain starting counters and classic keywords. Check simple one-card instructions separately.
3. With the current mana likelihood fixed, compare the existing body frequencies, a shared draw adjustment and separate adjustments by draw group using the previous smoothing rule. Separately test whether earlier mana prediction errors support a shared or group-specific price correction. Score prices with ranked probability score and starting power/toughness with joint Brier. Compare the combined alternatives and report 90% paired intervals by printed set. Check the two recent periods separately.
4. Inspect sparse groups and alternative treatment of ambiguous cards. Keep this as analysis. Extra draft seeds would not resolve the shortage of [comparable printed draw creatures](effect_bodies.md#generated-sets).

## Decision

**Keep a shared starting-body distribution for draw creatures in the experiment. Distinguish unconditional draw from restricted draw when estimating mana.** The two-way price adjustment improved exact power/toughness predictions across all three development periods. Separating every type of restriction gave similar overall results. Neither approach improved the joint distribution of the generated drafts, so production stays unchanged.

The [audit](../scripts/audit_draw_variants.py) and [results](../data/draw_variants_v1.json) cover 87 designs from 47 sets in 2010–June 2025. The other 23 designs from the original sample predate 2010. Each year uses only earlier designs. Ten forecasts from 2005–09 initialize price calibration. All periods are development data. The plan was committed in `b7d7ea9`. The two-way price comparison, the narrow discard comparison and the replay of existing draft seeds were follow-ups.

## How much mana remains after stats and keywords?

For each design subtract the expected cost of its starting body and classic keywords from printed mana. This residual covers all remaining text, model error and design variation. It gives the clearest estimate of the draw instruction on cards with no additional effects.

| Entry draw | All designs | Mean residual | Simple one-card designs | Simple mean | 90% interval for simple mean |
| --- | ---: | ---: | ---: | ---: | ---: |
| Unconditional | 39 | 1.38 | 15 | 1.28 | 1.11 to 1.43 |
| Conditional or variable | 26 | 0.86 | 9 | 0.66 | 0.36 to 0.91 |
| Draw then discard | 8 | 0.54 | 5 | 0.57 | 0.27 to 0.90 |
| Pay before drawing | 14 | 0.55 | 9 | 0.42 | 0.24 to 0.63 |

The simple comparison holds quantity at one card, excludes separate rules beyond classic keywords and fixed starting counters, and retains only the draw instruction and its prerequisite or discard. A simple conditional draw cost about **0.62 mana less** than an unconditional draw. The interval for this difference runs from −0.98 to −0.28. The corresponding differences were −0.71 for draw then discard and −0.86 for a required payment. The intervals resample whole sets 2,000 times. They capture sampling variation with the annual fits held fixed.

Discard order deserves a separate check. Five simple creatures offering a discard **before** drawing averaged 0.48 mana above stats and keywords. Five that drew **before** discarding averaged 0.57. Their intervals overlapped widely. The timing affects the player's choices, but a separate numerical premium for timing would need more examples.

### Which rules count?

- The reader looks for the self-entry instruction that draws cards. A prerequisite can appear before or after the word “draw”. A variable count such as one per qualifying creature can yield zero and goes in the conditional group.
- Paying first includes discarding to draw, sacrificing, foraging, mandatory additional casting costs and draws requiring an alternative or kicker cost. These are varied costs. Life loss attached to a guaranteed draw stays a drawback. An unrelated payment on another ability leaves the classification unchanged.
- A payment takes priority over a condition, then a condition over discarding afterward. Moving the two overlapping conditional looters into draw then discard changed the four-way mana score from 0.3814 to 0.3859 and the combined body score from 0.8323 to 0.8351.
- The earlier study's primary-effect rule applies throughout. A card dominated by another recognized effect may be absent. This is a text-pattern study, and it does not measure how often a condition is met in play.

## Does the existing reader see the difference?

We rescored the same bodies three ways. First keep all rules, then retain just the entry trigger that draws, then replace that trigger with a guaranteed draw of the stated quantity. A “for each” instruction becomes a single draw in the final comparison. All classic keywords and effective starting counters stay fixed. The audit checks that both frozen distributions agree across variants for every candidate body.

Removing separate rules changed the mana score from 0.4074 to 0.4021. Reducing everything to a plain draw scored 0.4145. **Eight of nine simple conditional draws** produced exactly the same forecast as guaranteed draw, as did 10 of 26 conditional designs overall. The current model underestimated the cost of unconditional designs by 0.42 mana on average and overestimated payment-dependent designs by 0.35. These differences motivate a correction learned from prior forecast errors.

## Testing price and body adjustments separately

The price adjustment uses the mean of earlier annual errors, printed minus predicted, with a seven-year half-life and three neutral observations. Cap each correction at ±0.75 mana. A fractional shift moves that fraction of probability mass to the adjacent mana value while respecting colored symbols and the 1–20 support. Corrections are learned before seeing a test year's results. The body adjustments use the [previous exact-pair frequency method](effect_bodies.md), either pooling all draw creatures or fitting four groups. The mana likelihood enters once.

Lower scores are better. Ranked probability score (RPS) measures the mana distribution. Joint Brier measures how well the model predicts the exact starting power/toughness pair at the printed cost.

| Mana correction | Starting body frequencies | Mana RPS | Joint Brier |
| --- | --- | ---: | ---: |
| Current | Current | 0.4074 | 0.8657 |
| Current | Shared draw | 0.4074 | 0.8553 |
| Current | Four groups | 0.4074 | 0.8596 |
| Shared draw | Shared draw | 0.4186 | 0.8524 |
| Four groups | Current | 0.3814 | 0.8429 |
| Four groups | Four groups | 0.3814 | 0.8367 |
| Four groups | Shared draw | 0.3814 | 0.8323 |
| Unconditional vs restricted | Shared draw | 0.3802 | 0.8309 |

The two-way adjustment with shared draw frequencies reduced joint Brier by 0.0348 (paired 90% interval for change −0.0498 to −0.0193). It also improved on just changing body frequencies (−0.0364 to −0.0120). The change in mana RPS versus current was less certain (−0.0581 to +0.0033). The difference between four-way and two-way prices was small overall. Four-way prices did score better on mana for the 38 simple cards, by 0.0052. Neither split has been tested on untouched sets.

| Scoring period | Cards | Current Brier | Two-way prices, shared bodies | Four-way prices, shared bodies |
| --- | ---: | ---: | ---: | ---: |
| 2010–19 | 38 | 0.8652 | 0.8390 | 0.8381 |
| 2020–23 | 31 | 0.8433 | 0.8131 | 0.8172 |
| 2024–June 2025 | 18 | 0.9050 | 0.8443 | 0.8457 |

The annual fits update more often than the three fixed training cutoffs in the previous study. Compare policies within these rows. In the results file, body score keys list the price policy first and the frequency policy second. For example, `split_shared` uses four price corrections and shared body frequencies.

## Paired generation check

Reuse seeds 361–400 from the previous study with identical source drafts, legal candidate bodies and random draws. Only the budget and correction use pre-2024 fits. The two-way corrections were +0.30 mana for unconditional draw and −0.26 for restricted draw. We verified the original likelihoods for every eligible candidate and reproduced the earlier baseline and shared-body scores.

All five budget policies passed set validation on all 40 drafts. Of 3,876 common and uncommon creature slots, 40 kept fallback bodies. Comparisons used the same 3,418 matched slots across 60 casting color, mana and rarity groups as before.

| Draw group | Printed, 2024–June 2025 | Generated, 40 drafts |
| --- | ---: | ---: |
| Unconditional | 4 of 18 | 210 of 266 |
| Conditional or variable | 7 of 18 | 0 of 266 |
| Draw then discard | 3 of 18 | 29 of 266 |
| Pay first | 4 of 18 | 27 of 266 |

The table counts all recognized draw slots before matching. These groups differ in cost, color and rarity mix. Repeated generated instructions are possible. The draft check never exercised the conditional group.

| Policy | Changed bodies | Joint total variation distance |
| --- | ---: | ---: |
| Current | 0 | 0.4555 |
| Shared draw frequencies alone | 61 | 0.4535 |
| Four price groups alone | 64 | 0.4556 |
| Four price groups and shared bodies | 86 | 0.4555 |
| Two price groups and shared bodies | 86 | 0.4555 |

The two-way combined policy changed distance by zero, with a 90% interval of −0.0035 to +0.0028 across 1,000 paired resamples of draft seeds and printed sets. This check measures the distribution across the whole draft. The previous study found no draw-only comparison group with five printed designs at the same color, cost and rarity.

Next, compare the frequency and placement of draw in generated designs against printed designs at the same cost and rarity. Check how often the generator bundles a guaranteed draw with other effects and whether its lack of conditional draw explains why better forecasts on printed cards did not improve drafts.

## Reproduction

```bash
python -m scripts.frozen_prices
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m scripts.audit_draw_variants --catalog /path/to/atlas/input/tagged.json --workers 4 --out report.json
python -m pytest -q tests/test_draw_variants.py tests/test_effect_bodies.py tests/test_effect_distributions.py
```
