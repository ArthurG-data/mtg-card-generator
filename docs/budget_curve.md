# How much power and toughness does a mana cost buy?

**The budget is now a distribution.** It depends on mana value, coloured pips, colour, rarity and year. It covers costs with no vanilla creature and predicts vanilla bodies better than exact matches alone. As a limit on cards with abilities it is still too low for recent sets, so the generator does not use it.

## Three budgets for two mana

![Budget distributions for a colourless artifact, one green pip and two green pips](distributions/budget-pips.png)

```sh
python scripts/audit_budget.py --cost '{1}{G}'
```

The output lists the chance of each total, what each factor added, and the exact matches with their combined weight. For `{1}{G}` in 2026:

| Factor | P+T |
|---|---:|
| Base | 0.21 |
| Mana value 2 | +2.88 |
| One coloured pip | +1.07 |
| Green | +0.57 |
| Common | 0 |
| Year 2026 | +0.50 |
| **Curve average** | **5.22** |
| After blending in two exact matches | **5.09** |

## Which distribution?

![Poisson, rounded normal and rounded Student t compared](distributions/budget-shapes.png)

**A Student t curve with five degrees of freedom, rounded to whole numbers.** It looks like a normal curve with slightly heavier tails, so an unusually large or small body stays possible.

- **Poisson is far too wide.** Its variance must equal its average. Real vanillas at one cost differ by about one point.
- **A rounded normal is almost as good.** Its error is 0.362 against 0.356. The choice between the two matters little.

The final budget is a mixture of two parts.

1. **The curve** gives every cost an average and a spread. The spread grows slowly with the average.
2. **Exact matches** are vanillas with the same mana value, coloured symbols, rarity, product family and card types. A match loses half its weight every seven years. Their share is `w / (w + 2)`, where `w` is their total weight. Two old cards barely move the curve, while a dozen recent ones dominate it.

Error is the mean CRPS in P+T, as in the [price backtest](temporal_prices.md). Lower is better.

## What each factor is worth

![Effects of mana, pips, rarity, year and colour with 90% ranges](distributions/budget-factors.png)

- **Pips matter in the expected order.** Artifacts sit below one pip, and one pip sits below two. The curve gives every pip the same value. The [matched comparison](vanilla_budget.md) found only +0.45 for a second pip, so the second step may be overstated.
- **Colour is mostly a green effect.** Green sits 0.61 above the average colour. The others lie within about 0.3. Colour effects are pulled towards zero, so a colour needs repeated evidence to move the budget.
- **Uncommon adds 1.57**, with a wide range because there are only 15 uncommon vanillas.
- **Rare and mythic return no budget.** Two rare vanillas are not enough to fit. Use `premium` in the [joint pilot](joint_affordability.md) to add an explicit bonus to a common budget.

## Does it predict later cards?

Settings were chosen on 2010–19 and then tested once on 2020 to June 2025. Every forecast uses earlier years only.

| Vanilla creatures | Cards | Error, exact matches only | Error, new budget | In 80% range |
|---|---:|---:|---:|---:|
| 2010–19, with an exact match | 102 | 0.351 | 0.284 | 93% |
| 2010–19, all | 137 | — | 0.332 | 92% |
| 2020 onward, with an exact match | 10 | 0.514 | 0.396 | 80% |
| 2020 onward, all | 18 | — | 0.736 | 78% |

The new budget is more accurate where both can forecast. The error on all later cards is high mainly because one uncommon, the 12/8 Quakestrider Ceratops, was forecast at 14 P+T.

## Can it act as a limit?

![Rejection rates for printed and random cards under three budget rules](distributions/budget-check.png)

Three rules face the same cards. The first two compare spending with one random draw. The third compares it with the 90th percentile of the distribution.

- **A random draw is a poor limit, whatever its distribution.** An average card fails whenever the draw is below average. Sampling from the new budget only lowers rejections of printed cards from 21% to 18%.
- **The range looks good on familiar cards.** It rejects 3% of printed cards and 11% of random pairs. These cards also set the budgets and prices.
- **It is not good enough on later cards.** It rejects 30% of 23 later commons. That is about half the 59% under the original rule, but it still rejects printed cards more often than random pairs.

**Half of those rejections come from one cost.** `{1}{W}` has many older vanillas at exactly 4 P+T, so its range is too narrow. Its seven later cards fail 49% of the time, and the other 16 cards fail 22% of the time. Rising power explains less. Later vanillas average 0.3 P+T above forecast without Quakestrider Ceratops, or 0.6 with it, compared with 0.2 for 2010–19.

The range also softens the pilot's change in design. The share of creatures with no ability is 61%, compared with 70% under one sampled vanilla and 54% under independent draws.

## Use it in the pilot

```python
from models.joint_affordability import design, prepare

budget = {"shape": "t5", "spread": 0.25, "matches": 2}
context = prepare(prices, designs, cost="{1}{G}", rarity="common",
                  family="expansion", year=2026, budget=budget)
design(context, seed=42)               # one sampled budget
design(context, seed=42, ceiling=0.9)  # judged against the range
```

Without `budget` the pilot behaves as before. With a ceiling, the ledger still shows the sampled budget, so its remainder can be negative on an accepted card.

## Before this can drive the generator

1. **Use the sampled budget as a target.** Choose the ability first, then a body worth the budget minus its price. The distribution then sets how strong each card is, and nothing needs rejecting for overspending.
2. **Limit the pull of large groups of old matches**, such as `{1}{W}`.
3. **Test the change on sets not used here.** The 2020 onward cards have now been inspected and can no longer serve as an untouched test.

## Limits

- Everything rests on 216 vanilla creatures, a selective group. Only 18 are from 2020 or later.
- Product families share one curve. Card types enter only through exact matches.
- Colour shrinkage was fixed at 4 before the search and was not tuned.
- The ten reserved sets were not used. Draft strength was not measured.

## Reproduce

```sh
python scripts/audit_budget.py --rebuild --graphs docs/distributions
python -m pytest -q tests/test_budget_curve.py
```

The [summary](../data/budget_curve_v1.json) stores every setting tried, the test results, the factor ranges and the results at each cost.
