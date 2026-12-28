# Are extra stats cheaper when mana gets harder to reach?

## Plan

Use only the pinned development catalogue. Keep the [locked model](mana_stats.md), generation and the seven reserved sets unchanged. Separate three questions.

1. **Can the mana be available on time?** Follow the [draft simulator convention](draft_simulation.md). Condition on a specific spell being available by its mana-value turn on the play. Draw the other turn + 5 cards from 39. Count the ways to draw enough lands and colored sources in a 40-card deck with 9 and 8 untapped basics. Show 16 and 18 lands as checks. Ignore mulligans, fixing, ramp, card draw and game length. This measures mana availability alone.
2. **Do printed costs show a discount?** Use creatures with one or two colored symbols so the same deck can support every cost. Estimate the price of an additional stat point in a balanced increase, equivalent to half the cost of +1/+1. Allow a change above eight starting stats and repeat at ten. Adjust for body shape, color, rarity, set, type, colored symbol count, ability tier, keywords and frequent rule facts. Test separate slope differences for two matching symbols, two different symbols, classic keywords, recognized entry effects and mana payments in the rules. Compare the 2010s with 2020–June 2025. Check sensitivity to bodies above 13 and to cycling or explicit cost reductions.
3. **Does mana access improve predictions?** Use earlier out-of-sample errors to correct the locked forecast. Compare ordinary calibration, size and ability interactions, adding land availability, and including color requirements. Control for the predicted cost curve so that general nonlinearity has a chance to explain the effect. Average availability over the forecast distribution. Never look up a test creature's printed mana value to compute its features. Fit on 2010–19 for 2020–23, then 2010–23 for 2024–June 2025. Primary comparison is the change in ranked probability score from adding full availability to the interaction model in the last period. Compare with empirical neighbors as well.

These periods have been explored before. The study can measure associations and prediction errors. It cannot identify design intent or actual game outcomes.

### Follow-up checks

After the development comparison, keep all settings from `532d106`. Separate corrections using only forecast mean, size bends and interactions. Apply the same corrections to empirical neighbors. Recheck the two approaches on EOE, SPM and TLA separately from development. Keep the correction fitted to 2010–23 errors and fit the base forecasts on development designs through June 2025. All three expansions have been used for earlier studies. Treat this as supporting evidence.

## Findings

**An extra point of stats costs about a third less on large creatures.** In the 2020–June 2025 sample, adding +1/+1 to a 3/3 corresponds to about **1.13 mana**. Adding +1/+1 to a 4/4 corresponds to **0.77 mana**. These are adjusted estimates averaged over the mix of colors, symbols and effects. They describe the starting body across different cards, not an ability that places counters during play.

Reaching enough mana on time becomes much harder as cost rises. The explicit availability calculation added no clear predictive value once the forecast accounted for size, colored symbols and abilities. Other explanations for the discount remain possible.

### Mana availability

For one or two matching symbols, assume the spell uses the nine-source color. For a split pair, require one of each color. Enumerate all land combinations for the other cards seen by that turn. Each percentage conditions on having the spell. No result measures a win rate.

| Mana value | Any lands | One colored symbol | Two matching | Two different |
|---|---:|---:|---:|---:|
| 2 | 90.6% | 82.4% | 52.0% | 70.8% |
| 3 | 78.3% | 74.9% | 56.3% | 69.5% |
| 4 | 62.3% | 61.2% | 52.4% | 59.2% |
| 5 | 45.6% | 45.3% | 42.0% | 44.7% |
| 6 | 30.5% | 30.5% | 29.6% | 30.3% |
| 7 | 18.7% | 18.7% | 18.5% | 18.7% |
| 8 | 10.5% | 10.5% | 10.5% | 10.5% |

The additional requirement of a second matching symbol costs 30 percentage points at two mana but less than one point at six. At high costs, drawing enough lands dominates this two-color calculation. With 16, 17 and 18 lands, a six-mana spell with one colored symbol has a 23.6%, 30.5% and 37.9% chance respectively.

### Printed stat prices

The recent sample has 2,181 eligible common and uncommon creatures across 30 sets. The one- or two-symbol filter excludes 153 creatures from the [previous comparison](mana_curves.md), including the 12/8 with three green symbols. We use fixed starting counters once. The fit allows separate color slopes, a common difference between power and toughness and a shared slope change at eight combined stats. Differences below are mana per stat point. Approximate 95% intervals cluster by set.

