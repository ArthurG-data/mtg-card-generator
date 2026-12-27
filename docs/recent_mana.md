# Where the recent mana forecasts miss

**The largest errors start with the vanilla body.** On 371 creatures with at least eight combined power and toughness, the [locked hybrid](mana_stats.md) overestimated printed mana value by 0.41 on average. Empirical neighbors overshot by 0.20. On smaller bodies with four or fewer combined stats the hybrid predicted the distribution better.

## Compare the same cards

These are ranked probability scores for printed mana value. Lower is better. Each forecast uses only cards from years before its test period. Body size includes fixed counters on entry once. The sample and treatment of 0/0 creatures follow the locked model.

| Test group | Cards | Locked | Neighbors | 50/50 | By size |
|---|---:|---:|---:|---:|---:|
| 2010–19 | 2,955 | 0.4560 | 0.4811 | 0.4464 | 0.4464 |
| 2020–23 | 1,599 | 0.3896 | 0.3802 | 0.3643 | 0.3602 |
| 2024–June 2025 | 735 | 0.3795 | 0.3602 | 0.3456 | 0.3428 |
| **2020–June 2025** | **2,334** | **0.3864** | **0.3739** | **0.3584** | **0.3547** |
| Recent P + T ≤ 4 | 1,093 | 0.3386 | 0.3754 | 0.3427 | 0.3382 |
| Recent P + T 5–7 | 870 | 0.3681 | 0.3591 | 0.3423 | 0.3434 |
| Recent P + T ≥ 8 | 371 | 0.5701 | 0.4042 | 0.4426 | 0.4297 |

Changing only the vanilla estimator to neighbors, while retaining the green power feature, Gaussian keyword adjustment and remaining ability model, yielded **0.3736** on recent cards. Switching only the keyword estimator to neighbors yielded 0.3959. Limiting donors for other abilities to the previous ten years yielded 0.3845. The body change alone accounts for the overall gap. Neighbors still beat the size blend on large creatures, especially the 86 above ten combined stats (0.4594 vs 0.5298).

## Blend the distributions

For each size band, choose the share of the locked forecast that minimizes ranked probability score on earlier out-of-sample forecasts. Give the remaining weight to neighbors. Start at 50/50 without history. From smallest to largest, the locked shares were 100%, 59% and 45% for 2020–23, then 96%, 53% and 34% for 2024–June 2025.

Across 30 recent sets, the size blend improved the score by 8.2% against the lock and 5.1% against neighbors. Mean absolute error of the median fell from 0.532 and 0.508 respectively to 0.483 mana. The blend still overestimated by 0.128 mana on average.

Resampling whole sets together 2,000 times gave paired 90% intervals for the blend's score minus the lock of −0.0366 to −0.0274 and minus neighbors of −0.0256 to −0.0127. Against 50/50 the interval was −0.0062 to −0.0012 across recent cards, but −0.0068 to +0.0006 on the newest nine sets. These intervals condition on the fitted models. We chose the size bands after inspecting errors, so a fresh comparison is needed before adopting them.

## Green by body size and release period

Fit separate effects for each color's 2/2, 3/3 and 4/4 within each period. Other bodies help estimate the shared controls for set, rarity, colored symbol count, card type, ability tier, keywords and rules. Each cell shows adjusted green mana value minus the equal-weight mean of white, blue, black and red, with approximate 95% intervals clustered by set. Negative values mean green was cheaper.

| Monocolor sample | 2/2 | 3/3 | 4/4 |
|---|---:|---:|---:|
| Before 2010 | −0.16 [−0.315, −0.003] | −0.24 [−0.48, −0.01] | −0.31 [−0.68, +0.06] |
| 2010–19 | −0.32 [−0.47, −0.17] | −0.54 [−0.76, −0.33] | −0.56 [−0.83, −0.29] |
| 2020–June 2025 | −0.15 [−0.31, +0.01] | −0.46 [−0.76, −0.16] | −0.72 [−0.94, −0.50] |

