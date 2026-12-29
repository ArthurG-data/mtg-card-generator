# Do weights per timing and effect bring a keyword for a cost back to print?

## Plan

Follow-up to the [effect weights](effect_weights.md). One weight per effect brought the temporary boost back within the allowance and failed narrowly on a new kind: a keyword for a cost ended at 5.1 per 100 against 1.2 in print, because the weight that raises static keywords raises those for a cost with them. This study fits the weights per timing and effect. Keep it offline, keep production defaults and the `color_power_v2` forecasts fixed and leave the seven reserved expansions closed.

1. **Fit on other drafts.** Seeds 481–520 again, and print of 2016 to 2023, with the census on matched slots.
2. **One weight per timing and effect.** A pair such as "for a cost, grant a keyword" gets its own weight. So does each effect, and a pair that has no weight of its own uses the weight of its effect. Fit a weight only for what a kept paragraph writes and what is on at least 20 printed creatures and on at least 20 generated creatures that the draw may write.
3. **Aim the draw at what is left for it.** Creatures with a listed effect are not rewritten, and they carry some of these effects. The update is the printed rate minus the rate on those creatures, divided by the rate on the creatures the draw may write. As before, each step stays between one half and two, there are three rounds and the product stays between one quarter and four. A paragraph with several pairs takes the geometric mean of their weights.
4. **Replay on identical drafts.** Seeds 521–560. Three variants on the same drafts: the merged bank variant, the draw with the saved weights of the last study and the draw with the new weights. Set mechanics are assigned as before. Bodies are redrawn from the fixed price of the new text with the same draw for each position. Report unsupported slots and body fallbacks.
5. **Measure with the census.** Matched slots against printed creatures of 2024 to June 2025, creatures per 100 with 90% intervals from reweighting sets and seeds, and paired changes on the same seeds. Add repeated rules text within a set and the change in power plus toughness on the rewritten creatures.
6. **Decide.** Compare the new draw with the merged bank variant under the criteria of the last two studies. Call it useful if tapping an opposing creature, damage to a player and abilities for a cost all move closer to print with paired intervals that exclude zero, granting a keyword does not move away from print, no other common kind moves away from print by more than two creatures per 100 with an interval that excludes zero, repeated text does not rise, every set validates and every paragraph reads back. Otherwise name the criterion that failed. Report the change from the last study's draw beside it. Deliver code, tests, saved results, the fitted weights and graphs.

This is the fourth draw judged on seeds 521–560 against the same print, and each was designed after the last one's result. The criteria have not changed since the draw of the mix of triggers. The test is not blind.

The last report advised leaving alone the effects the draw barely writes. Step 3 replaces that advice: the update measures how much of an effect the draw writes and scales the step by it.

## Decision

**By the plan's rule, yes, for the first time in this series and by the smallest of margins. Every criterion holds. A keyword for a cost comes back from 5.1 to 4.4 per 100 against 1.2 in print, 1.7 further from print than before the draw where the plan allows 2. The temporary boost is at 11.5 against 8.5, 1.99 further from print than before. Against the last study's draw this is a trade and not a clear gain: a keyword for a cost falls by 0.7 and a boost for a cost rises by 0.9. Confirm the draw on drafts that no study has used before adopting it.**

The paired draw writes 2,236 paragraphs on the same 1,900 creatures as the last two studies and changes the text of 372 creatures from the last study's draw. Rates are creatures per 100 on the 3,453 slots matched to 683 printed creatures of 2024 to June 2025. "Before" is the merged bank variant, "weighted" is the last study and "paired" is this one.