| Comparison | Estimate | 95% interval |
|---|---:|---:|
| Price through eight combined stats | 0.565 | 0.546 to 0.584 |
| Price above eight combined stats | 0.384 | 0.324 to 0.445 |
| Change in price above eight | −0.181 | −0.240 to −0.122 |
| Power minus toughness | +0.074 | +0.034 to +0.114 |
| Two matching symbols vs one | −0.082 | −0.135 to −0.028 |
| Two different symbols vs one | +0.002 | −0.067 to +0.072 |
| Classic keyword present vs absent | +0.039 | +0.014 to +0.065 |
| Recognized entry effect present vs absent | −0.035 | −0.071 to +0.0004 |
| Mana payment in rules present vs absent | −0.001 | −0.023 to +0.022 |

The final five rows measure changes in the **slope**. For example, with two matching symbols, +1/+1 costs about 0.16 mana less than with one symbol, holding the remaining features fixed. The keyword estimate is an average change in the cost of stats when a keyword is present. Individual keyword prices are a separate question. Only seven of the 197 creatures above eight combined stats had two different symbols, so that comparison relies mostly on smaller bodies. The fit assumes symbol and ability effects on the slope persist across sizes.

The slope decrease was 0.234 in the 2010s. In the recent sample it was 0.157 when the change was placed at ten, 0.194 after removing bodies above thirteen, and 0.183 after excluding recognized cost reductions and cycling. The evidence supports a flattening curve. The exact point where it flattens is uncertain.

### Can the model use this?

The correction learns signed errors in earlier out-of-sample forecasts using ridge regression on standardized features. It shifts the forecast distribution by the estimated error, splitting fractional shifts between adjacent legal mana values. The basic version sees the forecast mean with bends at four and six, starting size and the five symbol and ability indicators. The size version adds bends at eight and ten combined stats. The interaction version also lets the five indicators modify the price of stats. The final version adds expected on-time availability with and without the color requirements.

Ranked probability scores below are lower for more accurate distributions. The first two periods are chronological development tests. The last column pools 181 eligible creatures from the three previously opened expansions.

| Forecast | 2020–23 | 2024–June 2025 | EOE, SPM, TLA |
|---|---:|---:|---:|
| Cards | 1,489 | 692 | 181 |
| Locked | 0.3842 | 0.3688 | 0.3720 |
| Corrected using forecast mean | 0.3697 | 0.3499 | 0.3501 |
| Basic correction | 0.3443 | 0.3237 | 0.3301 |
| With size bends | 0.3429 | 0.3216 | 0.3264 |
| With size and interactions | 0.3396 | 0.3210 | 0.3247 |
| Also using mana availability | 0.3396 | 0.3214 | 0.3246 |
| Neighbors | 0.3772 | 0.3650 | 0.3124 |
| Neighbors with size and interactions | 0.3522 | 0.3318 | 0.3141 |

The primary comparison on the newest nine development sets was **+0.00033** for adding availability (paired 90% interval −0.00005 to +0.00068 from 2,000 whole-set resamples). Adding the same information to corrected neighbors changed the score by −0.00020 (−0.00057 to +0.00016). The probabilities are derived from existing forecasts and fixed deck assumptions, so this measures whether that transformation helps. It cannot rule out real gameplay effects.

The correction with size and interactions beat the lock by 12.9% on those nine sets. Most of that gain already came from the basic correction. The additional interaction gain over size alone was uncertain (−0.00060, interval −0.00310 to +0.00180). On the three opened sets the corrected forecast beat the lock by 12.7% but trailed neighbors by 3.9%. It beat neighbors on TLA and lost on EOE and SPM. Keep the lock and generation unchanged. All seven final evaluation sets remain closed.

## Reproduce

The initial study was fixed in `532d106` and the follow-up checks in `02e03b1`. Omit `--opened` for the development-only calculation.

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m scripts.audit_mana_access --catalog /path/to/atlas/input/tagged.json --opened --out /tmp/mana-access.json
python -m pytest -q tests/test_mana_access.py
```

The [mana tier study](mana_tiers.md) checks whether the gain in starting stats or recognized effects is unusually large at six mana.
