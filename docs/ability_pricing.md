# Pricing creature abilities after vanilla stats and keywords

## Plan

Freeze the first two layers of `color_power_v2` at commit `8e117b9`. Keep the shared discount above four power, linear toughness, the learned green term, symbols, year and all keyword adjustments. Save both distributions over mana values 1–20 on the 5,289 later development cards across the existing three time splits. Also check the full training fit on the latest 735 designs queried at year 2026. Keep the generator and seven reserved expansions unchanged.

1. Compare 2020–23 and 2024–June 2025 designs using only earlier training data in each period. Count non-keyword rules paragraphs, excluding fixed starting counters and reminder text. Keep mode choices with their parent. Separate one paragraph from two or more, including splits with and without classic keywords. A paragraph is a proxy for an ability. Several effects can share one paragraph.
2. Measure the mana added by the last layer and the gap between predicted and printed mana. At five and six mana, also measure how many creatures are expected to reach five power after that layer, separately for black and the other designs. This comparison conditions on cost. Use the full cost range when assessing mana forecasts.
3. Test keeping 0%, 25%, 50%, 75% or 100% of the last layer for cards with multiple rules paragraphs. Mix the two **mana distributions** before using their probability at the selected cost. Keep the joint body frequencies, candidate pool and keyword predictions fixed. Choose by lowest joint power/toughness Brier score in 2020–23 among choices that do not worsen the mana ranked probability score. Favor the current model on ties. Check the same choice in 2024–June 2025 with paired 90% intervals from resampling sets. Report the same grid on single paragraphs as a diagnostic.
4. Keep this exploratory. The development periods have been inspected before, and a better mean forecast alone cannot justify changing generation. Check whether any gain survives at low mana, across colors and rarities, and whether the observed black shortfall is specific to stacked abilities.

## Findings

**Keep the full adjustment for multiple paragraphs.** The five comparisons favor the current model in both periods for those cards. The more promising improvement concerns commons with one rules paragraph. Activated abilities show a particularly consistent overestimate. The generator stays unchanged.

### What is frozen?

[`frozen_prices`](../models/mana_layers.py) returns two mana distributions, first for vanilla stats and then with classic keywords. The ability step uses the second as its starting point. A [regression check](../scripts/frozen_prices.py) compares all 240,960 individual probabilities with the [saved forecasts](../data/vanilla_keyword_v1.npz) from before this study. The file stores unique float32 rows and an index per stage and design. Absolute tolerance is 0.000001. The largest observed difference was below 0.00000003.

This freezes the pricing method and its reference forecasts. Each period still fits the model on earlier cards. The 2026 probes use the complete bundled training data and are only regression checks. A future change to the two stages should get its own version and preserve this reference.

### How much of the ability adjustment helps?

On cards with one non-keyword paragraph, the last layer added 0.67 mana on average in 2020–23 and 0.61 in 2024–June 2025. With two or more paragraphs it added 0.59 and 0.48 respectively. These groups contain different effects, activation costs, rarities and bodies. The difference cannot tell us the price of adding a particular second ability to a given card.

A 75% weight combines 75% of the final mana probabilities and 25% of the probabilities after keywords, before choosing a body. A 0% weight stops at keywords. Ranked probability score (RPS) measures the mana distribution. The joint Brier score measures the distribution over exact starting power/toughness pairs given the printed cost. Lower is better for both.

| Period and paragraphs | Cards | RPS at 0% | 25% | 50% | 75% | 100% |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2020–23, one | 1,205 | 0.4990 | 0.4158 | 0.3657 | **0.3486** | 0.3646 |
| 2020–23, multiple | 270 | 0.7025 | 0.5870 | 0.5018 | 0.4469 | **0.4223** |
| 2024–June 2025, one | 538 | 0.4817 | 0.4094 | 0.3664 | **0.3527** | 0.3683 |
| 2024–June 2025, multiple | 160 | 0.5437 | 0.4627 | 0.4030 | 0.3646 | **0.3474** |

