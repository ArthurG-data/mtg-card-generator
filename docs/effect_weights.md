# Do effect weights fitted on separate drafts bring the boost back to print?

## Plan

Follow-up to the [draw of the mix of triggers](trigger_mix.md). That draw brought the roles of a creature's paragraphs to print and failed one criterion: the temporary boost ended at 14.1 per 100 against 8.5 in print, and 10.2 in print of 2016 to 2023. The draw gives the share of the effects it cannot write to the effects it can. This study fits one weight per effect so that the draw writes each effect as often as earlier print has it. Keep it offline, keep production defaults and the `color_power_v2` forecasts fixed and leave the seven reserved expansions closed.

A calculation on print before 2024 rules out the simpler fix of the last report. 22% of the printed paragraphs have an effect that no kept paragraph writes in any role. Sharing that 22% over all writable effects leaves the boost at 17.2% of the paragraphs against 13.4% in print, where the present rule gives 17.7%. The share has to be steered by what the generator ends up writing, which only a replay shows.

1. **Fit on other drafts.** Seeds 481–520, which the evaluation does not use. Replay the draw of the last study on them and measure each effect with the census on slots matched to printed creatures of 2016 to 2023.
2. **One weight per effect.** The weight is the printed rate divided by the generated rate. Fit it only for effects a kept paragraph writes and that are on at least 20 printed and 20 generated creatures in that comparison. Keep each step between one half and two. Repeat the replay with the weights applied and multiply, three rounds in all, with the product kept between one quarter and four. A paragraph with several effects takes the geometric mean of their weights.
3. **Draw with the weights.** Everything is as in the last study, except that the printed weight of each effect is multiplied by its fitted weight when the effect of a paragraph is drawn.
4. **Replay on identical drafts.** Seeds 521–560. Three variants on the same drafts: the merged bank variant, the draw of the last study and the weighted draw. Set mechanics are assigned as before. Bodies are redrawn from the fixed price of the new text with the same draw for each position. Report unsupported slots and body fallbacks.
5. **Measure with the census.** Matched slots against printed creatures of 2024 to June 2025, creatures per 100 with 90% intervals from reweighting sets and seeds, and paired changes on the same seeds. Add repeated rules text within a set and the change in power plus toughness on the rewritten creatures.
6. **Decide.** Compare the weighted draw with the merged bank variant under the criteria of the last study. Call it useful if tapping an opposing creature, damage to a player and abilities for a cost all move closer to print with paired intervals that exclude zero, granting a keyword does not move away from print, no other common kind moves away from print by more than two creatures per 100 with an interval that excludes zero, repeated text does not rise, every set validates and every paragraph reads back. Otherwise name the criterion that failed. Report the change from the last study's draw beside it. Deliver code, tests, saved results, the fitted weights and graphs.

The weights are fitted to print of 2016 to 2023 and to drafts the evaluation does not use. The printed rates of 2024 to June 2025 are known from the last two studies, so the test is not blind: it is known that print of the test period has the boost at 8.5 where earlier print has 10.2.

## Decision

**By the plan's rule, no, by a narrow margin and on a new kind. The weights bring the temporary boost back within what the plan allows, 11.2 per 100 against 8.5 in print where the unweighted draw had 14.1, and they move damage to a player closer. But the weight on granting a keyword pushes a keyword for a cost to 5.1 against 1.2 in print, 2.4 further from print than before where the plan allows 2. One weight per effect cannot tell a keyword for a cost from a static one. Fit the weights per timing and effect next.**

The weighted draw writes the same 2,236 paragraphs on the same 1,900 creatures as the draw of the last study and changes the text of 418 of them. Rates are creatures per 100 on the 3,453 slots matched to 683 printed creatures of 2024 to June 2025. "Before" is the merged bank variant, "drawn" is the last study and "weighted" is this one.

