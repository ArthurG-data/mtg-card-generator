# How the generator distributes creature abilities

## Plan

Trace the [draw study](draw_variants.md) discrepancy upstream of body pricing at `b8e3295`. Keep every model, generator setting and reserved expansion unchanged. Work with common and uncommon creatures in validated first drafts.

1. Reproduce seeds 361–400 and check the findings on fresh seeds 401–440. Compare with the same 735 printed development designs from 2024 through June 2025. Use 2020–23 as a second reference. Observe keyword and ability selection, pairing of triggers with effects, and final rules before the body budget.
2. Count abilities, timing, conditions, effect families and common combinations on both sides using the same readers. Show coverage, including blank text and rules outside the supported vocabulary. Check whether a primary-effect rule hides draw in multi-effect designs.
3. Compare rates per creature at matched casting color, mana value (six and above pooled) and rarity. Require five printed examples per group and weight by generated exposure. Report absolute differences and 90% intervals from resampling printed sets and draft seeds. Check color, cost and rarity separately. Keep raw shares among draw cards separate from rates across all creatures.
4. Trace the origin of each self-entry instruction. Distinguish explicitly paired tags, triggers receiving a default effect and leftover effects assigned to entry. Measure whether the excess survives when only explicit entry triggers count. Inspect whether printed conditions survive the tag representation and whether the current renderer can express them. Treat any removal of rules as a counting diagnostic. No generated cards or prices change.

## Decision

**Test how the generator assigns timing and prerequisites before changing any prices.** It selects draw about as often as it appears on printed creatures. It puts far more of that draw on entry and loses the conditions that limit it. The same timing problem shows up with tokens and counters. A single reduction to the draw frequency would also remove draw from other timings where the generator is already short.

The [audit](../scripts/audit_ability_distribution.py) and [report](../data/ability_distribution_v1.json) reproduce the first 40 drafts and confirm the result on another 40. No generator settings, pricing layers or reserved expansions changed.

## Where entry abilities come from

The [sampler](../generation/keyword_sampler.py) chooses zero to two ability tags. Mana value and rarity inform how many tags it selects. Color and rarity inform which tags it selects, subject to compatibility with the keywords. An effect and its trigger each consume one tag. The [renderer](../generation/text_synthesizer.py) pairs the tags in a fixed order. A trigger alone gets a default effect for its color. An effect alone becomes an entry ability, except for mana production that becomes a tap ability.

Among the first 3,876 creatures, 877 had both a trigger and an effect selected, 1,274 had only triggers, 857 had only effects and 868 had neither. The renderer supplied 1,763 default effects and 1,066 entry triggers. Those are instruction counts. Two unpaired effects can produce two entry triggers on one card.

The table gives creatures per 100 after matching. The two printed columns use the same printed designs weighted to each batch's own mix. Each creature counts once in a row.

| Entry timing | Printed | Seeds 361–400 | Printed | Seeds 401–440 |
| --- | ---: | ---: | ---: | ---: |
| Any self-entry trigger | 29.35 | 49.56 | 29.13 | 47.40 |
| Explicit trigger with selected effect | — | 10.27 | — | 10.11 |
| Explicit trigger with default effect | — | 17.26 | — | 16.29 |
| Entry supplied by renderer | — | 22.03 | — | 21.00 |
| Two separate entry triggers | 0.00 | 6.03 | 0.00 | 5.34 |
| Conditional entry under the broader timing reader | 7.02 | 0.00 | 6.79 | 0.00 |

The first batch's entry excess was **20.21 percentage points** (90% interval 16.48 to 25.34). Counting only explicitly selected entry triggers leaves **−1.82 points** (−5.36 to 3.08). The fresh batch gave +18.27 and −2.73 points respectively. This isolates a step in the current process. Deleting those instructions would leave many cards without an effect.

### The overall average hides a cost pattern

| Mana value | Printed | Explicitly selected | After rendering | Fresh printed comparison | Fresh rendered |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1–2 | 18.28 | 27.38 | 48.52 | 17.91 | 48.14 |
| 3+ | 36.28 | 27.63 | 50.21 | 35.89 | 46.96 |

The printed increase is 18.00 points. The first batch increases by 1.70 points. The difference between those changes is −16.31 points (−22.06 to −10.32). It also appeared on fresh seeds (−19.17) and against 2020–23 designs (−19.98). The 1–2 versus 3+ split is an exploratory summary of the mana slices. It does not establish an optimal cutoff. The high end is sparse, with just 32 recent matched designs at six or more mana.

Both rarities show excess entry triggers. Commons reach 50.13 per 100 against 32.25 printed and uncommons reach 48.81 against 25.49. Blue stands out for primary draw on entry at 16.52 against 4.86, repeated at 15.15 against 5.31. These slices are descriptive. The printed draw counts are too small for separate templates by color, cost and rarity.

## Draw timing, prerequisites and bundles

| Per 100 matched creatures | Printed | Seeds 361–400 | Printed | Seeds 401–440 |
| --- | ---: | ---: | ---: | ---: |
| Draw tag anywhere, excluding filtering | 7.78 | 7.43 | 7.98 | 7.03 |
| Draw tag on a card without a self-entry trigger | 5.52 | 1.84 | 5.71 | 1.71 |
| Primary draw on entry, all variants | 2.21 | 6.93 | 2.33 | 6.49 |
| Unconditional | 0.40 | 5.50 | 0.45 | 5.34 |
| Conditional or variable | 0.84 | 0.00 | 0.90 | 0.00 |
| Draw then discard | 0.41 | 0.67 | 0.45 | 0.66 |
| Pay before drawing | 0.55 | 0.76 | 0.53 | 0.49 |
| Primary draw with another nonkeyword paragraph | 0.27 | 2.31 | 0.26 | 1.91 |
| Primary draw with another effect tag | 0.38 | 2.28 | 0.41 | 1.80 |

