# Validating generated creature bodies

**Keep the color budget opt-in.** It improves some mana values but does not reliably reproduce the full range of printed power/toughness pairs better than the default generator. The largest consistent shortfall in high-power black creatures appears when pricing rules beyond keywords. See the [full results](../data/color_validation_v1.json).

## Plan

Freeze the implementation at `1033d7e`. Use the bundled development designs, leave the seven reserved expansions closed and make no changes to generation. Count starting stats with fixed entry counters once, before triggers.

1. **Historical replay.** Fit on designs before 2024. Replay the 735 designs from 2024 through June 2025 with their original cost, rarity, frame and rules. Count actual pairs excluded by the sampling support rule. Compare the distribution using rarity alone and the distribution using color and rarity with the same price model. Trace the five-power deficit in black by mana, rarity and set. Compare the raw frequencies with the probabilities after conditioning on price. Check how much changes when the three-design minimum is relaxed for diagnosis.
2. **Paired generation.** Use seeds 201–240 for 40 complete first drafts of 249 cards. Compare the default generator, a color budget fitted before 2024, and the current color budget. Use identical costs, rules and seeds. Validate every set and include fallback bodies. Measure the effect of the generator's combat and counter restrictions. Only the budget in the earlier fit is restricted to earlier data. The surrounding generator can have seen newer cards.
3. **Primary measure.** Compare exact joint power/toughness distributions using total variation distance within groups of casting color (five monocolors, multicolor, colorless), mana value (six and above pooled) and rarity. Include groups with at least five historical cards. Weight groups by generated count. Lower is better. Compare the earlier fit to default first. Report coverage, both stat means, frequency of five or more power, and breakdowns by color, mana and rarity. Check paired seed batches and resample whole generated and printed sets to assess uncertainty. Scarce reference cards cause distance even for a well calibrated generator.

These are development checks of design distributions. They do not measure gameplay strength.

## Historical replay

The model assigned positive probability to **728 of 735** actual starting pairs. Five pairs had no earlier example at that rarity. Another two had zero probability at their printed mana value under the fitted rules. Both cases occurred outside black. All 126 black cards, including all 16 with at least five power, had a path through the model.

