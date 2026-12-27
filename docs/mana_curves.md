# Can nonlinear vanilla prices improve modern mana forecasts?

## Comparison plan

Preserve the locked model’s vanilla Student’s t fit, release year, color, colored symbols, rarity, product family and frame. Change only the stat features. Refit the usual Gaussian keyword adjustment and empirical ability residuals after each change. Always score the same cards against the [lock and empirical neighbors](recent_mana.md).

Compare five curves. Three allow the slope to change after three points of power, toughness or both independently. The fourth adds color-specific deviations from both slope changes, sharing multicolor effects equally and shrinking them toward the pooled fit. All four retain the locked green power term. The fifth tests diminishing returns directly. Above three, each additional amount x becomes log(1 + x), including for green power. Use the same threshold throughout to separate ordinary bodies from the sparse upper range. Fit no thresholds on outcomes.

Pick the curve with the lowest full-card ranked probability score on 2020–23. Use 2024–June 2025 to check that choice against both references. Train each forecast only on earlier years. The 2010s are historical context. These are development periods already explored in earlier work. Leave later products and all seven reserved sets out. Do not retune or change generation.

Also report signed bias, absolute error, paired set resampling, and support by stage. Separate eight to ten combined stats from more extreme bodies. Probe a common 2024 expansion creature with one colored symbol, fixing one stat at three and varying the other. Check for implausible price decreases and distinguish fitted effects from actual matched pairs.

## Results

**Keep `green_power_v1` locked.** All five curves scored worse than both references on the 735 creatures from 2024 through June 2025. The strongest evidence for diminishing returns concerns the 86 recent creatures above ten combined stats. They made up only 3.7% of the recent sample.

The plan and five curves were committed in `dc13954` before scoring. Each entry below is a ranked probability score for printed mana value, with lower scores better. The last two columns split 2020 through June 2025 by starting power plus toughness, counting fixed entry counters once.

| Vanilla pricing | 2020–23 | 2024–June 2025 | Recent P + T ≤ 10 | Recent P + T > 10 |
|---|---:|---:|---:|---:|
| Cards | 1,599 | 735 | 2,248 | 86 |
| Empirical neighbors throughout | 0.3802 | **0.3602** | 0.3706 | **0.4594** |
| Locked linear model | 0.3896 | 0.3795 | **0.3685** | 0.8555 |
| Power slope changes | 0.3828 | 0.3830 | 0.3691 | 0.7447 |
| Toughness slope changes | 0.3894 | 0.3827 | 0.3712 | 0.8082 |
| Both slopes change | 0.3830 | 0.3860 | 0.3715 | 0.7086 |
| Both change by color | 0.3819 | 0.3863 | 0.3722 | 0.6725 |
| Diminishing returns | 0.3877 | 0.3985 | 0.3875 | 0.4852 |

The color-specific curve won among the five candidates in 2020–23. On the next nine sets its score was 1.8% worse than the lock and 7.2% worse than neighbors. The score differences were +0.0067 versus the lock (90% interval −0.0021 to +0.0143) and +0.0261 versus neighbors (+0.0116 to +0.0436). We resampled whole sets 2,000 times, keeping each pair of forecasts together. With nine sets the intervals are approximate. The average overestimate barely moved, from 0.126 to 0.124 mana.

### How much do extreme bodies matter?

Above ten combined stats, diminishing returns cut the average overestimate from **1.12 to 0.25 mana**. The score fell by 43%. This persisted on the 84 creatures with additional rules (0.8421 to 0.4928). Neighbors scored 0.4679 there. At eight through ten combined stats, diminishing returns already hurt (0.4840 to 0.5104). The evidence supports studying the extreme end separately. It does not establish ten as the correct cutoff.

Only 18 recent cards were vanilla. One 12/8 for six mana accounted for 83% of the total score improvement from diminishing returns on those 18. Removing it changed the leading curve to power alone (0.1500 versus 0.2118 locked and 0.1791 with diminishing returns). These exclusions are sensitivity checks added after the first run. The 2024–June 2025 sample has two vanilla cards, one simple keyword card and 732 with other rules, so the main comparison measures how the vanilla forecast carries through the later stages.

### Power and toughness by color

The table shows changes in expected mana when adding one point in the color-specific curve. Hold the other stat at three, use one colored symbol and fix the year at 2024. Counts are monocolor vanilla training examples above three in the relevant stat, across all eligible contexts before 2024.

| Color | Power 2→3 | Power 3→4 | Toughness 2→3 | Toughness 3→4 | Counts, power / toughness |
|---|---:|---:|---:|---:|---:|
| White | 0.94 | 0.54 | 0.60 | 0.71 | 1 / 17 |
| Blue | 0.94 | 0.42 | 0.69 | 0.60 | 0 / 12 |
| Black | 0.93 | 0.63 | 0.65 | 0.46 | 15 / 12 |
| Red | 0.93 | 0.53 | 0.65 | 0.46 | 24 / 7 |
| Green | 0.87 | 0.51 | 0.67 | 0.54 | 29 / 27 |

Extra power appears cheaper above three. Toughness changes less consistently. No fitted curve decreased over the one-to-six range tested. The models share information across colors, which matters especially for white and blue power. These illustrative forecasts depend on just 214 earlier vanilla designs and include rounding and the minimum cost. Do not use them as a per-color price list.

## Reproduce

The audit checks the original model's saved counts and scores across all 5,289 development forecasts. The output contains each fold, pooled results, color and size breakdowns, paired differences, signed bias, mean absolute error of the median and the vanilla probes.

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m scripts.audit_mana_curves --catalog /path/to/atlas/input/tagged.json --out /tmp/mana-curves.json
python -m pytest -q tests/test_mana_curves.py tests/test_mana_layers.py
```

The [mana availability study](mana_access.md) estimates how starting size, colored symbols and abilities change the price of an extra stat point and checks whether land availability explains forecast errors.