1. **Forty-four weights are fitted.** Twenty-six are for a timing and an effect and eighteen for an effect. On the drafts they were fitted on, the mean distance to print of 2016 to 2023 falls from 0.57 to 0.23 creatures per 100 for the pairs and from 0.74 to 0.20 for the effects.
2. **The three targets move closer.** Tapping an opposing creature goes from 13.3 to 2.9 against 2.6 in print (change −10.4, 90% interval −11.2 to −9.6). Damage to a player goes from 12.9 to 5.2 against 6.8 (−7.7, −8.6 to −6.8). Abilities for a cost go from 30.9 to 25.8 against 21.7 (−5.0, −6.1 to −3.9).
3. **Granting a keyword stays closer.** It is at 12.3 against 10.7 in print (gap +1.7, −0.4 to +3.6), where it was 5.5 before.
4. **A keyword for a cost comes back within the allowance.** It falls from 5.1 to 4.4 against 1.2 in print (−0.7 from the last study, −1.0 to −0.4). It is still 3.2 above print.
5. **The boost passes by 0.01.** It is at 11.5 against 8.5 (gap +3.0, +1.1 to +4.8), 1.99 further from print than before. The last study had 11.2. The part for a cost rises from 3.6 to 4.5 against 1.1 in print, and the part on another event falls from 3.6 to 2.7 against 2.2.
6. **The four main gaps do not shrink.** The gaps of tapping, damage, keyword grants and the boost add to 6.6, against 6.1 for the last study and 22.9 before.
7. **The fit does not carry over exactly.** On the fit drafts a boost for a cost lands at 3.5, where the target was 3.4. The same weights give 4.5 on the evaluation drafts.
8. **Nothing else moves.** The roles are those of the last two studies. Repeated rules text goes from 6.5 before to 5.1 (−1.4, −1.9 to −1.0). The rewritten creatures start with 5.29 power plus toughness before and 5.25 after (−0.04, −0.10 to +0.01). All 40 sets validate, no text is unread and 31 bodies fall back in each variant.

![Printed and generated creatures per 100 for the kinds that changed, before and with the paired draw](distributions/pair-weights-kinds.png)

## The weights

The fit uses drafts 481 to 520 and print of 2016 to 2023. Rates are creatures per 100 on matched slots of those drafts. "Drawn" is the draw without weights and "paired" is the draw with the fitted weights.

| Timing | Effect | Printed 2016–23 | Drawn | Paired | Weight |
|---|---|---:|---:|---:|---:|
| Static rule | Gain keyword | 3.7 | 2.7 | 3.8 | ×1.26 |
| For a cost | Gain keyword | 3.5 | 3.4 | 3.8 | ×0.96 |
| Static rule | Pump itself | 3.5 | 3.8 | 3.6 | ×0.75 |
| For a cost | Pump itself | 3.4 | 4.1 | 3.5 | ×0.74 |
| Static rule | Evasion | 2.2 | 4.6 | 2.5 | ×0.32 |
| On another event | Pump itself | 2.0 | 4.0 | 2.6 | ×0.26 |
| Static rule | Cheaper | 1.9 | 1.8 | 2.0 | ×1.07 |
| Static rule | Pump team | 1.8 | 1.3 | 1.9 | ×1.62 |
| On another event | Damage player | 1.6 | 1.5 | 2.0 | ×0.72 |
| For a cost | Damage player | 1.5 | 1.4 | 1.6 | ×1.16 |
| On entering | Return card | 1.5 | 2.8 | 2.0 | ×0.25 |
| On attacking | Gain keyword | 1.5 | 0.9 | 1.1 | ×3.58 |
| On attacking | Pump itself | 1.4 | 1.6 | 1.3 | ×0.85 |
| On entering | Mill | 1.3 | 2.6 | 1.7 | ×0.25 |
| On entering | Shrink enemy | 1.1 | 1.0 | 1.3 | ×0.71 |
| Static rule | Cannot fight | 1.1 | 0.8 | 1.0 | ×1.89 |
| On entering | Damage player | 1.0 | 0.5 | 0.7 | ×3.17 |
| On entering | Tap enemy | 1.0 | 0.9 | 1.3 | ×0.68 |
| On entering | Gain keyword | 1.0 | 1.5 | 1.2 | ×0.35 |
| On another event | Gain keyword | 0.9 | 0.6 | 1.1 | ×1.43 |
| For a cost | Return card | 0.9 | 0.6 | 0.9 | ×1.80 |
| On entering | Pump one | 0.8 | 1.7 | 1.1 | ×0.25 |
| For a cost | Tap enemy | 0.8 | 0.9 | 0.8 | ×0.72 |
| On entering | Bounce | 0.8 | 0.9 | 1.1 | ×0.47 |
| For a cost | Evasion | 0.7 | 0.8 | 0.8 | ×0.73 |
| On entering | Pump team | 0.6 | 1.3 | 1.2 | ×0.25 |

A pair without a weight of its own uses the weight of its effect.