1. **Twenty effects get a weight.** On the drafts they were fitted on, the mean distance of those effects to print of 2016 to 2023 falls from 0.70 to 0.14 creatures per 100.
2. **The boost comes back within the plan's allowance.** It falls from 14.1 to 11.2 against 8.5 in print (gap +2.7, 90% interval +0.8 to +4.5), 1.7 further from print than before. Its weight is 0.71. Print of 2016 to 2023 has 10.2.
3. **Damage to a player moves closer.** It rises from 4.3 to 5.6 against 6.8 (gap −1.2, −2.8 to +0.0). Tapping an opposing creature stays at 3.0 against 2.6.
4. **A keyword for a cost fails the plan.** Granting a keyword rises from 10.9 to 12.5 against 10.7 in print, and the part for a cost from 4.1 to 5.1 against 1.2. That pair is 2.4 further from print than before the draw.
5. **The fit does not carry over exactly.** With the weights, granting a keyword is at 10.8 on the fit drafts, where the target was 10.6, and at 12.5 on the evaluation drafts. Without weights the same draw gives 8.9 and 10.9. The two are measured on other seeds and on slots matched to another period of print.
6. **Overshoots of the last two studies go.** Evasion falls from 4.5 to 2.4 against 3.1 and mill from 3.4 to 2.4 against 2.6.
7. **Nothing else moves.** The roles are those of the last study. Repeated rules text goes from 6.5 before to 5.1 (−1.4, −2.0 to −0.9). The rewritten creatures start with 5.29 power plus toughness before and 5.25 after. All 40 sets validate, no text is unread and 31 bodies fall back in each variant.

![Printed and generated creatures per 100 for the kinds that changed, before and with the weighted draw](distributions/effect-weights-kinds.png)

## The weights

The fit uses drafts 481 to 520 and print of 2016 to 2023. Rates are creatures per 100 on matched slots of those drafts.

| Effect | Printed 2016–23 | Drawn | Weighted | Weight |
|---|---:|---:|---:|---:|
| Pump itself | 10.7 | 13.1 | 11.1 | ×0.71 |
| Gain keyword | 10.6 | 8.9 | 10.8 | ×1.22 |
| Gain life | 5.4 | 4.5 | 4.8 | ×1.64 |
| Damage player | 4.9 | 3.5 | 4.9 | ×1.60 |
| Pump team | 3.5 | 3.3 | 3.5 | ×1.10 |
| Evasion | 3.3 | 5.4 | 3.4 | ×0.40 |
| Damage creature | 3.2 | 2.6 | 2.7 | ×1.88 |
| Return card | 2.9 | 3.6 | 3.0 | ×0.73 |
| Tap enemy | 2.7 | 2.6 | 2.7 | ×1.09 |
| Pump one | 2.3 | 2.2 | 2.4 | ×1.01 |
| Cheaper | 2.2 | 1.8 | 2.3 | ×1.23 |
| Untap | 2.2 | 2.5 | 2.2 | ×0.72 |
| Mill | 2.1 | 3.2 | 2.1 | ×0.55 |
| Shrink enemy | 1.9 | 1.1 | 1.8 | ×2.11 |
| Discard your own | 1.6 | 1.4 | 1.5 | ×1.43 |
| Bounce | 1.3 | 1.3 | 1.3 | ×0.85 |
| Graveyard hate | 1.2 | 1.0 | 1.1 | ×1.49 |
| Cannot fight | 1.1 | 0.8 | 1.1 | ×1.98 |
| Team cannot be blocked | 1.0 | 0.8 | 1.0 | ×1.29 |
| Fetch land | 0.8 | 0.8 | 0.8 | ×1.30 |

Gaining life and damage to a creature are still below print after three rounds, and their weights were still rising. Both are among the generator's listed effects, which this draw leaves alone, so it moves them little.

![Printed, drawn and weighted creatures per 100 for the ten most printed fitted effects, with their weights](distributions/effect-weights-weights.png)

## The replay

A gap is the variant minus print. The change is weighted minus before on the same seeds.

