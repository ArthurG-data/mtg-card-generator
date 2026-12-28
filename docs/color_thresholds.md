# Do colors differ in access to high stats and their mana prices?

## Plan

Use the development sample and starting stats from the [power study](power_prices.md), including fixed entry counters once. Keep the locked model and generator untouched. These periods have been explored previously. Leave reserved sets closed.

1. For monocolor designs in 2020–June 2025, count power and toughness at least four, five and six, overall and by printed mana value. For blue and green compare rates at the same set and mana, weighting overlapping cells by the harmonic mean of their counts. Also compare the raw mana costs of high-power designs. Repeat in the 2010s.
2. Estimate the mana price of one more power through four and above four for each color. Allow slopes to rise or fall. Include separate color intercepts and toughness slopes, a shared nonlinear toughness adjustment, set, rarity, frame, colored symbol count and recognized rules. Test blue minus green for each slope and the change in slope. Also compare the two colors at the same body. Use approximate 95% intervals clustered by set. Repeat after five, after three, without the 12/8, without cycling and reductions, and in the 2010s. Show how few cards identify each slope. Cross-check using the same power and toughness without assuming a price curve.
3. Preserve the full locked forecast through four or five power. Only change the vanilla power input on higher-power queries, using the existing logarithmic tail with scale one and keeping the green term consistent. Leave the earlier training cards and later features intact. Compare discounts above four and above five, and a color rule starting above four for green and above five elsewhere. Also learn a shared cutoff and one per color from 2020–23 ranked probability scores. Shrink color losses with ten observations at the pooled average loss for powers five and above. Use the shared rule for multicolor and colorless cards. Favor the later cutoff on ties.
4. Test on 2024–June 2025 designs, both overall and on power five and higher. Compare the learned color rule to the shared choice, locked model and empirical neighbors. Include 90% intervals from paired whole-set resampling, absolute error, bias, sensitivity to the 12/8 and results by color. Verify all unchanged probabilities below each threshold.

## Findings

**Green gets high power more often and pays less for it through four power. Blue tends to get its high power at higher mana costs.** The data do not support an increasing marginal price for blue. A common discount above four power improved the locked forecast while preserving every forecast through four. Choosing a different cutoff per color gave no further improvement.

### Which stats show up?

The development sample contains 2,001 original monocolor commons and uncommons across 30 sets from 2020 through June 2025. Color comes from the casting symbols. The last column holds power at exactly five, while toughness and abilities can vary.

| Color | Cards | Power ≥ 5 | Toughness ≥ 5 | Power ≥ 6 | Mean mana at exactly 5 power (cards) |
| --- | ---: | ---: | ---: | ---: | ---: |
| White | 440 | 0.7% | 4.5% | 0.0% | 6.00 (3) |
| Blue | 364 | 4.9% | 14.6% | 1.1% | 6.57 (14) |
| Black | 403 | 10.7% | 9.9% | 3.2% | 5.67 (30) |
| Red | 385 | 10.1% | 7.0% | 2.9% | 5.36 (28) |
| Green | 409 | 14.7% | 13.0% | 9.3% | 5.05 (22) |

At **five mana**, 16 of 43 green creatures reached five power compared with zero of 43 blue creatures. For five toughness the counts went the other way, with 11 green and 16 blue. At six mana, 28 of 32 green creatures and 6 of 23 blue creatures reached five power. At seven mana all ten blue creatures did.

Matching the same set and mana value left 148 groups with 343 blue and 371 green designs. Using the same weights for both colors, five or more power appeared on 3.2% of blue creatures and 11.6% of green. Five or more toughness appeared on 12.8% of blue and 9.4% of green. In the 2010s the corresponding power shares were 3.5% and 9.9%. These rates describe how often designs occur in the catalogue. They do not weight cards by play or pack frequency.

### What does another point cost?

This comparison holds toughness and other recognized design features fixed. The estimates are mana per power point. Slopes can change after four power. The intervals cluster by set and do not account for trying multiple thresholds.

| Color | Through four | Above four (95% interval) | Cards above four | Sets above four |
| --- | ---: | ---: | ---: | ---: |
| White | 0.64 | 0.27 [−0.18, 0.72] | 3 | 3 |
| Blue | 0.75 | −0.07 [−0.38, 0.23] | 18 | 15 |
| Black | 0.68 | 0.20 [0.01, 0.40] | 43 | 23 |
| Red | 0.61 | 0.14 [0.01, 0.28] | 39 | 24 |
| Green | 0.50 | 0.26 [0.15, 0.37] | 60 | 29 |