| Effect | Printed 2016–23 | Drawn | Paired | Weight |
|---|---:|---:|---:|---:|
| Pump itself | 10.7 | 13.1 | 10.7 | ×0.69 |
| Gain keyword | 10.6 | 8.9 | 10.9 | ×1.17 |
| Damage player | 4.9 | 3.5 | 4.6 | ×1.63 |
| Pump team | 3.5 | 3.3 | 3.7 | ×1.09 |
| Evasion | 3.3 | 5.4 | 3.3 | ×0.53 |
| Damage creature | 3.2 | 2.6 | 2.7 | ×4.00 |
| Return card | 2.9 | 3.6 | 3.1 | ×0.66 |
| Tap enemy | 2.7 | 2.6 | 2.7 | ×1.00 |
| Pump one | 2.3 | 2.2 | 1.9 | ×1.59 |
| Cheaper | 2.2 | 1.8 | 2.0 | ×1.72 |
| Untap | 2.2 | 2.5 | 2.7 | ×0.54 |
| Mill | 2.1 | 3.2 | 2.2 | ×0.52 |
| Shrink enemy | 1.9 | 1.1 | 1.5 | ×3.27 |
| Bounce | 1.3 | 1.3 | 1.5 | ×0.85 |
| Graveyard hate | 1.2 | 1.0 | 1.3 | ×1.33 |
| Opponent discards | 1.1 | 0.6 | 1.0 | ×2.45 |
| Cannot fight | 1.1 | 0.8 | 1.0 | ×2.04 |
| Team cannot be blocked | 1.0 | 0.8 | 1.1 | ×0.99 |

Five weights end at a limit. Four entry pairs are at 0.25 and still above print: returning a card, mill, a boost to one creature and a boost to the team. A weight is relative to the other effects of the same role. Six of the nine fitted entry pairs start above print, because entry triggers that look at cards or search have no kept paragraph and their share goes to the rest. Lowering all of them changes little. Damage to a creature is at 4.00 and moves from 2.6 to 2.7. The draw writes 0.6 of it and the creatures with a listed effect carry the rest.

Damage to a creature, an opponent's discard and damage to a player on entering were under 20 creatures in one round and were fitted in two.

![Printed, drawn and paired creatures per 100 for the ten most printed fitted pairs, with their weights](distributions/pair-weights-weights.png)

## The replay

A gap is the variant minus print. Both changes are on the same seeds.

| Kind | Printed | Before | Weighted | Paired | Gap of the paired draw | Change from before | Change from the last study |
|---|---:|---:|---:|---:|---:|---:|---:|
| Tap enemy | 2.6 | 13.3 | 3.0 | 2.9 | +0.3 (−0.4 to +1.1) | −10.4 (−11.2 to −9.6) | −0.1 (−0.3 to +0.2) |
| Damage player | 6.8 | 12.9 | 5.6 | 5.2 | −1.6 (−3.3 to −0.4) | −7.7 (−8.6 to −6.8) | −0.4 (−0.7 to −0.1) |
| Ability for a cost | 21.7 | 30.9 | 25.8 | 25.8 | +4.1 (+0.2 to +7.3) | −5.0 (−6.1 to −3.9) | +0.0 (+0.0 to +0.0) |
| Gain keyword | 10.7 | 5.5 | 12.5 | 12.3 | +1.7 (−0.4 to +3.6) | +6.8 (+6.0 to +7.7) | −0.2 (−0.7 to +0.3) |
| Pump itself | 8.5 | 7.6 | 11.2 | 11.5 | +3.0 (+1.1 to +4.8) | +4.0 (+3.0 to +5.0) | +0.3 (−0.5 to +1.1) |
| Keyword for a cost | 1.2 | 2.8 | 5.1 | 4.4 | +3.2 (+2.5 to +3.8) | +1.7 (+1.0 to +2.4) | −0.7 (−1.0 to −0.4) |
| Static rule | 14.4 | 8.7 | 14.9 | 14.9 | +0.4 (−1.3 to +2.2) | +6.1 (+5.0 to +7.3) | +0.0 (+0.0 to +0.0) |
| Trigger on attacking | 11.8 | 8.7 | 7.0 | 7.0 | −4.8 (−6.7 to −2.7) | −1.7 (−2.6 to −0.9) | +0.0 (+0.0 to +0.0) |
| Trigger on dying | 4.2 | 6.8 | 4.9 | 4.9 | +0.7 (−1.6 to +2.3) | −1.9 (−2.5 to −1.3) | +0.0 (+0.0 to +0.0) |
| Evasion | 3.1 | 2.2 | 2.4 | 2.6 | −0.5 (−1.6 to +0.5) | +0.4 (−0.1 to +0.9) | +0.2 (−0.0 to +0.5) |
| Mill | 2.6 | 1.0 | 2.4 | 2.1 | −0.5 (−1.3 to +0.4) | +1.0 (+0.5 to +1.6) | −0.3 (−0.6 to −0.1) |
| Return card | 2.6 | 0.5 | 1.7 | 1.9 | −0.7 (−1.4 to −0.0) | +1.4 (+1.1 to +1.8) | +0.2 (−0.2 to +0.5) |
| Pump one | 3.8 | 4.6 | 2.1 | 1.8 | −2.0 (−3.3 to −0.7) | −2.8 (−3.5 to −2.2) | −0.3 (−0.7 to +0.0) |
| Untap | 1.7 | 2.2 | 2.5 | 2.5 | +0.8 (−0.3 to +1.7) | +0.3 (−0.3 to +1.0) | +0.0 (−0.2 to +0.3) |
| Damage creature | 2.4 | 2.1 | 2.7 | 2.8 | +0.3 (−0.8 to +1.3) | +0.6 (+0.4 to +0.8) | +0.1 (+0.0 to +0.1) |