Holding the likelihood of the printed price fixed, using color frequencies lowered the joint Brier score from 0.8730 to 0.8637. This score measures the squared error of the entire probability distribution over exact pairs against the observed pair. Lower is better. The 90% interval for the change was −0.0135 to −0.0059 from resampling sets. Expected power and toughness reproduced the [previous audit](color_budget.md#validation).

### Where the black creatures went

The full model expected 8.24 black creatures at five or more power against 16 observed. The shortfall affected both commons (3.22 expected, 6 observed) and uncommons (5.02 expected, 10 observed). Six of the nine sets had a shortfall. Relaxing the three-design minimum changed the black rate by less than 0.01 percentage point. Pooling all colors at each rarity gave 6.13%, adding black frequencies gave 6.54%, and the observed rate was 12.70%.

The gap concentrated at **five and six mana**. Five of 12 black cards reached five power at five mana and eight of ten did at six. The model expected 1.73 and 3.51 respectively. Below five mana it expected 0.81 against zero. Above six it expected 2.19 against three.

As a follow-up, we repeated the five- and six-mana comparison on an earlier period. Each fit used only cards released before the start of its period. Each column sums the probabilities of five or more power on the same cards after applying the named pricing layers. The candidate pairs and color frequencies stay fixed across layers.

| Black cards at five or six mana | Cards | Body alone | With keywords | With all rules | Observed |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2020–23 | 53 | 27.38 | 21.37 | 9.07 | 19 |
| 2024–June 2025 | 22 | 14.32 | 11.48 | 5.24 | 13 |

The final rules adjustment roughly halved the expected count in both periods. The 90% intervals for predicted minus observed shares were −28.0 to −8.8 percentage points and −55.7 to −12.1 points, respectively. These are exploratory comparisons selected after seeing the recent error. They locate the change in predicted probability without identifying a specific overpriced ability.

Removing the last layer across the board would sacrifice useful information. On the 103 other five- and six-mana cards in the latest period, the binary Brier score for reaching five power improved from 0.207 after keywords to 0.172 with all rules. For black, this score worsened from 0.178 to 0.365. On earlier black cards it improved slightly from 0.243 to 0.234 even as the expected total fell too low. Individual accuracy and aggregate calibration can move in different directions.

## Generation results

All 120 first drafts passed validation. Each group of three drafts had identical costs, rules and other non-stat fields. Each method saw the same 3,823 common and uncommon creatures. The comparison covered 3,375 (88.3%) across 60 groups with 683 printed reference cards. Reweighting the reference to the generated mix of groups prevents different mana curves from dominating the comparison.

Total variation (TV) is half the sum of absolute differences between the two sets of pair frequencies. Zero means identical distributions. Sparse printed samples inflate distances. The Brier score here compares simulated frequencies within groups against printed pairs. It uses less information than the card-specific historical replay above.

| Method | Joint TV | Joint Brier | Mean power | Mean toughness | Five or more power |
| --- | ---: | ---: | ---: | ---: | ---: |
| Matched printed reference | | | 2.49 | 2.66 | 6.19% |
| Default | 0.4565 | 0.8670 | 2.44 | 2.68 | 6.43% |
| Color budget fitted before 2024 | 0.4699 | 0.8794 | 2.45 | 2.61 | 6.52% |
| Current color budget | 0.4539 | 0.8695 | 2.52 | 2.67 | 7.41% |

The primary earlier fit increased distance by 0.0134 (90% interval −0.0040 to +0.0329). The current fit reduced it by 0.0026 (−0.0193 to +0.0208). We resampled whole reference sets and paired generated seeds 1,000 times, rechecking the five-card minimum each time. The earlier fit beat default on 19 of 40 seeds and one of four ten-seed batches. The current fit won 21 seeds and three batches, but its training includes the comparison cards. These results do not establish a general improvement.

| Group | Matched / generated | Default TV | Earlier fit TV | Current TV |
| --- | ---: | ---: | ---: | ---: |
| Common | 1,865 / 2,107 | 0.438 | 0.436 | 0.423 |
| Uncommon | 1,510 / 1,716 | 0.479 | 0.512 | 0.492 |
| One mana | 231 / 264 | 0.417 | 0.348 | 0.400 |
| Two mana | 1,040 / 1,052 | 0.399 | 0.367 | 0.366 |
| Three mana | 962 / 988 | 0.418 | 0.456 | 0.441 |
| Four mana | 636 / 726 | 0.517 | 0.559 | 0.525 |
| Five mana | 381 / 447 | 0.547 | 0.647 | 0.606 |
| Six or more mana | 125 / 346 | 0.723 | 0.660 | 0.566 |
| White | 636 / 692 | 0.427 | 0.436 | 0.437 |
| Blue | 511 / 568 | 0.500 | 0.515 | 0.492 |
| Black | 561 / 590 | 0.437 | 0.484 | 0.468 |
| Red | 536 / 582 | 0.451 | 0.464 | 0.432 |
| Green | 634 / 634 | 0.496 | 0.497 | 0.469 |
| Multicolor | 428 / 545 | 0.430 | 0.421 | 0.420 |
| Colorless | 69 / 212 | 0.408 | 0.442 | 0.449 |

At five mana, the current fit matched average power closely (3.77 versus 3.76 printed) but undershot toughness (3.96 versus 4.12). Its distribution of exact pairs was further from the reference than the default distribution. At six or more mana only 36% of generated cards qualified for the comparison. Raising the minimum to 15 printed cards left only 1,763 matched slots, almost none with five power, and reversed the earlier fit's small overall loss. The subgroup comparisons describe these samples.

### Checks on the black shortfall

Including all four mana and rarity groups for the 94 black cards at five and six mana gave a reweighted target of 52.6% starting at five or more power. Default produced 33.0%, the earlier fit 19.1% and the current fit 30.9%. This follow-up includes one group with only four printed examples. The generated rules mix differs from the printed one.

We rescored the 745 slots with restricted candidate lists in the earlier fit. Combat restrictions increased the expected five-power share by just 0.004 percentage point overall and 0.002 point in black. No fixed entry counters restricted a candidate list in this sample. Each fit kept 27 default bodies at sparse mana values. The current fit also kept one eight-mana green 1/13 because no candidate had positive weight. Fallback cards remain in the analysis.

## Decision and reproduction

Keep the current generator default. Next, test whether the final rules adjustment assigns too much cost to common ability combinations at five and six mana. Hold the color frequencies, vanilla pricing and keywords fixed. Compare against both existing generators on the complete pair distribution and check calibration across colors and rarities. Preserve the gains at low mana. A blanket discount for black would affect many cards outside the observed gap.

The [audit](../scripts/audit_color_generation.py) implements the plan in `48f825b`. The five- and six-mana replay by pricing layer, earlier-period check, Brier scores and alternative group minimums are follow-ups. All files needed for reproduction are bundled. Reduce the worker count on a smaller machine.

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m scripts.audit_color_generation --workers 5 --out validation.json
python -m pytest -q tests/test_color_generation.py tests/test_color_budget.py
```

The [ability pricing study](ability_pricing.md) freezes the vanilla and keyword distributions and tests the remaining price adjustment by paragraph count, rarity and timing.
