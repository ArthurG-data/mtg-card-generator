# Does the value of a mana change at four?

## Plan

Use the pinned development catalogue of original common and uncommon creatures, counting fixed starting counters once. Leave the generator, locked model and seven reserved sets alone. The data describe published designs. They do not measure how much +1 power helps win a game.

1. Start with vanilla creatures and then include simple keyword packages, using all available years because recent vanilla cards are scarce. For the main comparison use all eligible designs from 2020 through June 2025 at one to seven mana. Estimate separate power and toughness values at each mana, adjusting for color, number of colored symbols, frame, rarity, set and recognized rules. For the small historical samples replace set with family and year. Use approximate 95% intervals clustered by set.
2. Compare the average gain per mana within one to three and within four to seven. Keep the three-to-four transition separate. The primary contrast is the change in power gained per mana. Compare toughness, total stats and the difference between the two gains. Check four to six, the 2010s, the influence of the 12/8, green versus other monocolor cards, and removing cycling and cost reductions.
3. Test a discontinuity at four separately from a change in slope. Compare a straight line and a quadratic with continuous bends at three, four and five, a fixed step from four, separate lines below and above the split and a separate value per mana. Predict starting power and toughness from earlier cards for 2020–23 and 2024–June 2025. Use the same context and recency weights as the [tier study](mana_tiers.md). The main prediction check is the four-mana bend versus a quadratic for power in the latter period. Resample sets for paired 90% ranges.
4. Reverse the question for a direct estimate of mana per +1 power with toughness fixed. Allow separate power and toughness slopes to change after three points of each stat, then repeat after four. Include green power and the other controls. Keep the full mana range here to avoid trimming large bodies by cost. Also check extremely large bodies by excluding P+T above 13. A threshold in stats and a threshold in mana are different hypotheses. Avoid regressing cost separately within groups chosen by the actual cost.

## Results

**An extra point of power tends to cost less on a creature that already has high power. Four mana is a weak dividing line.** The fourth point of power costs less than the third on average, including after adjusting for toughness. On designs with similar starting power, there is little evidence for a further discount just because the rest of the card is expensive.

### What one extra mana buys

Each entry is the average gain for a one-mana increase within the stated range. The first two rows use all development years. The remaining rows use 2,318 designs across 30 sets from 2020 through June 2025. The final column compares the last slope to the first.

| Sample and starting stat | 1 to 3 mana | 3 to 4 mana | 4 to 7 mana | Change in gain, 95% interval |
| --- | ---: | ---: | ---: | ---: |
| Vanilla, P+T (215 cards) | 0.96 | 1.42 | 1.82 | +0.86 [0.54, 1.18] |
| Vanilla or simple keywords, P+T (442 cards) | 0.96 | 1.38 | 1.99 | +1.03 [0.72, 1.35] |
| Recent power | 0.63 | 0.62 | 0.79 | +0.16 [−0.01, 0.32] |
| Recent toughness | 0.55 | 0.70 | 0.78 | +0.24 [0.13, 0.34] |
| Recent P+T | 1.18 | 1.31 | 1.57 | +0.39 [0.14, 0.64] |

Expensive designs get about 33% more combined stats per extra mana. The increase is clearer for toughness than power. Their changes differ by −0.08 (−0.21 to +0.05), too little to conclude that one accelerates faster. Only five vanilla and nine vanilla-or-keyword creatures cost seven mana. Stopping at six still gave gains in the P+T slope of 0.89 and 0.98 respectively.

The three-to-four power increase was 0.009 below the average of its two neighbors (95% interval −0.161 to +0.143 for the difference). A smooth curve could explain this transition. The high-minus-low power slope was +0.13 ending at six, +0.15 excluding the 12/8, +0.16 excluding cycling and reductions, and +0.19 in the 2010s. Estimates were +0.05 for green and +0.10 for the other monocolor designs. Both color intervals spanned zero, with only nine green seven-mana designs.

### What +1 power costs

Here mana is the outcome. The comparison holds toughness, printed color requirements, rarity, frame, set and recognized abilities constant and allows green to have a different power slope. The 2,334 recent designs include the 16 above seven mana. A two-slope fit gave **0.68 mana per power through three power and 0.36 after three**. The change was −0.32 (95% interval −0.39 to −0.25). Toughness moved only from 0.53 to 0.51. Moving the bend to four power gave 0.62 versus 0.29 for power. Removing bodies above 13 combined stats still gave 0.67 versus 0.39 with the bend at three.