Three kinds end more than one creature per 100 further from print than before, each inside the allowance of 2: the boost by 1.99, the trigger on attacking by 1.71 and a keyword for a cost by 1.68. With the last study's weights the same three were at 1.70, 1.71 and 2.35. The rule judges kinds on at least 5 creatures per 100 in print or in either variant it compares. A keyword for a cost is now at 4.4, under that line, and it would pass if it were judged.

## Where the boost and the keyword arrive

The columns for print count all printed creatures of each period, not matched to generated slots.

| How it arrives | Printed 2016–23 | Printed 2024–25 | Before | Weighted | Paired |
|---|---:|---:|---:|---:|---:|
| Boost, for a cost | 3.2 | 1.1 | 3.0 | 3.6 | 4.5 |
| Boost, static rule | 3.4 | 3.4 | 2.1 | 3.3 | 3.4 |
| Boost, on attacking | 1.3 | 1.8 | 0.9 | 1.1 | 1.2 |
| Boost, on another event | 2.0 | 2.0 | 1.7 | 3.6 | 2.7 |
| Boost, any | 10.2 | 8.3 | 7.6 | 11.2 | 11.5 |
| Keyword, for a cost | 3.5 | 1.1 | 2.8 | 5.1 | 4.4 |
| Keyword, static rule | 3.7 | 2.6 | 2.3 | 4.1 | 4.1 |
| Keyword, on attacking | 1.4 | 3.1 | 0.2 | 1.1 | 1.4 |
| Keyword, on another event | 0.9 | 2.3 | 0.4 | 0.9 | 1.4 |
| Keyword, on entering | 1.1 | 1.1 | 0.0 | 1.7 | 1.4 |
| Keyword, any | 10.6 | 10.3 | 5.5 | 12.5 | 12.3 |
| Damage to a player, for a cost | 1.6 | 1.0 | 4.2 | 1.9 | 1.6 |
| Damage to a player, on another event | 1.5 | 3.3 | 1.8 | 2.5 | 2.3 |
| Damage to a player, on entering | 1.1 | 1.0 | 3.9 | 0.5 | 0.7 |
| Damage to a player, any | 4.8 | 6.4 | 12.9 | 5.6 | 5.2 |

The weights do what they were fitted to do where print held still. The static boost is at 3.4 against 3.4 in both periods, and the boost on another event comes down to 2.7 against 2.0.

They cannot follow print where it moved. Print of 2016 to 2023 has a boost for a cost on 3.2 creatures per 100 and a keyword for a cost on 3.5. Print of the test period has 1.1 of each. The paired draw has 4.5 and 4.4. Against the earlier print it was fitted on, that is 1.3 and 0.9 too many. Against the test period it is 3.4 and 3.3 too many. The same shift runs the other way for a keyword on attacking or on another event: 5.4 per 100 together in the test period, 2.3 earlier and 2.8 in the paired draw.

The last study gave every boost ×0.71 and every keyword grant ×1.22, so abilities for a cost drew fewer boosts and more keywords. With a weight per pair the two take ×0.74 and ×0.96 for a cost, and the boost on another event takes ×0.26. That is what earlier print asks for: without weights the draw was at 4.1 against 3.4 for a boost for a cost and at 3.4 against 3.5 for a keyword for a cost.

## Examples

