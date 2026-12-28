# Do effects predict a creature’s starting power and toughness?

## Plan

Follow the [cross-type study](effect_distributions.md) at `bac419a`. Keep the five effect families, frozen vanilla and keyword forecasts, full ability prices, supported bodies and generator unchanged. Use only the pinned development sample. Count fixed starting counters once. The seven reserved expansions stay closed.

1. Compare creatures with an immediate effect to other creatures from the same period at the same cost, casting color and rarity. Repeat with exact colored symbols. Measure power, toughness and how often power reaches five. This descriptive match can use mana value. The body prior must never see it.
2. Learn how often earlier creatures have each body relative to what their color and rarity predict. Use the existing seven-year half-life and add three observations to both sides of each frequency ratio to limit sparse adjustments. Compare the current prior with four alternatives. Pool all five effects for one exact-body adjustment, then learn family-specific adjustments for exact pairs, total stats and power minus toughness. Leave other designs unchanged.
3. Use 2010–19 as an earlier diagnostic. Evaluate 2020–23 and 2024 through June 2025 separately, training each time on earlier designs only. Score exact pairs before and after applying the same mana likelihood once. Compare joint Brier scores, paired 90% intervals by printed set, family and rarity splits, black five- and six-mana creatures, and the five recent weakening effects. Shuffle training labels within casting color and rarity as a check on the value of the family labels.
4. Replay 40 fresh paired drafts on seeds 361–400 with the pre-2024 fit. Validate each set. Compare the full joint distribution in matched cost, color and rarity groups, include fallback slots and measure how often each family actually appears. Consistent improvement over the unchanged and pooled controls on later printed cards and generated sets would justify further integration work.

## Decision

Keep the current body model. The most promising change is to adjust the frequencies of exact starting bodies for creatures that draw on entry. That improved predictions in both recent periods, including when each set was omitted in turn. It had little effect on the distribution of complete drafts. The other effects did not show the same benefit.

The [results](../data/effect_bodies_v1.json) include all five planned comparisons, additional power-only and toughness-only fits, the matched comparisons, shuffled labels and individual black card traces. The plan is in `7cc522b`. The extra fits, stricter keyword matches, split between draw and everything else, and draw-only draft policies are follow-ups to the initial results.

## Which stat differs?

For each creature with a recognized effect, compare its starting stats to the average of other creatures without any of the five recognized effects in the same period, at the same mana value, casting colors and rarity. Controls may have other abilities. Each matched target counts once, and cards may share controls. Negative differences mean the target had a lower stat.

| Period | Matched | Power difference | Toughness difference | Toughness difference with stricter controls |
| --- | ---: | ---: | ---: | ---: |
| 2010–19 | 66 of 67 | −0.17 | −0.25 | −0.20 on 61 |
| 2020–23 | 52 of 52 | −0.07 | −0.58 | −0.58 on 39 |
| 2024–June 2025 | 31 of 32 | −0.05 | −0.87 | −0.51 on 19 |

The stricter comparison also requires identical colored symbols, frame, classic keywords and pricing stage. Different designs qualify under that rule. Among the 18 recent draw creatures the toughness gap went from −0.88 to −0.31 on the 12 strict matches. This suggests caution about interpreting an average stat difference as a price. Reducing the expected toughness of every creature in these groups would miss the variation in how individual bodies are designed.

## How to use body frequencies without counting mana twice

The [replay](../scripts/audit_effect_bodies.py) retains the original candidate bodies and their color and rarity probabilities. For each earlier creature with a recognized entry effect, count its actual body and the fractional counts predicted by those probabilities. Weight both by the same seven-year half-life. For each candidate multiply its existing probability by

```text
(observed weighted count + 3) / (expected weighted count + 3)
```

The pooled control uses all five families. The other versions count exact pairs, total stats, power minus toughness, power alone or toughness alone within one family. Rare and unseen combinations stay close to their original probabilities. The fitted adjustment does not use printed mana. Only after adjusting the prior do we multiply by the existing probability of the requested cost and normalize. The price fits, colored symbols, legal candidate restrictions, entry counters and rules reader stay unchanged.

The pre-2024 fit had 92 draw, 26 damage, 21 destruction, 17 toughness reduction and 10 exile examples. For draw it multiplied the prior weight of a 2/1 by 1.48 and a 3/2 by 1.44, while a 2/3 received 0.80. These are relative weights before normalization. A 3/4 also rose to 1.38, which illustrates why a simple toughness reduction can miss useful patterns.

## Earlier designs predicting later ones

Each period uses only designs printed before it for training. Scores are joint Brier scores for exact starting power and toughness given the printed mana cost. Lower is better. The table covers only creatures with recognized effects. Other designs are unchanged.

