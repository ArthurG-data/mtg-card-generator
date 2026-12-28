# How many abilities should a creature receive?

## Plan

Follow the [linked effect pilot](linked_creature_effects.md) at `d2bff5c`. Keep this analysis offline, keep the pricing layers fixed and leave reserved expansions untouched.

1. Count zero, one or two-plus additional abilities after removing fixed starting counters and evergreen keywords. Keep modal options with their parent. Count other named mechanics and unknown paragraphs, and check a narrower nonkeyword count. Distinguish genuine blanks from cards where the generator has no effect tag.
2. Forecast the joint distribution of count and self-entry on 2020–21, 2022–23 and 2024–June 2025 designs, using only earlier years per fit. Compare a pooled distribution, mana and rarity, adding color, adding evergreen presence, then adding an era trend. Score count, entry and their combination with Brier scores and paired intervals by set. Repeat within creatures outside the generator's ten effect tags.
3. Replay fresh seeds 481–520. Retain the previous prerequisite pilot on supported effects. On slots with no selected effect, compare keeping the old rules, changing count alone, changing entry timing at the original count, and learning both. Use bounded examples for missing rules. Hold cost, keyword, rarity and color fixed. Validate complete sets and rebuild starting bodies with the same pre-2024 model and random seeds.
4. Match against recent printed designs by casting color, mana value (6+ pooled) and rarity with at least five printed examples. Check blanks, counts, entry on cheap and expensive creatures, draw, duplicate triggers, repeated templates and starting power/toughness. Separate improvements from assumptions imposed by the template vocabulary.

## Decision

**Use a recent window for the next experiment. Keep this renderer out of production.** The best joint forecast trained on the previous four years. It brought the entry rate at one and two mana from 29.12 to 19.89 per 100 creatures, close to the printed 18.12. It also reduced blank rules from 13.12 to 1.13 per 100. The templates repeated too often and the distribution of starting bodies showed no clear gain.

The [forecast](../scripts/creature_ability_counts.py), [draft replay](../scripts/audit_creature_ability_counts.py) and [results](../data/creature_ability_counts_v1.json) follow the plan committed in `88407b2`. The four-year window was an exploratory follow-up after the historical trend overestimated how often creatures have no additional abilities. These comparisons use development cards. The seven reserved expansions remain untouched.

## What counts as an ability?

A trigger and its effect form one instruction. An activated cost and its effect also count together. Count one per rules paragraph, keeping modal bullets and dice outcomes with their parent. Remove reminders, fixed starting counters and standalone classic keywords including ward. Count each other recognized named mechanic and retain unrecognized paragraphs. Thus a flying creature with cycling and a death trigger has two additional abilities. A flying creature alone has zero and still has text. The narrower check omits all keyword lines.

Of 735 recent printed creatures, 12 had zero additional abilities, 439 had one and 284 had two or more. Excluding all keywords changes these counts to 37, 538 and 160. Only two were blank. Among the 354 creatures without any of the generator's ten effect tags after removing starting counters, 139 had rules that produced neither a trigger nor an effect tag. Treating these as vanilla loses real instructions.

## Forecasting later designs

The model assigns probabilities to five possibilities. Zero additional abilities cannot have an entry trigger. One and two-plus can each have one or none. The model scores the joint outcome and its count and entry marginals separately. Lower Brier scores indicate better probability forecasts.

| Inputs | Count | Entry | Joint | Joint on cards without an effect tag |
| --- | ---: | ---: | ---: | ---: |
| Pooled | 0.4759 | 0.2194 | 0.7027 | 0.6709 |
| Mana and rarity | 0.4636 | 0.2122 | 0.6861 | 0.6561 |
| Add color | 0.4629 | 0.2118 | 0.6858 | 0.6522 |
| Add evergreen presence | 0.4652 | 0.2121 | 0.6897 | 0.6572 |
| Add a linear release trend | 0.4656 | 0.1970 | 0.6798 | 0.6599 |
| Replace trend with previous four years | 0.4539 | 0.1952 | 0.6676 | 0.6445 |

Mana and rarity improved the joint score by 0.0166 across all designs. Color had little additional effect overall, but improved the score by 0.0039 in the subset without an effect tag (90% interval for the change −0.0059 to −0.0020). Adding evergreen presence alone worsened both joint scores. The recent window beat the trend by 0.0122 overall (−0.0155 to −0.0090) and 0.0154 without an effect tag (−0.0230 to −0.0088).

| Evaluation period | Creatures | Trend, joint | Previous four years, joint |
| --- | ---: | ---: | ---: |
| 2020–21 | 804 | 0.6644 | 0.6522 |
| 2022–23 | 795 | 0.6681 | 0.6554 |
| 2024–June 2025 | 735 | 0.7093 | 0.6977 |

For each period we fit regularized multinomial regressions (C = 0.5) on strictly earlier designs. The trend predicts at the start of the period. The short window keeps color, rarity, mana value capped at six and evergreen presence. It uses 1,386, 1,521 and 1,599 training designs respectively. Each score comparison uses 2,000 paired exponential reweightings of whole printed sets. The intervals exclude uncertainty from choosing the window after seeing the trend results.

## Fresh drafts

Forty new seeds generated 3,939 common and uncommon creature slots. Each alternative starts with the previous linked timing and prerequisite pilot. On the 2,159 slots with no selected effect and no Equipment rules, we vary how many additional abilities to assign and whether one triggers on entry. The other slots keep the prior pilot's text. All 200 sets passed validation after rebuilding starting bodies. Each alternative had 25 body fallbacks, included in the comparison.