Through four, blue's extra price was 0.25 mana per power (95% interval 0.16 to 0.34). For the same 3/3 body the model estimates 0.36 more mana in blue than green. That gap grows to 0.67 for a 4/4 and falls to 0.40 for a 5/5. Direct comparisons on exact power, toughness, colored symbol count, rarity and frame gave a blue premium of 0.51 mana at four power and 0.33 at five or more. Only nine and five matched groups contributed respectively, and abilities can differ within them.

Green's marginal price declined by 0.24 mana above four (95% interval 0.12 to 0.36 cheaper). Removing the 12/8 left a drop of 0.20. Excluding cycling and reductions left a drop of 0.21. Placing the bend after three or five gave drops of 0.26 and 0.28.

**Blue's upper slope is too uncertain to use as a price.** Of the 18 high-power designs, 14 are exactly five power, all at six or seven mana. Ten of the 18 have cycling or a cost reduction. The fitted upper slope switches from −0.07 to +0.09 without Phantasmal Dreadmaw, a four-mana 6/6. Restricting the fit to power at most five gives +0.08 (−0.25 to +0.41) for the fourth-to-fifth point. In the 2010s blue fell from 0.80 to 0.21 and green from 0.60 to 0.44. The evidence supports a higher initial price in blue. It does not justify a negative price or an escalating premium at high power.

### Testing thresholds on later designs

Freeze the learned coefficients, keyword adjustments and reference cards. For a query above cutoff k, replace power P with `k + log(1 + P − k)` in the vanilla calculation only, including the existing green term. Toughness and all other inputs stay unchanged. Each extra point still contributes a positive amount to the transformed input. The [earlier experiment](power_prices.md) also changed the inputs used to fit later adjustments. Here the original training data stay fixed throughout.

The choice between four and five used 126 designs with at least five power from 2020–23. All five colors chose four after partial pooling. With no sharing, white and green chose five. White had just one eligible design and green's two scores differed by only 0.0039. Colorless and multicolor designs use the pooled choice. Scores below are ranked probability scores for printed mana, with lower values better.

| Forecast | 2020–23 selection | 2024–June 2025 | Latest power ≥ 5 | Latest power ≥ 6 |
| --- | ---: | ---: | ---: | ---: |
| Cards | 1,599 | 735 | 63 | 21 |
| Locked | 0.3896 | 0.3795 | 0.6496 | 0.9745 |
| Discount above five | 0.3798 | 0.3715 | 0.5554 | 0.6920 |
| Above four in green and five elsewhere | 0.3799 | 0.3684 | 0.5195 | 0.6039 |
| Above four in all colors | 0.3732 | 0.3651 | 0.4815 | 0.5334 |
| Empirical neighbors | 0.3802 | 0.3602 | 0.4400 | 0.5974 |

Above four improved overall error by **3.8%** against the lock in the latest nine sets (change −0.0144, paired 90% range −0.0236 to −0.0073). All 672 designs with at most four power kept their original distributions. The improvement was 25.9% on the 63 affected designs and 20.5% after omitting the 12/8. Their average overestimate fell from 0.59 to 0.19 mana and the median forecast's mean absolute error fell from 0.89 to 0.62. Omitting each set in turn gave overall changes from −0.0162 to −0.0113.

The discount above four also beat the discount above five by 0.0063 overall (90% range 0.0037 to 0.0098 better). Much of the gain came from power six and higher. On the 42 cards at exactly five power, the difference was −0.0317 (−0.0561 to +0.0001).

On 19 high-power green designs the score fell from 0.7609 to 0.4133. Even without the 12/8 it fell from 0.6471 to 0.4349. On five high-power blue cards it rose from 0.4458 to 0.4735. The independently chosen color cutoffs scored 0.3681 overall. The empirical neighbor reference still led the shared four cutoff by 0.0049 overall, with the paired interval spanning zero.

**Decision.** Keep the common cutoff above four as the leading experimental change to the locked model. Model color-specific stat frequencies separately from prices. The current evidence is insufficient for different cutoffs by color. No generator or locked model settings changed.

## Reproduction

The [audit](../scripts/audit_color_thresholds.py) implements the plan in `332b292`. It uses the [offline replay](../scripts/audit_power_prices.py) and 2,000 paired whole-set resamples. The unpooled choice, individual blue omissions, power capped at five, and high-power green results without the 12/8 are follow-ups. The raw output includes cost distributions by exact power and stat counts at each mana value. All seven reserved sets remain closed.

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m scripts.audit_color_thresholds --catalog /path/to/atlas/input/tagged.json --out /tmp/color-thresholds.json
python -m pytest -q tests/test_color_thresholds.py tests/test_power_prices.py
```
