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

Keep `green_power_v1` locked and leave generation unchanged. Compare both blends on fresh sets with the bands frozen. All seven reserved sets remain closed.

The audit verifies the saved baseline counts and scores before reporting results. Its JSON includes stage scores, size and color breakdowns, paired intervals and sensitivity fits.

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python scripts/audit_recent_mana.py --catalog /path/to/atlas/input/tagged.json --out /tmp/recent-mana.json
python -m pytest -q tests/test_recent_mana.py tests/test_mana_layers.py
```

## Frozen comparison plan

Use the last development fold's exact shares from the [validation script](../scripts/validate_mana_blend.py). Fit both component models on development cards through June 2025. Never update either fit or the shares between sets. Score the same eligible designs with the lock, neighbors, a 50/50 probability blend and the frozen size blend.

The primary comparison pools cards from EOE, SPM and TLA. These are new to the mana forecast but earlier studies opened them. Compare ranked probability scores, report absolute error and bias, and repeat after omitting each expansion to show sensitivity to a single set. Only prefer the size blend if it beats all three alternatives overall and after each omission. Check large creatures separately. Report MBC, a later draft innovation product, separately if eligible cards exist. Keep the seven untouched expansions for Epic #21's final evaluation. This test cannot authorize a change to generation.
