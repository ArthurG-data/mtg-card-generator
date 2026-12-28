# Learning when creature effects happen

## Plan

Follow the [ability distribution audit](ability_distribution.md) at `baeb89d`. Keep the selected effects, colors, costs, keywords and frozen price models fixed. Test whether learning the rest of an ability together can correct the timing errors. This is a study only.

1. Link an effect to the trigger, prerequisite and amount in its own rules paragraph. Start with draw, creature tokens, +1/+1 counters, life gain and scry or surveil. Separate entry, death, attack, activation, other entries and other events. Keep unknown rules distinct from empty text. Exclude fixed starting counters and distinguish filtering from pure draw.
2. Score printed instructions from 2020–21, 2022–23 and 2024–June 2025 using only earlier designs for each fit. Compare separate distributions with successively linking timing to the effect, adding mana value, linking prerequisites to timing and linking quantity to timing. Pool sparse observations. Use joint log loss conditional on the effect, with paired uncertainty by printed set. Check results by family and period.
3. Replay 40 fresh first drafts (441–480) under the current renderer, linked timing, timing with prerequisites and the full model including quantity. Use the pre-2024 fit, shared random draws and bounded templates. Keep unsupported instructions intact and record coverage. Check each complete set and rebuild starting bodies with the same pre-2024 pricing model and random seeds.
4. Match printed 2024–June 2025 creatures to generated slots by casting color, mana value (6+ pooled) and rarity, requiring five printed designs. Check entry frequency by mana, unconditional and total draw, blanks, duplicate entry triggers, changes to repeatable effects and the joint distribution of starting power and toughness. Prefer improvements that survive the printed and draft checks. Leave the seven reserved expansions and production unchanged.

## Decision

**Keep timing and prerequisites together in the experiment. Keep production unchanged.** On later printed designs, timing helped predict whether a benefit required payment or a condition. In fresh drafts, matching effects to triggers and adding prerequisites cut unconditional entry draw from 5.05 to 1.45 per 100 creatures. The printed reference was 0.43. The change preserved the total draw tag count. Starting power and toughness showed no clear improvement or regression.

There is a limit to what these five families can correct. At one and two mana, **24.09 per 100 generated creatures already have entry triggers on instructions this pilot leaves untouched**, exceeding the 18.13 printed rate for all entry triggers. Of those 24.09, 17.64 have an entry trigger assigned a default effect and 6.44 have another unsupported effect on entry. The corresponding total at three or more mana is 24.48, against 36.18 printed. Both default rates are close to 17.6. Removing a uniform fraction of entry effects would obscure this difference.

The next experiment should model how often a creature receives a complete ability, starting with cheap creatures that currently get a default effect. Learn the rate of genuine blanks separately from rules outside the vocabulary. Preserve the improved draw mix. Check whether the rate of repeatable abilities and the starting body distribution improve before considering integration.

## Predictions on later printed designs

The [reader and forecast](../scripts/linked_creature_effects.py) link each explicit effect to its own paragraph. The [results](../data/linked_creature_effects_v1.json) include 703 instructions on 648 of 2,334 development creatures across 30 sets. The other 1,686 creatures include 18 blank designs and 1,668 with text outside this particular test. No score is assigned to an absent or unsupported instruction.

Each row below adds a predictor to the previous row. Joint log loss measures how much probability the model gives to the observed timing, prerequisite and amount, given the effect. Lower is better. The first comparison is a fitted statistical baseline. The draft test below uses the actual generator as its baseline.

| Forecast | 2020–21 | 2022–23 | 2024–June 2025 | All periods | Change from previous, 90% interval |
| --- | ---: | ---: | ---: | ---: | ---: |
| Separate components | 2.852 | 2.915 | 2.834 | 2.864 | — |
| Timing by effect | 2.812 | 2.878 | 2.765 | 2.815 | −0.050 [−0.084, −0.016] |
| Timing also by mana | 2.738 | 2.816 | 2.758 | 2.769 | −0.046 [−0.072, −0.021] |
| Prerequisite by timing | 2.613 | 2.703 | 2.631 | 2.647 | −0.122 [−0.150, −0.088] |
| Amount by timing and prerequisite | 2.573 | 2.665 | 2.595 | 2.609 | −0.038 [−0.056, −0.021] |

The prerequisite gain remained after excluding activated abilities (−0.088, interval −0.117 to −0.061). For draw alone the gain was −0.207. Quantity had mixed results. It helped life gain (−0.146) and scry or surveil (−0.176), was inconclusive for draw and tokens, and hurt counter predictions (+0.028, interval +0.003 to +0.055). Keep the quantity adjustment exploratory. These family breakdowns share observations with the overall comparison.

### What the model learns

- The three training periods contain 805, 1,041 and 1,253 instructions from strictly earlier years. The evaluation periods contain 236, 212 and 255. Every card in a period uses the same earlier fit. Fitted multinomial regressions share information through common coefficients and regularize interaction terms. The penalty uses C = 0.5 with a 0.1% uniform probability mixture for rare or absent levels.
- Timing starts with casting color and rarity. The next steps add family, family by color, mana value capped at six, and family by mana band (1–2 and 3+). Prerequisite and amount start with those same card and family predictors. Linking them adds timing and family by timing. The final amount forecast also sees the prerequisite. During scoring each factor conditions on the observed preceding components. During sampling it uses its own preceding choices.
- The reader distinguishes entry, death, attack, other entries, activation and other events. It counts explicit actions once per family per paragraph and removes fixed starting counters, reminders and quoted text. Draw excludes recognized filtering. A prerequisite can be plain, conditional or paid. Ordinary mana and tap costs are intrinsic to activation. Sacrifice, discard, life payment and other recognized additional costs are separate. Amounts are one, two, three or more, or variable. Tokens count by number created, regardless of their stats.
- The reader is conservative. It skips modal choices and misses indirect or implicit effects. It can misattribute qualifications in compound sentences. The printed interval uses 2,000 paired exponential reweightings of whole sets. It measures variation across development sets, without correcting for reader errors or repeated exploration. The seven reserved expansions stayed out of the study.

