# Entry effects, conditions and the missing high-power creatures

## Plan

Freeze vanilla and keyword prices, the color frequencies and the generator at `974e558`. Use only development data. The earlier investigations have already examined both time periods. The seven reserved expansions stay closed.

1. Trace all 22 monoblack five- and six-mana designs from 2024 through June 2025. Keep the one activation covered by the [previous study](activation_prices.md) as a control. Count fixed starting counters once. For each card compare its actual starting body, probability of five power before and after ability pricing, predicted minus printed mana, and the effects detected by the reader. Check which entry costs, conditions and scaling clauses it loses or misclassifies.
2. Separate entry triggers with explicit payments, conditions or variable benefits from other entry triggers. Keep explicit conditions outside entry in their own group. Preserve plain optional benefits, later attacks and triggers on other creatures as separate cases from entry. These labels describe the text. A conditional bonus can accompany an unconditional effect.
3. Fit on earlier cards and compare 2020–23 with 2024–June 2025. For each group test 0%, 25%, 50%, 75% and 100% of the last layer using the [same mixture and selection rule](ability_pricing.md). Choose on 2020–23 only, minimizing joint body Brier without increasing mana RPS. Keep full weight below 20 examples and outside the groups. Report a conditional-only variant and one also covering plain entry. Check bias, high-power counts, other colors and rarities, and separate cards with additional rules. Use paired whole-set 90% intervals.
4. Compare the selected weights with the unchanged pre-2024 budget and default generator on 40 fresh paired seeds (281–320). Reuse the [joint body validation](color_validation.md), including fallback cards and identical random draws across budget variants. Verify how many generated rules actually exercise each category. Leave the model unchanged.

## Decision

Keep the current prices. A steep discount for conditional entry effects failed on the later period. A smaller adjustment to conditions outside entry helped on printed cards, but appeared too rarely in generated sets to establish a benefit there. The [report](../data/entry_prices_v1.json) includes the five weights, subgroup scores, paired intervals and every card in both black samples.

## Where the missing power went

In the later period 13 of 22 black creatures costing five or six mana started with at least five power. For each printed design we summed the probabilities of reaching that threshold at its given mana cost. The model expected 11.48 before the final ability layer and 5.24 after it. Fixed starting counters are included once. Mean mana error is predicted minus printed at the **actual** starting stats.

| 2024 through June 2025 | Cards | Printed at 5+ power | Expected after keywords | Expected after abilities | Mean mana error |
| --- | ---: | ---: | ---: | ---: | ---: |
| Weakens an opposing creature on entry | 5 | 5 | 3.82 | 1.17 | −0.68 |
| Other entry effects | 6 | 2 | 3.33 | 1.81 | −0.62 |
| Other explicit conditions | 5 | 3 | 1.66 | 0.73 | +0.56 |
| Previous activation control | 1 | 0 | 0.36 | 0.23 | +0.41 |
| Remaining designs | 5 | 3 | 2.31 | 1.31 | −0.30 |

Five designs account for 3.83 of the 7.76 missing high-power creatures, about 49%. This was an exploratory grouping after inspecting the traces. Only one of three comparable designs reached five power in 2020–23. For all 53 earlier black cards in this mana range, 19 reached five power and the model expected 9.07.

The two prediction directions matter. The model can underestimate the cost of a printed 5/3 and still assign it little weight when choosing among many bodies at six mana. Body selection multiplies the prior frequency of each body by the probability of the specified mana cost for that body, then normalizes across all candidates. A lower price can move a candidate farther from the specified cost.

### What the rules reader sees

| Design | Starting body | Chance of 5+ power after keywords → after abilities | Reader observation |
| --- | --- | ---: | --- |
| Wick's Patrol | 5/3 | 98% → 15% | Recognizes mill and a variable reduction. The graveyard calculation is absent from the price features. |
| Miasma Demon | 5/4 | 63% → 11% | Counts discarding and weakening separately. It misses the payment link and the distinction between a variable number of targets and a fixed −2/−2. |
| Tragic Banshee | 5/3 | 55% → 14% | The conditional upgrade from −1/−1 to −13/−13 produces the same weakening facts as Ambush Gigapede. |
| Ambush Gigapede | 6/2 | 68% → 21% | The effect has a fixed −2/−2. The price features omit its amount. |
| Gurmag Rakshasa | 5/5 | 98% → 57% | Recognizes both the friendly boost and opposing reduction, losing both magnitudes. |

Two other checks exposed payment and timing issues. On Arbiter of Woe the additional sacrifice cost produces both a static sacrifice and a static removal effect. Undercity Eliminator's optional sacrifice and exile appear as two entry effects without a payment link. Max speed on Streaking Oilgorger yields the same static keyword facts as the unconditional sentence. The trace records the features used by the model. Missing features alone cannot establish the direction of a price error.