- **Count** draws a new count from the trend model and retains the existing entry status whenever the new count is positive. Additional lines use non-entry templates.
- **Timing** retains the old count and draws entry status conditional on it.
- **Joint** draws a count and then entry status conditional on that count. It shares the count draw with Count.
- **Recent** uses the same procedure and random draws with a four-year fit on 910 qualifying designs from 2020–23. Only the count and entry model changes. All alternatives share the earlier effect model, fallback templates and frozen body pricing.

The table gives cards per 100 creatures after matching on casting color, mana value (6+ pooled) and rarity. Require five printed examples and weight each printed cell mean by draft exposure. This retained 3,454 slots and 683 printed designs across 60 cells.

| Measure | Printed | Prior pilot | Count | Timing | Joint | Recent |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Blank text | 0.31 | 13.12 | 1.68 | 13.12 | 1.68 | 1.13 |
| Zero additional abilities | 1.65 | 22.29 | 6.02 | 22.29 | 6.02 | 3.53 |
| One | 61.12 | 60.74 | 75.28 | 60.74 | 75.28 | 77.13 |
| Two or more | 37.23 | 16.97 | 18.70 | 16.97 | 18.70 | 19.34 |
| Two or more nonkeyword paragraphs | 21.17 | 16.97 | 14.97 | 15.37 | 15.32 | 15.66 |
| Entry at 1–2 mana | 18.12 | 29.12 | 27.44 | 18.45 | 22.26 | 19.89 |
| Entry at 3+ mana | 35.44 | 35.90 | 33.94 | 31.65 | 38.61 | 36.88 |
| Any entry | 28.86 | 33.32 | 31.47 | 26.64 | 32.40 | 30.43 |
| Activation paragraph | 21.67 | 24.78 | 27.91 | 24.67 | 27.82 | 29.33 |
| Cycling | 1.10 | 0.00 | 7.09 | 2.84 | 7.01 | 7.53 |

Keeping existing effects fixed preserved the explicit draw tag (7.18 per 100), unconditional entry draw (1.27), conditional entry draw (0.64) and duplicate entry triggers (0.15). Cycling also draws a card in play. The explicit draw tag misses that increase in card filtering.

![Cheap entry triggers, blank text and multiple abilities across the two pilots and printed cards](distributions/ability-counts.png)

### Where the second ability is missing

The recent fit still falls short by **17.89 points** for two-plus abilities. Two overlapping breakdowns explain where to investigate.

- **By selected effect.** Creatures with a recognized effect and at least two abilities account for 20.83 per 100 printed versus 6.31 generated. That 14.52-point gap is 81% of the shortfall. The experiment leaves those effects alone. Creatures without a recognized effect account for the remaining 3.37 points.
- **By mechanic.** Named mechanics bring another 16.06 per 100 printed creatures across the two-ability threshold versus 3.68 generated. The remaining gap for two nonkeyword paragraphs is 5.51 points. In the raw recent sample, 63 of 157 multi-ability creatures with an effect tag need a named mechanic to reach two. The most frequent examples include disguise, plot, saddle and cycling. Earlier sets use a different mix.

The next experiment should estimate the probability of **a companion mechanic on a card that already has an effect**, then select from a vocabulary shared within the set. Evaluate on later sets and track repetition, card filtering, body size and the narrower two-paragraph measure. Raising the count alone would keep substituting the same few rules for many distinct abilities.

### Body and variety checks

| Policy | Count and entry distance | Starting body distance | Body Brier | Texts changed | Bodies changed |
| --- | ---: | ---: | ---: | ---: | ---: |
| Prior pilot | 0.3724 | 0.4509 | 0.8675 | 0 | 0 |
| Count | 0.2835 | 0.4556 | 0.8709 | 1,430 | 571 |
| Timing | 0.3443 | 0.4533 | 0.8684 | 624 | 212 |
| Joint | 0.2774 | 0.4566 | 0.8712 | 1,720 | 705 |
| Recent | 0.2635 | 0.4560 | 0.8706 | 1,757 | 696 |

Distance is the average within-cell total variation weighted by generated counts. The recent policy reduced joint count and entry distance by 0.1089 (90% interval for the change −0.1480 to −0.0775). Starting body distance rose by 0.0052 (−0.0083 to +0.0128). The intervals use 1,000 paired resamples of printed sets and draft seeds with cell support rechecked. Mean starting power and toughness fell from 2.46/2.63 to 2.40/2.58, compared with 2.50/2.65 printed. The body comparison cannot rule out a regression.

![Paired changes in distance for count and entry versus starting power and toughness](distributions/ability-tradeoffs.png)

The templates intentionally cover a small range. Keep existing compatible instructions first. New entry triggers use the generator's color default. For missing non-entry rules, sample a paragraph type by color and rarity, pooling with 20 observations from the broader distribution. The pilot uses one cycling cost for other named mechanics, one bounded example each for activations and triggered effects, and conditional stat boosts by color. The model can therefore improve counts while losing variety.

Among cards with additional abilities, extra copies of the same normalized full text within a set rose from 9.63% to 13.22%, against 0.14% printed. This diagnostic uses all slots, removes reminders, and counts copies after the first. The small vocabulary, excess cycling and uncertain body cost rule out integration at this stage.

## Reproduction

The figures read the committed JSON reports. Rebuilding the underlying reports also requires the external [pinned atlas catalogue](budget_audit.md#data-sources-and-evaluation-split).

```bash
python -m scripts.ability_review_figures
python -m scripts.frozen_prices
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m scripts.audit_creature_ability_counts --catalog /path/to/atlas/input/tagged.json --workers 4 --out data/creature_ability_counts_v1.json
python -m pytest -q tests/test_creature_ability_counts.py tests/test_linked_creature_effects.py tests/test_ability_distribution.py
```
