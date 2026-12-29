# Does the paired draw pass again on drafts no study has used?

## Plan

Follow-up to the [weights per timing and effect](pair_weights.md). That draw passed every planned criterion on seeds 521–560, one of them by 0.01 creature per 100: the temporary boost ended 1.99 further from print than before, where the plan allows 2. It was the fourth draw judged on those drafts. This study replays it once on other drafts and changes nothing else. Keep it offline, keep production defaults and the `color_power_v2` forecasts fixed and leave the seven reserved expansions closed.

1. **Freeze everything.** The weights are read from the saved results of the last study and are not fitted again. The bank, the kept paragraphs, the table of roles, the census, the printed reference and the criteria stay as they are.
2. **New drafts.** Seeds 561–600. No audit in this repository has generated them. The epic names seeds 521–560 for evaluation drafts. This study leaves them on purpose, because four draws were designed with their results in view.
3. **Replay on identical drafts.** The same three variants as the last study: the merged bank variant, the draw with one weight per effect and the draw with a weight per timing and effect. Set mechanics are assigned as before. Bodies are redrawn from the fixed price of the new text with the same draw for each position. Report unsupported slots and body fallbacks.
4. **Measure with the census.** Matched slots against printed creatures of 2024 to June 2025, creatures per 100 with 90% intervals from reweighting sets and seeds, and paired changes on the same seeds. Add repeated rules text within a set and the change in power plus toughness on the rewritten creatures.
5. **Decide.** Apply the criteria of the last study to the new drafts alone. The draw is confirmed if tapping an opposing creature, damage to a player and abilities for a cost all move closer to print with paired intervals that exclude zero, granting a keyword does not move away from print, no other common kind moves away from print by more than two creatures per 100 with an interval that excludes zero, repeated text does not rise, every set validates and every paragraph reads back. Otherwise it is not confirmed, and the report names the criterion that failed.
6. **Report both sets of drafts side by side.** For every kind that the criteria judge, give the rate and the distance moved on seeds 521–560 and on seeds 561–600. A criterion that holds on one set and fails on the other counts as not confirmed.

The printed reference is the one the last four studies used, so the test is still not blind to print. It is blind to the drafts: nothing was run on seeds 561–600 before this plan was committed. The code is checked on seeds 521–522, which are already known.

The last result leaves this one open. The boost was 1.99 further from print on one set of 40 drafts, and its paired interval is about one creature per 100 wide on each side. A result on either side of 2 is likely.

## Decision

**Yes. On 40 drafts that no study had used, the paired draw passes every criterion again, and with room. The temporary boost ends 0.2 further from print than before the draw, where it was 1.99 further on the first drafts and the plan allows 2. No common kind moves more than 0.5 away. The narrow margin of the last study was mostly the draw of those drafts. Use the paired draw as the baseline of the next offline studies.**

The weights are those the last study saved. The new drafts give 3,409 slots matched to the same 683 printed creatures of 2024 to June 2025. The draw writes 2,199 paragraphs on 1,897 creatures. Rates are creatures per 100. "Before" is the merged bank variant, "weighted" is the draw with one weight per effect and "paired" is the draw with a weight per timing and effect.

1. **The three targets move closer again.** Tapping an opposing creature goes from 13.6 to 2.8 against 2.5 in print (change −10.8, 90% interval −11.7 to −10.0). Damage to a player goes from 13.3 to 4.5 against 6.8 (−8.7, −9.8 to −7.7). Abilities for a cost go from 29.4 to 23.0 against 22.2 (−6.4, −7.6 to −5.2).
2. **Granting a keyword stays closer.** It is at 11.5 against 10.8 in print (gap +0.6, −1.6 to +2.8), where it was 5.6 before.
3. **The boost is well inside the allowance.** It is at 10.7 against 8.9 (gap +1.9, −0.0 to +3.8), 0.2 further from print than before. On the first drafts it was at 11.5 against 8.5.
4. **Nothing moves away by more than 0.5.** The largest move is the trigger on attacking, 0.5 further from print. On the first drafts it was 1.7.
5. **The rest holds.** Repeated rules text goes from 6.7 before to 5.2 (−1.6, −2.1 to −1.1). The rewritten creatures start with 5.41 power plus toughness before and after (−0.00, −0.07 to +0.06). All 40 sets validate, no text is unread and 28 bodies fall back in each variant.
6. **Damage to a player now ends below print.** The gap is −2.3 (−3.6 to −1.2). On the first drafts it was −1.6 (−3.3 to −0.4).
7. **The two weighted draws are level on the new drafts.** The draw with one weight per effect, which failed on the first drafts, also has no kind more than 0.5 away here. The gaps of tapping, damage, keyword grants and the boost add to 5.0 for the paired draw, 4.9 for the weighted draw and 24.4 before.

![Printed and generated creatures per 100 on the new drafts for the kinds that changed](distributions/pair-weights-confirmation-kinds.png)