On multiple paragraphs, the selection rule picked 100%. A 75% weight increased the later mana error by 0.0171 (paired 90% interval +0.0073 to +0.0269) and barely changed joint Brier (+0.00005). On single paragraphs 50% minimized joint Brier in both periods, while 75% minimized mana RPS. The [saved results](../data/ability_pricing_v1.json) include the complete grid.

### Follow-up on rarity

A single rules paragraph can coexist with one or more keywords. Among 538 recent single-paragraph cards, the model overpriced the 248 with classic keywords by 0.23 mana on average and the other 290 by 0.07. A larger difference appeared across rarities.

| One paragraph, 2024–June 2025 | Cards | Predicted minus printed mana | RPS at 100% | RPS at 75% | Joint Brier at 100% | Joint Brier at 75% |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Common | 290 | +0.316 | 0.3192 | 0.2839 | 0.8303 | 0.8169 |
| Uncommon | 248 | −0.057 | 0.4259 | 0.4331 | 0.8996 | 0.8955 |

The same direction appeared in 2020–23. The 75% mixture reduced mana RPS on single-paragraph commons by 0.0358 and raised it on uncommons by 0.0224. As an exploratory check, applying it **only to single-paragraph commons** reduced overall mana RPS across the 735 recent designs from 0.3651 to 0.3512 (3.8%) and joint Brier from 0.8637 to 0.8585 (0.6%). The paired 90% intervals for the changes were −0.0192 to −0.0082 and −0.0076 to −0.0027. This comparison was chosen after looking at development data.

### Why the black shortfall persists

At five and six mana in 2024–June 2025, 16 of the 22 black cards had one rules paragraph. Nine of those started at five or more power. The model expected 3.33, accounting for 5.67 of the 7.76 missing high-power designs. Only five cards had multiple paragraphs, with three observed and 1.32 expected. In 2020–23 the single-paragraph group also accounted for most of the shortfall (15 observed, 7.44 expected). Across all 22 recent black cards, the common-only follow-up raised the expected count from 5.24 to 5.51 against 13 observed. A small improvement in average price accuracy leaves much of the [generation gap](color_validation.md) unresolved.

### Which abilities should we investigate next?

The timing check requires one paragraph, one distinct recognized timing and effect, no unread text, and no additional keyword priced by the ability layer. Classic keywords remain in the frozen estimate. The observed difference is printed mana minus that estimate. It includes any error inherited from the first two stages.

| Timing | Period | Cards | Observed difference | Model addition | Overestimate, 90% interval |
| --- | --- | ---: | ---: | ---: | ---: |
| Activated | 2020–23 | 173 | 0.15 | 0.53 | 0.38 [0.32, 0.44] |
| Activated | 2024–June 2025 | 54 | 0.08 | 0.40 | 0.32 [0.24, 0.42] |
| Enters | 2020–23 | 199 | 0.80 | 0.86 | 0.06 [−0.05, 0.18] |
| Enters | 2024–June 2025 | 62 | 0.77 | 0.85 | 0.09 [−0.11, 0.28] |

Next, compare the same effect on entry and on activation, separating mana payments, tapping and sacrifice. Hold stats, classic keywords, color and rarity fixed where possible. Test whether that distinction improves both mana forecasts and the generated pair distribution before adjusting any generator prices.

## Reproduction

The [audit](../scripts/audit_ability_pricing.py) follows the plan in `3442cba`. The single-paragraph 75% mixture, common-only comparison and timing analysis are follow-ups. Intervals use 2,000 paired whole-set resamples and do not correct for testing multiple variants. These are design forecasts on previously studied periods.

```bash
python -m scripts.frozen_prices
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m scripts.audit_ability_pricing --catalog /path/to/atlas/input/tagged.json --workers 4 --out report.json
python -m pytest -q tests/test_ability_pricing.py
```
