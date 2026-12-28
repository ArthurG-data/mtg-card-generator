# Generating creature stats from color and mana

Run both components offline with the existing set generator.

```bash
python scripts/run_poc.py --seed 42 --color-budget --budget-out trace.json --output cards.csv
```

Use `--color-budget` on its own. It replaces the other optional creature budget modes. The generator first fixes mana, colors, rarity and rules text, then draws a starting power/toughness pair. The color budget changes only creature stats. It uses its own random stream, so enabling the flag does not shift the other draws in a standard set. Later draft refinement can still replace cards. Omitting the flag preserves the usual workflow.

## Two separate estimates

1. **Body availability.** [BodyAvailability](../models/color_bodies.py) counts entire power/toughness pairs for each rarity and color combination. Repeated symbols count once here. Each observation loses half its weight every seven years. Twenty observations at the rarity-wide distribution smooth sparse combinations. An unseen color combination falls back to that distribution. These are counts of designs, independent of the requested mana value.
2. **Mana pricing.** [The staged forecast](../models/mana_layers.py) estimates the probability of each legal mana value for a proposed body, with the actual colored symbols, including repeats. It applies color effects and the learned green power adjustment. Above four, only the new body's vanilla power input changes to `4 + log(1 + power − 4)`. Toughness remains linear. The keyword and ability layers see the original stats. The [threshold study](color_thresholds.md) found no advantage from separate cutoffs by color. The model does not charge a rising premium for large blue creatures.

For each legal pair, multiply its availability by the probability the price model assigns to the requested mana value. Normalize those products across the legal pairs and make a seeded draw. This lets a common body be unlikely at the wrong cost. It also leaves a low but positive chance for a rare color combination when its cost fits. The earlier generator's `kit_stat_cost` remains an upstream diagnostic. The new model reads the rules directly and never subtracts that amount a second time.

The [builder](../generation/color_budget.py) covers commons and uncommons. It skips unsupported costs and costs with fewer than 20 earlier examples. It retains the original body if no legal candidate has positive weight. For sampling, require a pair to occur on at least three earlier designs across both rarities, including at least one design at the requested rarity. This prevents exceptional bodies such as the lone 12/8 from dominating high-cost draws. All examples still train the price model. The support limit, seven-year half-life and smoothing strength are modeling choices.

Fixed entry counters already count toward the starting body. The generator backs them out once to obtain printed stats. Later triggers stay in the rules. Combat keywords and abilities requiring power cannot receive a zero-power starting body.

## Python API and trace

```python
from generation.color_budget import ColorBudget
from models.mana_layers import COLOR_POWER, forecast

builder = ColorBudget()
prior = builder.availability.probabilities("GG", "common")
# Price a vanilla green 5/5 with two green symbols at common.
query_rows = [dict(
    year=builder.year, pt=(5, 5), pips="GG", rarity="common",
    frame="Creature", family="expansion", stage=0, keys=[], facts={}, words=0,
)]
# The last layer gives probabilities of mana values 1 through 20.
prices = forecast(COLOR_POWER, builder.train, query_rows)[-1]
```

Pass `budget_builder=builder` to `sample_set_with_stats` to generate with the model. Use `COLOR_POWER` for the new preset and `MANA_BASELINE` to reproduce the locked linear model. The starter snapshot contains 8,253 development designs through June 2025. A builder uses only examples earlier than its requested year.

With `--budget-out`, inspect `history[].design.stat_model`. A selected body records its prior availability, mana probability, normalizer, final draw probability, candidate count, effective and printed stats, and entry counters. This is a statistical selection with no P+T ledger. The trace verifies both the counter arithmetic and the normalized probability.

## What the experiments established

- **Start with the body.** The [bottom-up forecast](mana_layers.md) prices vanilla creatures first, then adds keywords and other abilities. The [recent error analysis](recent_mana.md) traced much of the overpricing of large creatures to the vanilla estimate. A blend based on total stats lost to empirical neighbors on three later expansions.
- **Separate power from toughness.** The [mana threshold study](mana_threshold.md) found little evidence for a sudden change at four mana. Holding toughness and other features fixed, the estimated mana per power fell from 0.62 through four power to 0.29 above it. The [five refitted curves](power_prices.md) also shifted prices on small creatures and lost their advantage on later designs. Applying the discount only to new high-power bodies avoids that trade-off.
- **Separate frequency from price.** When comparing the same sets and mana values, [green reached five power](color_thresholds.md) more often than blue (11.6% versus 3.2%). Blue reached five toughness more often (12.8% versus 9.4%). Through four power, an extra point cost about 0.25 more mana in blue than green. Just 18 blue designs exceeded four power. They provide too little evidence to make each additional point more expensive in blue.
- **Keep special cases separate.** [Cycling](mana_flexibility.md) explains most of the extra cheap early plays on expensive creatures. A [one-mana reduction for affinity](reduction_cost.md) transferred poorly to other cost reductions. Neither observation changes the general stat budget.

## Validation

Run `python -m scripts.audit_color_bodies --out report.json` from the repository root. The audit fits 7,518 designs from before 2024 and replays 735 designs across nine sets from 2024 through June 2025. These sets informed model selection, so the results are development estimates. The seven reserved expansions remain untouched.

- **Mana given stats.** The ranked probability score fell from 0.37952 for the locked model to 0.36511 with diminishing returns. Lower scores are better. All 672 forecasts at four power or below stayed the same within numerical precision.
- **Stats given mana.** Holding the price model fixed, adding color to the rarity frequencies reduced mean squared error from 1.802 to 1.754. For each card, the audit adds the squared errors of expected power and expected toughness, before the generator applies combat constraints. The paired 90% bootstrap interval for the change was −0.075 to −0.022 across 2,000 resamples of whole sets.

![Mana forecast scores for all creatures and the two high-power groups](distributions/color-budget-prices.png)

The empirical neighbor model still has the lowest overall score (0.3602). The 90% interval for the difference between the new model and neighbors includes zero. The improvement over the linear baseline is concentrated among the 63 cards above four power.

![Observed and predicted shares of creatures with five or more power by color](distributions/color-budget-bodies.png)

The model still assigns too little probability to large creatures, especially in black. The table shows the share of creatures starting at five or more power, grouped by the colors in their mana cost. The model column averages probabilities across cards, so it does not depend on a generation seed.

| Color | Cards | Observed | Model |
| --- | ---: | ---: | ---: |
| White | 133 | 1.5% | 1.4% |
| Blue | 117 | 4.3% | 3.6% |
| Black | 126 | 12.7% | 6.5% |
| Red | 118 | 9.3% | 7.5% |
| Green | 127 | 15.0% | 13.2% |
| Colorless or multicolor | 114 | 8.8% | 7.7% |
| All | 735 | 8.6% | 6.6% |

Generation and validation use the bundled [feature snapshot](../data/color_bodies_v1.json.gz). To rebuild it from the same tagged catalogue used for the mana baseline, run `python -m scripts.build_color_bodies --catalog /path/to/tagged.json`.

To recreate the figures, combine the report above with the [threshold audit](color_thresholds.md#reproduction).

```bash
python -m scripts.color_budget_figures --thresholds /tmp/color-thresholds.json --bodies report.json
```

## Next experiment

Hold the new price model fixed. Replay the same designs with rarity frequencies alone, then with color frequencies, and record which actual bodies the three-design minimum excludes. Break down the missing five-power creatures by mana, rarity and set, starting with black. Compare the remaining error with the error after applying combat constraints and drawing complete sets across paired seeds. Keep the seven reserved expansions closed while diagnosing these differences.
