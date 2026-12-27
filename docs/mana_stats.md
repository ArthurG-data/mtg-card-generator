# Are power and toughness priced differently by color?

**Power usually costs more. Green's clearest discount is on extra power.** The discount grows with body size. In the 2020–June 2025 sample, a green 2/2 was only 0.02 mana cheaper than the average of the other colors after adjustment (95% interval −0.12 to +0.07 for green minus others). A green 3/3 was 0.27 cheaper (−0.36 to −0.19). These are differences between designs, not a recommendation to subtract a flat amount from every green card.

## Experimental baseline for Epic #21

Use `green_power_v1` for future mana-cost comparisons. It keeps the release year, separate power and toughness weights, and a learned adjustment for green power. It uses Student’s t for vanilla bodies, Gaussian keyword adjustments and empirical neighbors for other abilities. The fitted weights come from cards before each cutoff. The descriptive estimates in the tables below explain the decision and are never hard-coded as prices.

Call `forecast(MANA_BASELINE, train, test)` from [models.mana_layers](../models/mana_layers.py) with examples prepared by `example` and training cards from earlier years. The preset rejects body or year overrides. Use `hybrid` for variants. The generator remains unchanged because the previous neighbor model still leads on the two most recent periods.

The [saved baseline](../data/mana_baseline_v1.json) records the input fingerprints, counts and scores. Run the check below before comparing a new model. It verifies exact counts plus ranked probability score, mean absolute error and signed bias within an absolute tolerance of 0.000001, overall and by time window, card group and color.

## Start with direct comparisons

We compared vanilla bodies at the same power, toughness, colored symbol count, rarity, card type and product family. In 14 groups with a green and a non-green monocolor example, green was cheaper in six, tied in eight and cost more in none. The mean difference was −0.35 mana. Comparing printings at most five years apart gave −0.22 mana over ten groups. Each group counts once.

Next, keep the actual colored symbols and the entire ability package fixed, allowing only vanillas and cards with one classic keyword. Increase one stat by one while holding the other fixed. The average change was +0.95 mana for power in 53 groups and +0.62 for toughness in 47 groups. In green it was +0.78 in 16 groups and +0.57 in 15. The two sets of matches contain different designs and the sample is small.

## Adjust for what the cards do

![Estimated mana costs of power and toughness by color](distributions/mana-stats-color.png)

The [analysis](../scripts/audit_mana_stats.py) fits separate power and toughness slopes by color on 7,095 monocolor commons and uncommons from 116 sets in the development catalogue. We use the color of the casting symbols. We count fixed starting counters once, including viable printed 0/0s. Triggers that resolve afterward remain abilities.

The table shows changes in total mana value at fixed colored symbol count. The last column exchanges a point of toughness for a point of power, as in going from 2/3 to 3/2. Approximate 95% intervals account for cards from the same set moving together.

| Color | Cards | +1 power | +1 toughness | Swap, with interval |
|---|---:|---:|---:|---:|
| White | 1,514 | 0.730 | 0.599 | +0.131 [0.058, 0.205] |
| Blue | 1,294 | 0.689 | 0.489 | +0.200 [0.122, 0.278] |
| Black | 1,436 | 0.628 | 0.488 | +0.140 [0.069, 0.211] |
| Red | 1,371 | 0.585 | 0.524 | +0.062 [0.004, 0.119] |
| Green | 1,480 | 0.519 | 0.467 | +0.052 [−0.018, 0.123] |
| Equal weight per color | | 0.630 | 0.513 | +0.117 [0.083, 0.151] |

Two differences matter. Within green, the power versus toughness gap is small enough to be uncertain. Across colors, an extra point of green power is 0.139 mana cheaper than the average of the other four colors (0.090 to 0.188 cheaper). The corresponding toughness gap is 0.058 mana. That toughness difference disappears when both stats are between one and four.

| Sample | Cards | Green minus others, +1 power | Green minus others, +1 toughness | Green minus others, 3/3 |
|---|---:|---:|---:|---:|
| Vanilla | 192 | −0.482 | −0.047 | −0.605 |
| Vanilla or one keyword | 399 | −0.313 | −0.058 | −0.573 |
| All monocolor | 7,095 | −0.139 | −0.058 | −0.351 |
| One colored symbol | 6,022 | −0.135 | −0.027 | −0.350 |
| Both stats 1–4 | 6,139 | −0.161 | +0.007 | −0.350 |
| Since 2020 | 2,001 | −0.169 | −0.081 | −0.274 |

