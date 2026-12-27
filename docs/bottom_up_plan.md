# Five ways to estimate a creature's mana cost

## Question and scope

Given a creature's starting power and toughness, colored mana symbols, rarity, card frame, product family and release year, what distribution of total mana values fits the printed designs? Holding the colored symbols fixed means any price change is in generic mana. The model does not get the actual generic cost, mana value or a feature calculated from either. This is a separate direction from forecasting stats at a known price. Never charge both differences.

Use the pinned development catalogue of normal, original common and uncommon creatures with supported positive costs. Count fixed starting counters once, exclude creatures that cannot survive entry on their own, and leave later triggers in the rules. Keep reserved sets closed.

## Order of inference

1. Fit the cost of a vanilla body from creatures without rules or keyword metadata. Retain power and toughness separately. Report raw cost distributions by body.
2. Measure the observed mana difference for a single keyword at identical power, toughness, colored symbols, rarity, frame and product family. Show counts and signed differences. Also estimate the difference from each simple card's frozen vanilla forecast, allowing sparse keywords to borrow information. Show how exact matching and modeling differ.
3. Freeze both earlier stages. On remaining creatures, learn the additional difference associated with combinations, rules effects, timing, amount, payment and unread text. Keep cards whose abilities were only partially understood in the evaluation. Show how forecasts change when each stage is added.
4. Evaluate the five methods on identical cards in parallel. Do not tune them on the test years or change generation during this comparison.

## Five distributions

| Model | What it tests |
|---|---|
| Empirical neighbors | Whether local examples adequately describe discrete outcomes without a prescribed shape |
| Rounded Gaussian | Whether a smooth additive mean with symmetric errors is sufficient |
| Rounded Student's t | Whether limiting the influence of extreme prices helps |
| Poisson | Whether modeling the count above the minimum mana cost improves calibration |
| Ordinal logistic | Whether cumulative probabilities across ordered mana thresholds fit better than count or symmetric assumptions |

## Evaluation

Train strictly before 2010, 2020 and 2024 respectively. Score 2010–19, 2020–23 and 2024 through June 2025 separately and together. Primary score is the ranked probability score, the sum of squared differences between forecast and observed cumulative probabilities at integer thresholds. Lower is better. Also report median absolute prediction errors averaged over cards, signed mean bias and sample sizes. Compare to each model's frozen earlier stages. Inspect the range of paired score differences under resampling whole sets. Earlier periods contribute more simple examples. Draw no modern keyword conclusion from one card. The comparison is descriptive and cannot identify the causal balance value of an ability.