## Both sets of drafts

"Away" is how much further from print the paired draw ends than the bank variant. Negative is closer. "First" is seeds 521–560 and "new" is seeds 561–600. The printed rate differs a little between the two sets because each set of drafts fills the matched slots in its own proportions.

| Kind | Printed, first | Before, first | Paired, first | Away, first | Printed, new | Before, new | Paired, new | Away, new |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Tap enemy | 2.6 | 13.3 | 2.9 | −10.4 | 2.5 | 13.6 | 2.8 | −10.8 |
| Damage player | 6.8 | 12.9 | 5.2 | −4.4 | 6.8 | 13.3 | 4.5 | −4.2 |
| Ability for a cost | 21.7 | 30.9 | 25.8 | −5.0 | 22.2 | 29.4 | 23.0 | −6.4 |
| Gain keyword | 10.7 | 5.5 | 12.3 | −3.5 | 10.8 | 5.6 | 11.5 | −4.6 |
| Pump itself | 8.5 | 7.6 | 11.5 | +2.0 | 8.9 | 7.3 | 10.7 | +0.2 |
| Keyword for a cost | 1.2 | 2.8 | 4.4 | +1.7 | 1.3 | 3.0 | 4.1 | +1.1 |
| Boost for a cost | 1.1 | 3.0 | 4.5 | +1.5 | 1.1 | 3.0 | 3.6 | +0.6 |
| Static rule | 14.4 | 8.7 | 14.9 | −5.3 | 14.4 | 7.3 | 15.1 | −6.5 |
| Trigger on attacking | 11.8 | 8.7 | 7.0 | +1.7 | 11.9 | 7.6 | 7.1 | +0.5 |
| Trigger on dying | 4.2 | 6.8 | 4.9 | −1.9 | 4.1 | 7.7 | 5.9 | −1.8 |

The boost and the abilities for a cost came out high on the first drafts: 11.5 and 25.8, against 10.7 and 23.0 on the new ones. The gains on the targets are the same size on both sets.

A keyword for a cost and a boost for a cost are under 5 creatures per 100 in every column, so the rule does not judge them. They are shown because the last two studies turned on them.

![Distance moved away from print on both sets of drafts for the kinds the allowance applies to](distributions/pair-weights-confirmation-away.png)

## The new drafts

A gap is the variant minus print. Both changes are on the same seeds.

| Kind | Printed | Before | Weighted | Paired | Gap of the paired draw | Change from before | Change from the weighted draw |
|---|---:|---:|---:|---:|---:|---:|---:|
| Tap enemy | 2.5 | 13.6 | 2.7 | 2.8 | +0.2 (−0.5 to +1.0) | −10.8 (−11.7 to −10.0) | +0.1 (−0.2 to +0.3) |
| Damage player | 6.8 | 13.3 | 4.8 | 4.5 | −2.3 (−3.6 to −1.2) | −8.7 (−9.8 to −7.7) | −0.3 (−0.4 to −0.1) |
| Ability for a cost | 22.2 | 29.4 | 23.0 | 23.0 | +0.8 (−2.9 to +4.0) | −6.4 (−7.6 to −5.2) | +0.0 (+0.0 to +0.0) |
| Gain keyword | 10.8 | 5.6 | 11.9 | 11.5 | +0.6 (−1.6 to +2.8) | +5.9 (+4.9 to +6.8) | −0.4 (−0.8 to +0.0) |
| Pump itself | 8.9 | 7.3 | 10.5 | 10.7 | +1.9 (−0.0 to +3.8) | +3.5 (+2.4 to +4.5) | +0.2 (−0.4 to +0.8) |
| Keyword for a cost | 1.3 | 3.0 | 4.7 | 4.1 | +2.8 (+2.0 to +3.5) | +1.1 (+0.4 to +1.7) | −0.6 (−0.9 to −0.3) |
| Boost for a cost | 1.1 | 3.0 | 2.9 | 3.6 | +2.5 (+1.9 to +3.2) | +0.6 (+0.0 to +1.2) | +0.7 (+0.3 to +1.0) |
| Static rule | 14.4 | 7.3 | 15.1 | 15.1 | +0.6 (−1.2 to +2.4) | +7.8 (+6.7 to +8.8) | +0.0 (+0.0 to +0.0) |
| Trigger on attacking | 11.9 | 7.6 | 7.1 | 7.1 | −4.8 (−6.5 to −2.9) | −0.5 (−1.3 to +0.3) | +0.0 (+0.0 to +0.0) |
| Trigger on dying | 4.1 | 7.7 | 5.9 | 5.9 | +1.8 (−0.6 to +3.5) | −1.8 (−2.5 to −1.1) | +0.0 (+0.0 to +0.0) |

