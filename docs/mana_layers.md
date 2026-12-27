# What does a creature cost, one ability at a time?

**Use the printed comparisons to explain a price and keep the five forecasts as checks.** The best method depended on the card. Student's t led on vanilla creatures, Gaussian regression led narrowly on single keywords, and empirical neighbors led on the remaining cards. The last group represented 94% of evaluation cards. The [hybrid and color study](mana_stats.md) combines the three winners and tests separate prices for power and toughness.

We followed the [comparison plan](bottom_up_plan.md) and held colored mana symbols fixed. A difference of one means one extra generic mana for the same starting body. This estimates historical design choices. It cannot establish how much an ability contributes to winning a game. The [body reserve](body_reserve.md) asks the reverse question of how much body a fixed cost buys. Do not charge both differences.

## 1. Start with vanilla cards

The pre-2024 training pool has 214 vanilla creatures. For common creatures with one colored symbol, all 14 plain 2/2s cost two mana and all 11 plain 3/2s cost three. For a 3/3 the evidence splits evenly between three and four mana. These raw counts pool colors, frames, product families and years. The models also see those details.

The clearest staged comparison is a common 3/2 from an expansion with exactly one blue symbol. All five are ordinary creatures. Their print years vary, so this is a comparison of designs across years.

| Rules | Examples | Cost | Additional generic mana |
|---|---|---|---:|
| Vanilla | Coral Commando (2019), Naga Eternal (2019) | `{2}{U}` | — |
| Flying | Moon Heron (2011), Cloud Manta (2015) | `{3}{U}` | +1 |
| Flying and draw on entry | Gryff Vanguard (2012) | `{4}{U}` | +1 |

## 2. Add one keyword

Hold power, toughness, colored symbols including repeats, rarity, complete card type and product family fixed. For each group subtract the average vanilla mana value from the average keyword mana value. Give each group equal weight. Of 229 single-keyword training examples, only 80 had a vanilla match, across 63 groups. Zero means a measured tie. A dash means insufficient evidence.

| Keyword | Matched cards / available | Groups | Extra mana | Pairs within five years, group mean |
|---|---:|---:|---:|---:|
| Flying | 19 / 59 | 14 | +0.71 | +0.67 |
| Lifelink | 12 / 19 | 8 | +0.81 | +1.00 |
| Deathtouch | 7 / 17 | 6 | +0.83 | +1.00 |
| Trample | 8 / 27 | 5 | +0.70 | +0.33 |
| Vigilance | 7 / 17 | 5 | +0.03 | 0.00 |
| Defender | 4 / 9 | 4 | −0.75 | −1.50 |
| Double strike | 0 / 8 | 0 | — | — |

In the predictive comparison, all simple examples contribute to the keyword adjustment relative to each method's frozen vanilla prediction. This allows partial pooling across sparse cases. It also inherits errors in that prediction. The Gaussian model's single-keyword score fell from 0.483 to 0.301 after this step. Its lead over ordinal regression is uncertain. The paired 90% range for ordinal minus Gaussian was −0.015 to +0.027.

## 3. Add the remaining rules

Entry draw alone had exact matches in five groups out of 11 candidate cards, averaging +2 mana. On an existing flyer, only one of five candidates matched, the 3/2 example above. Neither of the two defender examples matched. The data cannot establish a discount for combining flying with draw.

The last stage learns from all remaining creatures, including combinations and partially read text. It uses the [rules reader](../models/rules_core.py) for timing, amount and payments, plus combination count, body size, era and unread length. It retains the earlier predictions as offsets. For empirical neighbors it shifts a local distribution of observed differences by the preceding mean. On these 4,976 later cards, the neighbors score improved from 0.562 with the vanilla estimate alone to 0.487 including keywords and 0.439 including other rules. The paired range for the last change was −0.065 to −0.033.

## Five parallel comparisons

Scores measure how much probability each method placed near the observed mana cost. Lower is better. Each card appears in the evaluation once. The final two columns measure mana directly, using the absolute error of the median forecast and mean predicted minus printed mana value.

| Method | Vanilla (155) | One keyword (158) | Other (4,976) | All (5,289) | Mean absolute error | Bias |
|---|---:|---:|---:|---:|---:|---:|
| Empirical neighbors | 0.344 | 0.358 | **0.439** | **0.434** | 0.604 | +0.168 |
| Student's t | **0.221** | 0.318 | 0.470 | 0.458 | 0.643 | +0.280 |
| Gaussian | 0.238 | **0.301** | 0.507 | 0.493 | 0.707 | +0.368 |
| Ordinal logistic | 0.240 | 0.306 | 0.538 | 0.522 | 0.704 | +0.307 |
| Poisson | 0.485 | 0.552 | 0.639 | 0.631 | 0.840 | +0.360 |

Empirical neighbors led overall in each period. Its score advantage over Student's t averaged 0.024 with a 90% range of 0.013 to 0.036. Every approach overestimated average cost. The ranges resample 74 sets with replacement in 2,000 paired draws. They describe uncertainty conditional on these fits and do not correct for choosing a winner.

### Five estimates for the blue 3/2

Mean mana values under a common 2024 expansion context, using only earlier data. This is an illustration of the fitted prices. The historical examples above contributed to training. The table of scores used separate later cards.

| Method | Vanilla | Flying | Flying and draw on entry |
|---|---:|---:|---:|
| Empirical neighbors | 2.75 | 3.38 | 4.02 |
| Student's t | 2.83 | 3.54 | 4.46 |
| Gaussian | 2.72 | 3.48 | 4.48 |
| Ordinal logistic | 2.78 | 3.66 | 4.67 |
| Poisson | 2.71 | 3.41 | 4.73 |

The most likely costs for ordinal regression were 3, 4 and 5, matching the printed sequence. The overall winner put 57% probability on four mana for the final design and 22% on five. A global score alone would hide that difference.

## Scope and reproduction

The [audit](../scripts/audit_mana_layers.py) runs five independent processes. It uses 8,253 development creatures including eligible fixed-counter 0/0s. It credits starting counters once, checks survival before triggers and treats later actions separately. It excludes reprints, unusual layouts, nonstandard costs, variable stats and cards outside the common and uncommon sample. The seven reserved sets remain closed.

Each model trained on years strictly before the test window. The 2010–19 window contained 2,955 cards, 2020–23 contained 1,599, and 2024 through June 2025 contained 735. The last window included only two vanillas and one single-keyword card. Earlier years supply most of the direct evidence for those steps.

The [models](../models/mana_layers.py) use 15 nearest examples including distance ties, a rounded ridge Gaussian, a robust rounded Student's t with four degrees of freedom, a Poisson count above the minimum legal cost, and ordered logistic thresholds fitted by cumulative binary loss. All respect the minimum cost implied by colored symbols. The top bin collects any mass at 20 or above. The ranked probability score sums squared cumulative probability errors across the integer thresholds. The methods differ in estimation as well as distribution, so the comparison does not isolate distribution shape alone.

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python scripts/audit_mana_layers.py --catalog /path/to/atlas/input/tagged.json --out /tmp/mana-layers.json
python -m pytest -q tests/test_mana_layers.py
```

The JSON includes all keyword counts, near-year matches, each stage's scores, paired ranges and forecast distributions for controlled changes in color, pips and abilities. A useful next test would estimate how much of the consistent overpricing comes from applying older vanilla prices to newer sets, with an era adjustment learned only from earlier years.