| Kind | Printed | Before | Drawn | Weighted | Gap of the weighted draw | Change from before |
|---|---:|---:|---:|---:|---:|---:|
| Tap enemy | 2.6 | 13.3 | 2.8 | 3.0 | +0.4 (−0.3 to +1.2) | −10.3 (−11.2 to −9.5) |
| Damage player | 6.8 | 12.9 | 4.3 | 5.6 | −1.2 (−2.8 to +0.0) | −7.3 (−8.2 to −6.3) |
| Ability for a cost | 21.7 | 30.9 | 25.8 | 25.8 | +4.1 (+0.2 to +7.3) | −5.0 (−6.1 to −3.9) |
| Gain keyword | 10.7 | 5.5 | 10.9 | 12.5 | +1.8 (−0.3 to +3.8) | +7.0 (+6.1 to +8.0) |
| Pump itself | 8.5 | 7.6 | 14.1 | 11.2 | +2.7 (+0.8 to +4.5) | +3.7 (+2.7 to +4.7) |
| Static rule | 14.4 | 8.7 | 14.9 | 14.9 | +0.4 (−1.3 to +2.2) | +6.1 (+5.0 to +7.3) |
| Trigger on attacking | 11.8 | 8.7 | 7.0 | 7.0 | −4.8 (−6.7 to −2.7) | −1.7 (−2.6 to −0.9) |
| Trigger on dying | 4.2 | 6.8 | 4.9 | 4.9 | +0.7 (−1.6 to +2.3) | −1.9 (−2.5 to −1.3) |
| Evasion | 3.1 | 2.2 | 4.5 | 2.4 | −0.7 (−1.7 to +0.3) | +0.2 (−0.4 to +0.7) |
| Mill | 2.6 | 1.0 | 3.4 | 2.4 | −0.2 (−1.0 to +0.7) | +1.4 (+0.8 to +1.9) |
| Return card | 2.6 | 0.5 | 2.2 | 1.7 | −0.8 (−1.6 to −0.1) | +1.3 (+0.9 to +1.6) |
| Pump one | 3.8 | 4.6 | 2.0 | 2.1 | −1.7 (−3.0 to −0.4) | −2.5 (−3.1 to −1.9) |
| Untap | 1.7 | 2.2 | 2.6 | 2.5 | +0.8 (−0.3 to +1.7) | +0.3 (−0.3 to +1.0) |

The gaps of tapping, damage, keyword grants and the boost add to 6.1 with the weights, against 8.6 for the unweighted draw and 22.9 before.

## Where the boost and the keyword arrive

The columns for print count all printed creatures of each period, not matched to generated slots.

| How it arrives | Printed 2016–23 | Printed 2024–25 | Before | Drawn | Weighted |
|---|---:|---:|---:|---:|---:|
| Boost, for a cost | 3.2 | 1.1 | 3.0 | 5.0 | 3.6 |
| Boost, static rule | 3.4 | 3.4 | 2.1 | 4.1 | 3.3 |
| Boost, on another event | 2.0 | 2.0 | 1.7 | 4.1 | 3.6 |
| Boost, on attacking | 1.3 | 1.8 | 0.9 | 1.4 | 1.1 |
| Boost, any | 10.2 | 8.3 | 7.6 | 14.1 | 11.2 |
| Keyword, for a cost | 3.5 | 1.1 | 2.8 | 4.1 | 5.1 |
| Keyword, static rule | 3.7 | 2.6 | 2.3 | 3.7 | 4.1 |
| Keyword, on attacking | 1.4 | 3.1 | 0.2 | 1.1 | 1.1 |
| Keyword, on another event | 0.9 | 2.3 | 0.4 | 0.8 | 0.9 |
| Keyword, on entering | 1.1 | 1.1 | 0.0 | 1.6 | 1.7 |
| Keyword, any | 10.6 | 10.3 | 5.5 | 10.9 | 12.5 |