These linear estimates adjust for set, rarity, number of colored symbols, card type, complexity group, keywords, parsed effects and unread text length. Keywords and rule facts need ten observations in each sample for a separate control. The two smallest samples use product family and a linear year term in place of set indicators. Differences in body ranges, creature roles and unmeasured abilities can still influence the slopes. Avoid extrapolating to extreme stats. The descriptive fits use the entire indicated sample. Their coefficients never enter the historical forecast tests.

## Does the hybrid predict later cards?

![Green power hybrid and empirical neighbor scores across three test periods](distributions/mana-stats-forecast.png)

We kept the [five-method study](mana_layers.md) cutoffs, cards and scoring. The hybrid learns a Student's t distribution for vanilla bodies and fits Gaussian keyword adjustments to the frozen vanilla location. For remaining abilities it adds differences from empirical neighbors to the earlier expected legal mana value. The original neighbors, Gaussian and Student's t controls reproduce their earlier scores.

Each row below uses earlier cards to forecast 5,289 later designs. Lower ranked probability scores are better. Vanilla adjustments leave the keyword model's color features available. Even the equal-stat version uses the full body to determine viability.

| Forecast | 2010–19 | 2020–23 | 2024–June 2025 | Overall |
|---|---:|---:|---:|---:|
| Previous empirical neighbors | 0.4811 | **0.3802** | **0.3602** | 0.4338 |
| Hybrid without year | 0.4828 | 0.4638 | 0.4521 | 0.4728 |
| Hybrid with equal stat weights | 0.4686 | 0.3975 | 0.3896 | 0.4362 |
| Hybrid without body color indicators | **0.4547** | 0.4003 | 0.3969 | 0.4302 |
| Hybrid with separate stat weights | 0.4583 | 0.3954 | 0.3884 | 0.4296 |
| Hybrid with both weights varying by color | 0.4753 | 0.3853 | 0.3875 | 0.4359 |
| Hybrid with a green power adjustment | 0.4560 | 0.3896 | 0.3795 | **0.4253** |

The basic hybrid's advantage over neighbors is uncertain (90% paired range for the score change −0.0126 to +0.0039). Separating the stat weights improves the hybrid by 0.0066 on average. Fitting both weights separately for every color hurts overall despite helping red and green. The vanilla training pool starts at just 61 cards across all colors in the earliest window.

**Exploratory follow-up.** We added one feature to the vanilla fit after seeing the color results. It multiplies power minus two by green's share of distinct casting colors. The coefficient is learned from earlier vanillas in each fold. Relative to the basic hybrid, this improved the score by 0.0043 (90% paired range for the change −0.0063 to −0.0023). It also reduced average overpricing on green cards from 0.278 mana under neighbors to 0.048. An alternative that picks the previous winner separately for each card tier scored 0.4285 overall. Both follow-ups reuse the development comparisons that motivated them. The intervals resample whole sets and do not account for model selection.

**Release year matters.** The hybrid's mean overestimate dropped from 0.365 to 0.159 mana when it could see the year. A separate descriptive fit replacing set indicators with product family and year found a decline of 0.30 mana per decade for comparable designs (95% interval 0.25–0.36). This is consistent with stronger bodies for the same mana over time. It does not identify a single cause or explain the remaining bias.

The [recent mana study](recent_mana.md) tests the green discount separately for three body sizes and compares the hybrid with empirical neighbors. All seven reserved sets remain closed.

## Reproduce

Use the pinned development catalogue. The JSON includes per-color and per-period scores, paired differences, direct matches and sensitivity estimates.

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python scripts/audit_mana_stats.py --catalog /path/to/atlas/input/tagged.json --check-baseline
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python scripts/audit_mana_stats.py --catalog /path/to/atlas/input/tagged.json --out /tmp/mana-stats.json
python -m scripts.mana_stats_figures --stats /tmp/mana-stats.json
python -m pytest -q tests/test_mana_layers.py
```