| Adjustment | 2010–19, 67 cards | 2020–23, 52 cards | 2024–June 2025, 32 cards |
| --- | ---: | ---: | ---: |
| Existing model | 0.8971 | 0.8625 | 0.9108 |
| Pool the five effects | 0.8936 | 0.8506 | 0.9128 |
| Exact pair by effect | 0.8968 | 0.8542 | 0.8977 |
| Total stats by effect | 0.9007 | 0.8623 | 0.8989 |
| Power minus toughness by effect | 0.8911 | 0.8514 | 0.8984 |
| Power alone by effect | 0.8990 | 0.8594 | 0.9016 |
| Toughness alone by effect | 0.9015 | 0.8577 | 0.9241 |

The latest exact-pair adjustment improved Brier by 0.0131 against the existing model. The paired 90% interval for change was −0.0267 to −0.0009. Against the pooled version it improved by 0.0151, but pooling won in 2020–23. Before conditioning on mana, the later exact-pair score improved from 0.9536 to 0.9448. No printed target in either recent period had zero probability under the original fit.

As a negative control, we shuffled earlier effect labels 500 times within casting colors and rarity, leaving each test design intact. Shuffled labels matched or beat the correct labels in 86.8%, 39.6% and 8.2% of trials in chronological order. There is limited evidence that the distinctions between all five families generalize. The intervals here resample whole printed sets 2,000 times. They do not account for exploring multiple adjustments on previously studied periods.

### Draw accounts for the gain

| Period | Draw creatures | Current → exact pair | Other four families | Current → exact pair |
| --- | ---: | ---: | ---: | ---: |
| 2010–19 | 38 | 0.8701 → 0.8613 | 29 | 0.9325 → 0.9433 |
| 2020–23 | 31 | 0.8344 → 0.8187 | 21 | 0.9039 → 0.9066 |
| 2024–June 2025 | 18 | 0.9012 → 0.8735 | 14 | 0.9231 → 0.9288 |

For the 18 latest draw designs, the change was −0.0277 (90% interval −0.0540 to −0.0070). Omitting each of the seven sets from the scoring sample in turn gave improvements between 0.0173 and 0.0371. The change against pooling the five families also favored draw in both recent periods. Other effects combined showed small losses. These comparisons include bundled and conditional draw instructions. They cannot establish a specific stat discount for drawing one card.

On the five later black creatures that weaken a target on entry, all five started at five power or higher. Using exact pairs by effect moved the expected count from 1.17 to 1.13 and worsened Brier from 0.9739 to 0.9830. Adjusting power minus toughness moved that count to 1.27 but also worsened Brier. The high-power gap remains open.

## Generated sets

All ten variants passed validation on 40 drafts of 249 cards, seeds 361–400. The first draft's baseline draws matched the original color budget. The comparison included 3,876 common and uncommon creature slots, with 40 fallbacks. Of the 342 eligible slots, 266 drew cards, 47 dealt damage, 17 destroyed a creature, six exiled one and six reduced toughness. None of the nine eligible black slots at five or six mana reduced toughness.

Using the [same validation groups](color_validation.md), 3,418 slots matched across 60 groups. Lower joint total variation distance is better. The 90% intervals resample printed sets and draft seeds 1,000 times, with identical draws across methods.

| Policy | Changed bodies | Distance | Change vs current, 90% interval |
| --- | ---: | ---: | ---: |
| Default generator | 3,377 | 0.4483 | −0.0275 to +0.0143 |
| Current color budget | 0 | 0.4555 | — |
| Pool effects | 88 | 0.4547 | −0.0045 to +0.0025 |
| Exact pair by effect | 73 | 0.4534 | −0.0049 to +0.0014 |
| Total stats by effect | 62 | 0.4526 | −0.0039 to +0.0012 |
| Power minus toughness by effect | 74 | 0.4555 | −0.0025 to +0.0029 |
| Power by effect | 74 | 0.4534 | −0.0048 to +0.0012 |
| Toughness by effect | 73 | 0.4555 | −0.0019 to +0.0047 |
| Exact pair for draw alone | 61 | 0.4535 | −0.0050 to +0.0010 |
| Power minus toughness for draw alone | 63 | 0.4547 | −0.0033 to +0.0017 |

The full-draft check has limited sensitivity to draw. Restricting both sides to creatures with draw left **no** group with at least five printed examples at the same casting color, cost and rarity. Pooling colors left only one group, four-mana commons, covering 23 generated slots. The exact-pair adjustment reduced distance there from 0.783 to 0.739. That narrow result cannot validate the policy across costs or colors.

The next test should replay the same printed draw designs with and without their secondary effects, separating unconditional draw, draw followed by discard and draw with a payment or condition. Compare against the original and pooled draw priors. Use rolling earlier-year fits to increase the number of distinct designs contributing to the check. Additional random seeds alone cannot address the shortage of comparable printed designs.

## Reproduction

```bash
python -m scripts.frozen_prices
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m scripts.audit_effect_bodies --catalog /path/to/atlas/input/tagged.json --workers 4 --out report.json
python -m pytest -q tests/test_effect_bodies.py tests/test_effect_distributions.py tests/test_activation_prices.py
```