## Fresh draft replay

All 160 complete sets passed validation. The [replay](../scripts/audit_linked_creature_effects.py) used 3,938 common and uncommon creature slots in 40 fresh drafts. Of these, 1,452 carried a supported effect. Each alternative retained the same selected effects, colors, casting costs and keywords. Shared random draws paired the alternatives. The table shows rates per 100 matched creatures, weighting printed cell means to the same 3,527 slots in 60 cells supported by 683 recent designs.

| Measure | Printed | Current | Timing | With prerequisites | With quantity |
| --- | ---: | ---: | ---: | ---: | ---: |
| Entry at 1–2 mana | 18.13 | 50.37 | 32.21 | 32.21 | 32.21 |
| Entry at 3+ mana | 36.18 | 50.02 | 39.33 | 39.33 | 39.33 |
| Any entry | 29.19 | 50.16 | 36.58 | 36.58 | 36.58 |
| Two entry triggers | 0.00 | 6.49 | 0.20 | 0.20 | 0.20 |
| Conditional entry | 7.03 | 0.00 | 0.00 | 2.47 | 2.47 |
| Unconditional entry draw | 0.43 | 5.05 | 2.21 | 1.45 | 1.45 |
| Conditional entry draw | 0.90 | 0.00 | 0.00 | 0.62 | 0.62 |
| Primary entry draw, including filtering | 2.36 | 6.72 | 4.03 | 4.03 | 4.03 |
| Draw tag anywhere, excluding filtering | 8.02 | 6.61 | 6.61 | 6.61 | 6.61 |
| Entry and counters on same card | 3.84 | 10.89 | 4.51 | 4.51 | 4.51 |
| Entry and tokens on same card | 3.80 | 8.73 | 5.16 | 5.16 | 5.16 |
| Entry and life gain on same card | 2.96 | 4.00 | 1.84 | 1.84 | 1.84 |
| Potentially repeatable timing, five families | 21.75 | 8.19 | 25.01 | 25.01 | 25.01 |
| Two or more fixed units, five families | 6.59 | 5.56 | 5.56 | 5.56 | 5.36 |
| Blank rules | 0.34 | 12.48 | 12.48 | 12.48 | 12.48 |

Across all slots, unconditional entry draws fell from 207 to 60 and conditional entry draws rose from zero to 25. The draw tag stayed at 269. The five families now occur at potentially repeatable timings 3.26 points more often than printed (90% interval +0.49 to +5.61). This proxy counts attacks, activations, other entries and other events. It includes some one-use instructions such as sacrificing the source. It does not estimate actual uses during play.

### What depends on rendering choices

The model predicts broad classes of rules. The study uses representative conditions and payments, including controlling another creature or paying one mana. Other events use a small set of capped examples such as casting a second spell. Token creation on other entries requires a nontoken creature. Counter placement on death targets a surviving creature. The amount variant excludes variable quantities, caps life gain at three and other quantities at two, and restricts repeatable draw, counters and tokens to one. Each rewritten instruction must parse back to its sampled components.

The sensitivity checks below change one rendering choice at a time, before pricing. They were added after the initial comparison.

- Restricting timing to the generator's original five tags raises entry incidence from 36.58 to 42.05 per 100. The additional event templates account for part of the gain and cover only a fraction of the variety in printed rules.
- Allowing duplicate timings raises double entry from 0.20 to 1.19 per 100, still below the original 6.49. Both learning and the distinct timing constraint contribute.
- The fixed entry rates above count each card with an unchanged entry instruction once, including mixed cards with a second instruction eligible for rewriting. These are lower bounds for this experiment only.

### Starting bodies

Rebuild with the unchanged pre-2024 color budget and the same random choice per slot. The 27 fallback slots per method are included. Total variation measures the distance between generated and printed distributions of starting power and toughness within matched cells. Lower is better.

| Variant | Text changed | Body changed | Total variation | Brier | 90% interval for change in distance |
| --- | ---: | ---: | ---: | ---: | ---: |
| Current | 0 | 0 | 0.4622 | 0.8701 | — |
| Timing | 1,128 | 434 | 0.4611 | 0.8682 | −0.0096 to +0.0063 |
| With prerequisites | 1,224 | 440 | 0.4614 | 0.8686 | −0.0091 to +0.0068 |
| With quantity | 1,277 | 459 | 0.4610 | 0.8680 | −0.0093 to +0.0069 |

The body intervals use 1,000 paired resamples of draft seeds and printed sets, rechecking cell support. Ability rates use the [previous audit's](ability_distribution.md) 2,000 paired reweightings on fixed support. The apparent movement in body distance is smaller than its uncertainty. Validation checks structural consistency and does not establish gameplay balance.

## Reproduction

The plan was committed in `15c3904`.

```bash
python -m scripts.frozen_prices
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m scripts.audit_linked_creature_effects --catalog /path/to/atlas/input/tagged.json --workers 4 --out data/linked_creature_effects_v1.json
python -m pytest -q tests/test_linked_creature_effects.py tests/test_ability_distribution.py tests/test_draw_variants.py
```