The recent green discount grew by **0.57 mana** from 2/2 to 4/4 (95% interval 0.38–0.77). There were 52 green 2/2s, 36 green 3/3s and 32 green 4/4s. The recent 2/2 estimate is compatible with no discount. The direction is clearer than the magnitude. The earlier linear fit estimated a 0.52 discount for a recent 4/4, or 0.64 when fit only on power and toughness from one to four. The evidence does not establish a steady trend over time or a fixed price to subtract from green cards.

## Decision and reproduction

Keep `green_power_v1` locked and leave generation unchanged. See the [frozen comparison](#validation-result) for the follow-up on later sets. All seven reserved sets remain closed.

The audit verifies the saved baseline counts and scores before reporting results. Its JSON includes stage scores, size and color breakdowns, paired intervals and sensitivity fits.

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python scripts/audit_recent_mana.py --catalog /path/to/atlas/input/tagged.json --out /tmp/recent-mana.json
python -m pytest -q tests/test_recent_mana.py tests/test_mana_layers.py
```

## Frozen comparison plan

Use the last development fold's exact shares from the [validation script](../scripts/validate_mana_blend.py). Fit both component models on development cards through June 2025. Never update either fit or the shares between sets. Score the same eligible designs with the lock, neighbors, a 50/50 probability blend and the frozen size blend.

The primary comparison pools cards from EOE, SPM and TLA. These are new to the mana forecast but earlier studies opened them. Compare ranked probability scores, report absolute error and bias, and repeat after omitting each expansion to show sensitivity to a single set. Only prefer the size blend if it beats all three alternatives overall and after each omission. Check large creatures separately. Report MBC, a later draft innovation product, separately if eligible cards exist. Keep the seven untouched expansions for Epic #21's final evaluation. This test cannot authorize a change to generation.

## Validation result

**Keep the lock and use neighbors as the benchmark to beat on recent expansions.** The size blend failed the comparison frozen in `0f855b7`. It reduced ranked probability score by 12.7% relative to the lock but scored 3.5% worse than neighbors. Neighbors led on every expansion and every pair of expansions. The 50/50 blend also beat the size blend on each expansion.

| Sample | Cards | Locked | Neighbors | 50/50 | By size |
|---|---:|---:|---:|---:|---:|
| EOE | 97 | 0.3761 | 0.3052 | 0.3133 | 0.3167 |
| SPM | 27 | 0.2586 | 0.2305 | 0.2327 | 0.2399 |
| TLA | 65 | 0.4221 | 0.3686 | 0.3709 | 0.3801 |
| **Three expansions** | **189** | **0.3751** | **0.3164** | **0.3216** | **0.3275** |
| P + T ≤ 4 | 90 | 0.3021 | 0.2847 | 0.2774 | 0.2993 |
| P + T 5–7 | 66 | 0.3533 | 0.3150 | 0.3172 | 0.3185 |
| P + T ≥ 8 | 33 | 0.6179 | 0.4055 | 0.4509 | 0.4225 |
| MBC separately | 6 | 0.4975 | 0.3083 | 0.3903 | 0.4252 |

The key reversal was on small creatures. The lock had beaten neighbors there during development, so it received 96.4% of the weight. Here neighbors beat the lock even on those cards. On large creatures, adding the locked forecast still hurt neighbors' accuracy. Only ten expansion cards exceeded ten combined stats.

The size blend had the lowest mean signed error (+0.034 mana versus +0.099 for neighbors). Opposite misses can cancel. The mean absolute error of the median favored neighbors (0.429 versus 0.460 mana). With just three expansions and six eligible MBC cards, this is limited evidence about future releases. We made no changes to the weights or generator.

The [saved scores](../data/mana_blend_validation_v1.json) include each omission, the 8,253-card training count, input hashes and exact weights. To reproduce from the repository root, run

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m scripts.validate_mana_blend --catalog /path/to/atlas/input/tagged.json --out /tmp/mana-validation.json
python -m pytest -q tests/test_mana_validation.py
```

The [nonlinear pricing follow-up](mana_curves.md) tests whether separate curves for power, toughness and color explain the error on large creatures.