The draw tag and primary entry draw use different readers. Filtering has its own tag and can produce a draw instruction. The first batch sampled the draw tag on 7.46 per 100. Reading it back gives a difference from printed of −0.35 points (−1.33 to 0.77). Counting any draw mention on an entry line, including secondary effects, gives 7.08 against 2.21. Choosing a primary effect explains little of the gap.

Of 211 unconditional entry draws in the first batch, **155 came from unpaired effects**. In the fresh batch it was 159 of 208. Counting only explicit entry triggers brings primary draw to 1.87 against 2.21 printed, but unconditional draw remains high at 1.55 against 0.40 (difference +1.15, interval +0.64 to +1.60). The explicit subset still has no conditional draws.

Six of seven recent conditional or variable draws reduce to exactly the same two tags as Helpful Hunter, an unconditional draw. Skyship Buccaneer requires an attack and Loan Shark requires two spells. The seventh, Trade Route Envoy, also has a counters tag, exceeding the sampler's cap. The audit forced the entry draw template at each design's casting colors, cost and rarity. All seven rendered as unconditional. This probe tests the template in isolation. The generator also has separate filtering templates. A drawback such as life loss alongside draw does not count as a prerequisite.

### Raw draw counts before matching

| Source | Creatures | Unconditional | Conditional | Discard after | Paid | Total draw |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Printed 2024–June 2025 | 735 | 4 | 7 | 3 | 4 | 18 |
| Printed 2020–23 | 1,599 | 15 | 6 | 4 | 6 | 31 |
| Seeds 361–400 | 3,876 | 211 | 0 | 30 | 27 | 268 |
| Seeds 401–440 | 3,902 | 208 | 0 | 26 | 20 | 254 |

The [price study](draw_variants.md) required a supported body distribution. This analysis includes all slots before pricing. Removing the 40 fallback slots in the first batch removes one unconditional draw and one draw then discard, reproducing the previous 266.

## Coverage beyond draw

- **Counters and tokens.** The overall counters tag frequency is 15.89 against 17.57 printed. Cards with both a self-entry trigger and counters reach 12.23 against 3.84. For tokens the corresponding figures are 10.27 against 9.67 overall and 7.78 against 3.94 together with entry. Co-occurrence alone cannot link a tag to a specific trigger. The same large discrepancy is absent for entry with life gain or removal.
- **Missing rules.** 19.01 per 100 printed creatures yield no ability tag, close to 22.09 generated. Yet 16.12 printed creatures per 100 have a nonkeyword paragraph with no tag. Only 0.38 have blank text after removing reminders, compared with 13.02 generated. Another 8.60 printed creatures per 100 have at least one sentence the separate rules reader cannot interpret. These categories can overlap. An empty tag list is weak evidence for a vanilla creature.
- **Multiplicity.** At least two nonkeyword paragraphs occur on 21.47 printed versus 18.81 generated per 100. Two distinct trigger tags occur on 6.84 versus 12.79. The generator often supplies two timings, even though it rarely samples two complete abilities. The rendered text can exceed two tags because a missing trigger was supplied.

## Method and limits

The plan was recorded in `171e99e`. All 80 unmodified first drafts passed validation. Match on casting color (including colorless and pooled multicolor), mana value (6+ pooled) and rarity, requiring five printed creatures per cell. The two recent comparisons include 683 designs from nine sets in 60 cells, covering 3,418 and 3,500 generated slots. The earlier comparison includes 1,579 printed designs and 3,755 generated slots in 76 cells. Unsupported cells remain in raw counts. Each matched generated creature gets the printed mean for its cell. Intervals use the 5th and 95th percentiles of 2,000 independent exponential reweightings of whole printed sets and draft seeds, recalculating cell means and exposure each time. They describe development-sample variation. They do not cover reader errors, multiple comparisons or unseen sets.

The literal reader counts normalized self-entry triggers at the start of a paragraph. More complex shared triggers may be missed. The timing and primary-effect readers operate after removing fixed starting counters. Other triggered counters remain actions. The tag reader expands the catalogue's source placeholder before reading both samples. The report retains all 15 tags, five primary families, coverage, raw counts, matched frequencies and subgroup rates. The seven reserved expansions remain untouched.

## Next experiment

Compare the current sampler with a version that samples an effect together with its timing, then a version that also preserves prerequisites. Learn the combinations on earlier cards with pooling across sparse groups. Keep the total draw frequency, body and keyword prices under observation. Evaluate on later development designs and fresh draft seeds. Require better timing by mana value and fewer unconditional entry draws without increasing blank cards, duplicate entry triggers or errors in the starting body distribution. Keep rules outside the tag vocabulary separate from genuine vanilla cards.

## Reproduction

```bash
python -m scripts.frozen_prices
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m scripts.audit_ability_distribution --catalog /path/to/atlas/input/tagged.json --out data/ability_distribution_v1.json
python -m pytest -q tests/test_ability_distribution.py
```