A keyword for a cost was already above earlier print without weights, at 4.1 against 3.5, and one weight for every keyword grant raises it with the rest. The boost on another event has the same shape: 3.6 against 2.0. A weight per timing and effect can lower one delivery and leave another.

Print of the test period grants a keyword on attacking and on other events, 5.4 per 100 together, where earlier print has 2.3. Weights fitted on earlier print cannot follow that.

## Examples

Creatures of seed 521 that the weights changed, with their starting bodies.

| Cost | Before | Drawn | Weighted |
|---|---|---|---|
| {1}{G} | When this creature enters, target creature you control gets +1/+1 until end of turn. (1/1) | When this creature enters, you may mill four cards. (1/1) | When this creature enters, another target creature you control gains deathtouch until end of turn. (2/1) |
| {2}{U} | Flying. Whenever this creature attacks, tap target creature an opponent controls and put a stun counter on it. (2/2) | Flying. {2}: This creature gets +1/-1 until end of turn. (2/2) | Flying. {1}{U}: Untap this creature. (3/2) |
| {1}{R} | When this creature dies, this creature deals 1 damage to each opponent. (1/1) | {1}{R}: This creature gets +1/+0 until end of turn. (1/1) | {T}: Another target creature gains haste until end of turn. (2/3) |
| {2}{R} | This creature can't be blocked except by three or more creatures. (2/1) | {2}: This creature gains double strike until end of turn. (1/3) | {T}: This creature deals 1 damage to each opponent. (4/3) |
| {3}{G} | During your turn, this creature gets +0/+2. (4/4) | This creature can't be blocked by creatures with power 2 or less. (4/4) | This creature must be blocked if able. (4/4) |
| {W}{U} | When this creature enters, tap target creature an opponent controls. (2/2) | When this creature enters, target player mills four cards. (2/2) | When this creature enters, target creature gets +2/+0 and gains first strike until end of turn. (2/2) |

## Recommendation

1. **Do not adopt the weighted draw yet.** It fails one planned criterion, narrowly, and a keyword for a cost would be on 5 of 100 creatures against 1 in print.
2. **Fit a weight per timing and effect.** Use the effect's weight where a pair is too rare to fit. Rerun under the same criteria.
3. **Keep fitting on other drafts than the evaluation.** The same draw differs by two creatures per 100 between the two sets of drafts for granting a keyword, so a fit judged on its own drafts would look better than it is.
4. **Leave effects alone that the draw barely writes.** Gaining life and damage to a creature take a weight of 1.6 and 1.9 and move by 0.3 and 0.1. A weight should be fitted only where the draw writes most of the effect.

## Deviations from the plan

- Six fit drafts and three evaluation drafts were run as a smoke test before the full run. Their rates were printed.
- The fit replays its drafts a fourth time with the final weights. That pass only measures what the weights write.
- The draw of the last study now takes weights, and its audit takes the names of the variants it compares. The last study's results are reproduced: the bank and unweighted columns here equal its saved rates and intervals.

## Limits

- The test is not blind. The printed rates of 2024 to June 2025 were known from the last two studies.
- The weights aim at print of 2016 to 2023. Where print has moved since, they aim at the wrong rate.
- The fit and the evaluation match generated slots to different periods of print, so their rates differ for the same draw.
- An effect needs 20 printed and 20 generated creatures to get a weight. Rarer effects keep their printed share.
- Three rounds do not settle every weight.
- A weight changes what paragraphs do and not which paragraphs exist. Effects that no kept paragraph writes stay unwritten.
- The replay measures frequency and validation. It does not test play balance.

## Reproduction

The figures and tests read the committed results. Rebuilding the results requires the external [pinned atlas catalogue](budget_audit.md#data-sources-and-evaluation-split).

```bash
python -m scripts.effect_weights_figures
python -m scripts.frozen_prices
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m scripts.audit_effect_weights --catalog /path/to/atlas/input/tagged.json --out data/effect_weights_v1.json --workers 4
python -m pytest -q tests/test_effect_weights.py tests/test_trigger_mix.py
```