As a follow-up, estimate each adjacent price independently. Restrict the stat being varied to one through six, and use a separate control for each level of the other stat. Counts are 2,232 for power and 2,301 for toughness. Fractional values describe averages across designs.

| Stat increase | Mana for +1 power (95% interval) | Mana for +1 toughness (95% interval) |
| --- | ---: | ---: |
| 1 to 2 | 0.78 [0.69, 0.87] | 0.40 [0.33, 0.47] |
| 2 to 3 | 0.62 [0.55, 0.69] | 0.57 [0.50, 0.63] |
| 3 to 4 | 0.48 [0.39, 0.57] | 0.65 [0.55, 0.74] |
| 4 to 5 | 0.24 [0.06, 0.42] | 0.51 [0.41, 0.60] |
| 5 to 6 | 0.51 [0.27, 0.76] | 0.19 [−0.11, 0.49] |

The fourth power point cost 0.15 less than the third (95% interval 0.01 to 0.28 less). Grouping by the exact combination of toughness, colored symbols, rarity and frame gave a 0.17 drop. Excluding cycling and reductions gave 0.16, and the 2010s gave 0.35. The pattern is strongest through five power. Only 48 recent creatures had six power, so the last step is uncertain.

### Does the same power increase cost less on a pricier card?

This follow-up uses the 1,597 recent designs with two, three or four starting power. To keep actual cost out of the grouping, train a reference model before 2020, then quote each design as if it had three power. The model uses toughness, rules, color, colored symbol count, frame, rarity, product family and year. It uses seven-year recency weights and allows the power and toughness slopes to change after three. The same design stays on the same side of the boundary as its power varies.

| Change | Reference below 4 (998 cards) | Reference at least 4 (599 cards) | Higher minus lower, 95% interval |
| --- | ---: | ---: | ---: |
| 2 to 3 power | 0.66 | 0.56 | −0.09 [−0.23, 0.05] |
| 3 to 4 power | 0.48 | 0.50 | +0.02 [−0.11, 0.16] |
| Per point from 2 to 4 | 0.57 | 0.53 | −0.04 [−0.11, 0.04] |

Moving the reference cutoff to 3.5 or 4.5 changed the per-point difference to +0.01 or +0.07. All three intervals include zero. The reference estimate is noisy, and the results cannot rule out small price differences.

### Forecast check and decision

The [audit](../scripts/audit_mana_threshold.py) predicts power and toughness separately from printed cost and the other design features. Lower mean squared power error is better.

| Cost curve | 2020–23 (1,585 cards) | 2024–June 2025 (733 cards) |
| --- | ---: | ---: |
| Linear | 0.6628 | 0.7006 |
| Quadratic | 0.6584 | 0.6982 |
| Bend at three | 0.6603 | 0.6983 |
| Bend at four | 0.6554 | 0.6968 |
| Bend at five | 0.6566 | 0.6960 |
| Step at four | 0.6605 | 0.7008 |
| Separate lines split at four | 0.6552 | 0.6969 |
| Separate estimates per cost | 0.6542 | 0.6932 |

The bend at four reduced power error by 0.20% against the quadratic in the latest nine sets (difference −0.00143, paired 90% range −0.00301 to −0.00008). The gain was small, and a bend at five did slightly better there. The P+T difference was −0.00251 (−0.00887 to +0.00504). A fixed step at four did worse than the quadratic for power in both periods.

Keep the basic model unchanged. The evidence favors diminishing prices for additional power across published designs. It does not establish a universal multiplier starting at four mana or a gameplay effect. The [previous curve study](mana_curves.md) also found that a change in stat pricing alone did not improve the full model consistently.

## Reproduction

The plan was committed in `47759d3`. Independent stat levels and the fixed-three-power comparison were follow-ups. The descriptive fits use set-clustered 95% intervals and the forecasts use 2,000 paired whole-set resamples. These development periods have been studied previously. No reserved sets were used.

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m scripts.audit_mana_threshold --catalog /path/to/atlas/input/tagged.json --out /tmp/mana-threshold.json
python -m pytest -q tests/test_mana_threshold.py tests/test_mana_tiers.py
```

The [power pricing comparison](power_prices.md) tests five decreasing marginal prices with linear toughness on later designs.