The step from one weight per effect to a weight per timing and effect does the same on both sets. A keyword for a cost falls by 0.6 and a boost for a cost rises by 0.7, where the first drafts had −0.7 and +0.9. The paired draw repeats a little more text than the weighted draw, 5.2 against 4.8 (+0.4, +0.2 to +0.7). On the first drafts the two were equal.

## What is still far from print

Some of the largest gaps left on the new drafts, with the paired draw. Weights fitted on earlier print close none of them.

| Kind | Printed | Paired | Gap |
|---|---:|---:|---:|
| Two or more abilities | 36.9 | 23.3 | −13.6 (−22.6 to −5.3) |
| Grow others | 6.8 | 0.6 | −6.2 (−7.8 to −4.7) |
| Make creature | 6.8 | 12.2 | +5.4 (+3.4 to +7.3) |
| Trigger at a step of each turn | 5.1 | 0.0 | −5.1 (−8.2 to −2.8) |
| Trigger on attacking | 11.9 | 7.1 | −4.8 (−6.5 to −2.9) |
| Look at cards | 5.5 | 1.0 | −4.5 (−6.4 to −3.1) |
| Grow itself | 9.5 | 13.5 | +4.0 (+0.7 to +6.7) |
| Keyword for a cost | 1.3 | 4.1 | +2.8 (+2.0 to +3.5) |
| Boost for a cost | 1.1 | 3.6 | +2.5 (+1.9 to +3.2) |

## Examples

Creatures of seed 561 that the paired weights changed, with their starting bodies.

| Cost | Before | Weighted | Paired |
|---|---|---|---|
| {3} | Trample. {3}: This creature gets +1/+0 until end of turn. (2/2) | Trample. When this creature dies, mill four cards. (2/2) | Trample. When this creature dies, exile target card from an opponent's graveyard. (2/2) |
| {1}{R} | {1}{R}, {T}: This creature deals 1 damage to each opponent. (1/2) | At the beginning of combat on your turn, another target creature you control gets +1/+0 until end of turn. (1/2) | Whenever this creature attacks, it gets +2/+0 until end of turn. (3/1) |
| {1}{W} | Lifelink. When this creature enters, tap target creature an opponent controls. (2/3) | Lifelink. When this creature enters, target creature you control gains indestructible until end of turn. (1/2) | Lifelink. When this creature enters, target creature gets +2/+0 and gains first strike until end of turn. (1/2) |
| {2}{U} | When this creature enters, tap target creature an opponent controls and put a stun counter on it. (2/3) | When this creature enters, put up to one target instant or sorcery card from your graveyard on top of your library. (3/1) | When this creature enters, tap target creature an opponent controls. (2/3) |
| {2}{B} | When this creature enters, each opponent loses 1 life. (2/2) | When this creature enters, creatures your opponents control get -1/-1 until end of turn. (2/2) | When this creature enters, each opponent discards a card. (3/1) |

## Recommendation

1. **Use the paired draw as the baseline of the next offline studies.** It passes the planned rule on two sets of 40 drafts, the second one unseen. Whether it becomes a production default is a separate decision. This replay measures frequency and validation and not play.
2. **Go to the count of abilities next.** Two or more abilities are on 23 creatures per 100 against 37 in print, the largest gap left. The count pilot only edits creatures without a listed effect.
3. **Then widen what can be written.** Triggers at a step of each turn, triggers on attacking, looking at cards and growing other creatures are all 4 to 6 per 100 under print, and no weight can raise what no kept paragraph writes.
4. **Judge later draws on more than one set of drafts.** The same draw ended 1.99 and 0.24 from the line on two sets of 40. A margin under one creature per 100 on a single set does not decide anything.

## Deviations from the plan

- The code was checked on seeds 521–522 before the run, as planned. Nothing else was run on seeds 561–600 before the full run, and the full run was made once before this report and once more to check that it reproduces.
- The audit of the last study was split so that this one reuses its measurement. Its results were rebuilt after the split and are identical.
- Finding 7 applies the allowance to the draw with one weight per effect. The plan asked for that draw in the replay and not for a verdict on it.

## Limits

- The test is blind to the drafts and not to print. The printed rates of 2024 to June 2025 were known from the last four studies.
- One confirmation is one more set of 40 drafts. It shows the first result was not an accident of those drafts. It does not show how the draw does against print after June 2025.
- The weights aim at print of 2016 to 2023. Abilities for a cost that boost or grant a keyword stay two to three per 100 above print of the test period.
- The replay measures frequency and validation. It does not test play balance.

## Reproduction

The figures and tests read the committed results. Rebuilding the results requires the external [pinned atlas catalogue](budget_audit.md#data-sources-and-evaluation-split).

```bash
python -m scripts.pair_weights_confirmation_figures
python -m scripts.frozen_prices
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m scripts.audit_pair_weights_confirmation --catalog /path/to/atlas/input/tagged.json --out data/pair_weights_confirmation_v1.json --workers 4
python -m pytest -q tests/test_pair_weights_confirmation.py tests/test_pair_weights.py
```