Creatures of seed 521 that the new weights changed, with their starting bodies.

| Cost | Before | Weighted | Paired |
|---|---|---|---|
| {2}{R} | This creature can't be blocked except by three or more creatures. (2/1) | {T}: This creature deals 1 damage to each opponent. (4/3) | {T}: Target creature with power 2 or less can't be blocked this turn. (2/1) |
| {1}{R} | When this creature dies, this creature deals 1 damage to each opponent. (3/2) | As long as this creature is equipped, it has menace. (2/2) | As long as you control an artifact, this creature gets +1/+0 and has haste. (2/2) |
| {2}{U} | Flying. Whenever this creature attacks, tap target creature an opponent controls and put a stun counter on it. (2/2) | Flying. {1}{U}: Untap this creature. (3/2) | Flying. {2}: This creature gets +1/-1 until end of turn. (2/2) |
| {2}{W} | Flying, lifelink. When this creature enters, tap target creature an opponent controls. (2/3) | Flying, lifelink. When this creature enters, creatures you control get +1/+1 until end of turn. (1/1) | Flying, lifelink. When this creature enters, you may return another permanent you control to its owner's hand. (3/2) |
| {W}{B} | Whenever you cast an instant or sorcery spell, this creature gets +3/+0 until end of turn. (4/2) | Sacrifice this creature: Another target creature you control gains indestructible until end of turn. (1/3) | {1}{B}: This creature gets +1/+1 until end of turn. (4/2) |
| {W}{U} | When this creature enters, tap target creature an opponent controls. (2/2) | When this creature enters, target creature gets +2/+0 and gains first strike until end of turn. (2/2) | When this creature enters, exile target card from an opponent's graveyard. (2/2) |

## Recommendation

1. **Take the paired draw as the candidate and confirm it before adopting it.** It passes every planned criterion, one of them by 0.01 creature per 100, and it is the fourth draw judged on the same 40 drafts. Replay the bank variant and the paired draw on drafts no study has used, with the weights and the criteria as they are.
2. **Do not expect more from weights fitted on 2016 to 2023.** What is left is a shift in print: abilities for a cost that boost or grant a keyword fell to a third after 2023. Test whether a fit on the newest four years forecasts a later period better than a fit on eight.
3. **Give entry triggers more to write.** Four entry pairs sit at the lower limit and stay above print because the draw has no entry trigger that looks at cards or searches. Add kept paragraphs for those before fitting again.
4. **Keep the fit on other drafts than the evaluation.** A boost for a cost is at 3.5 on the fit drafts and 4.5 on the evaluation drafts with the same weights.

## Deviations from the plan

- Eight fit drafts and two evaluation drafts were run as a smoke test before the full run. Their rates were printed.
- The fit replays its drafts a fourth time with the final weights. That pass only measures what the weights write.
- The draw of the last study now looks up the weight of a paragraph's timing and effect and falls back to the weight of the effect. The last study's results are reproduced: the bank and weighted columns here equal its saved rates and intervals.
- The update takes the lower limit when the creatures the draw does not write already carry more of a kind than print has. This did not occur.

## Limits

- The test is not blind. The printed rates of 2024 to June 2025 were known from the last three studies, and this is the fourth draw judged on the same drafts.
- The pass rests on 0.01 creature per 100 for the boost. Another set of drafts could put it on either side of the allowance.
- The weights aim at print of 2016 to 2023. Where print has moved since, they aim at the wrong rate.
- The fit and the evaluation match generated slots to different periods of print, so their rates differ for the same draw.
- A pair needs 20 printed creatures and 20 generated creatures the draw may write to get a weight. Rarer pairs use the weight of their effect, and rarer effects keep their printed share.
- Three rounds do not settle every weight, and five weights end at a limit.
- A weight changes what paragraphs do and not which paragraphs exist. Effects that no kept paragraph writes stay unwritten.
- The replay measures frequency and validation. It does not test play balance.

## Reproduction

The figures and tests read the committed results. Rebuilding the results requires the external [pinned atlas catalogue](budget_audit.md#data-sources-and-evaluation-split).

```bash
python -m scripts.pair_weights_figures
python -m scripts.frozen_prices
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m scripts.audit_pair_weights --catalog /path/to/atlas/input/tagged.json --out data/pair_weights_v1.json --workers 4
python -m pytest -q tests/test_pair_weights.py tests/test_effect_weights.py tests/test_trigger_mix.py
```