As a follow-up we masked only facts ending in `shrink enemy` for the five queries and all their candidate bodies, keeping the ability stage, other effects, training examples, body frequencies and earlier forecasts fixed. Expected high-power bodies rose from 1.17 to 2.92. Mean mana error fell further below zero, from −0.68 to −1.09. Mana ranked probability score (RPS) worsened from 0.5785 to 0.7838 and joint power/toughness Brier worsened from 0.9739 to 1.0262. Both scores also worsened on the three earlier designs. Removing a fact changes which historical neighbors contribute to the forecast. This measures model sensitivity, not the mana value of that effect.

## Testing ability weights

The [audit](../scripts/audit_entry_prices.py) uses text patterns independent of stats and prices. It keeps the previous activation control separate. Self-entry triggers with an explicit payment or additional casting cost take priority, followed by those with a condition or variable amount, then plain entry. An optional benefit by itself stays plain. Outside entry we flag explicit conditions including “if”, “unless”, “as long as”, max speed and committing a crime. This is a heuristic. It can include “if you do” and miss implied restrictions. On a card with several abilities the weight applies to the entire last layer.

Weights mix the keyword and full mana distributions before normalizing body probabilities. Each fit uses cards from before the start of its evaluation period. We chose weights on 1,599 designs in 2020–23 and evaluated them on 735 designs from 2024 through June 2025. Both periods are development data. Lower scores are better. Changes below are relative to full weight on the same later cards.

| Group | Earlier / later cards | Selected weight | Change in mana RPS | Change in body Brier |
| --- | ---: | ---: | ---: | ---: |
| Paid entry | 18 / 14 | 100% by sample minimum | 0 | 0 |
| Conditional or variable entry | 120 / 54 | 25% | +0.2223 | +0.0199 |
| Plain entry | 328 / 146 | 100% | 0 | 0 |
| Conditions outside entry | 225 / 129 | 75% | −0.0169 | −0.0081 |

The two planned variants coincide because plain entry kept full weight. Among the 22 black cards the expected count rose to 5.93. Across all 735 cards mana RPS worsened by 0.0134 (paired 90% interval +0.0073 to +0.0198) and body Brier changed by +0.00004 (−0.00158 to +0.00184). Among the 54 conditional entry designs across colors the model would expect 8.19 at five power instead of 4.34, against three observed.

We also isolated the 75% weight outside entry after examining the group results. Across all 735 cards, RPS improved by 0.00296 (change −0.00551 to −0.00059) and Brier by 0.00142 (−0.00217 to −0.00078). The black count reached only 5.37. Both scores improved for common cards and for the pooled other colors. Both worsened on the subset with additional rules, and mana RPS worsened slightly for five- and six-mana creatures outside black. Printed intervals resample whole sets 2,000 times and omit uncertainty from choosing the groups.

## Generated sets and next test

All 40 seeds passed validation for the default generator, unchanged color budget and three experimental policies. The 3,918 common and uncommon creature slots included 23 fallbacks. Baseline draws matched the actual color budget on all 99 eligible cards in seed 281. We matched 3,500 slots across 60 color, mana and rarity groups. Total variation distance was 0.4481 for the default generator and 0.4546 for every budget variant. The paired 90% interval for change versus the unchanged budget was −0.00062 to +0.00061 over 1,000 resamples of printed sets and draft seeds.

The drafts contained 1,923 plain entry triggers, 26 paid entries, **zero conditional or variable entries** and seven conditions outside entry. Only three bodies changed. None of the 92 five- and six-mana black creatures exercised either adjusted group or had a weakening effect on entry. These drafts provide little evidence about the proposed adjustments.

Next, hold the designs fixed and compare candidate bodies for the eight printed weakening effects on black creatures costing five or six mana across both periods. Trace the prior frequency, historical neighbors and likelihood of the printed cost for each candidate. Check whether the loss of high-power bodies comes from sparse historical matches, payment handling or the size of the reduction before changing prices.

## Reproduction

The plan was committed in `37f9cae`. The weakening analysis and the separate outside-entry replay are exploratory. The seven reserved expansions remain closed.

```bash
python -m scripts.frozen_prices
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m scripts.audit_entry_prices --catalog /path/to/atlas/input/tagged.json --workers 4 --out report.json
python -m pytest -q tests/test_entry_prices.py tests/test_activation_prices.py tests/test_color_generation.py tests/test_ability_pricing.py tests/test_color_budget.py tests/test_mana_layers.py
```
