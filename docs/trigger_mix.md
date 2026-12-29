# Does drawing the mix of triggers from print remove the surplus of abilities for a cost?

## Plan

Follow-up to the [redraw of the generator's own triggers](default_effects.md). That redraw repaired tapping and keyword grants and failed one criterion: the temporary boost rose to 13.1 per 100 against 8.5 in print, because generated creatures have an ability for a cost on 30.9 of 100 slots against 21.7. The redraw kept every trigger and changed only what it did. This study draws the triggers themselves from print. Keep it offline, keep production defaults and the `color_power_v2` forecasts fixed and leave the seven reserved expansions closed.

A first look at six drafts (seeds 521–526, all slots, not matched to print) places the surplus. Creatures without a listed effect are 56 of 100 generated creatures and carry an ability for a cost on 18.4 of 100, where printed creatures without a listed effect in 2016 to 2023 carry one on 11.8. Creatures with a listed effect carry 11.8 against 10.9. Static rules are at 9.3 against 13.2. So the surplus sits on the creatures this study may rewrite.

1. **Name the role of each paragraph.** Beside the entry trigger, a paragraph is a static rule, an ability for a cost, a trigger on attacking, a trigger on dying or a trigger on another event. The form of the paragraph tells a static rule and an ability for a cost. A trigger takes the timing the package reader finds. A trigger with several timings, with any other timing or with none has no role.
2. **Tabulate what print puts on a creature.** Use creatures of 2016 to 2023 without a listed effect, as the paragraph bank does. For each count of paragraphs and presence of an entry trigger, record the roles of the other paragraphs in printed order. A creature with a paragraph without a role is left out and counted.
3. **Draw the roles, then the paragraphs.** The count pilot's choice of how many paragraphs and whether one is an entry trigger stays. For a creature without a listed effect, draw the roles of its other paragraphs from the printed table for that choice, weighted to its colour with the pooled table as backoff. Draw each paragraph, and the entry trigger, with the rules of the redraw: payable, no keyword the creature has, near the printed mana value, in the creature's colours, then the effect in the printed mix for that role. Static rules are drawn the same way. Do not write one paragraph twice on a card. If a role has no paragraph that fits, keep the redraw's text for that creature and count it.
4. **Replay on identical drafts.** Seeds 521–560. Three variants on the same drafts: the merged bank variant, the redraw of the last study and the new draw. Set mechanics are assigned as before. Bodies are redrawn from the fixed price of the new text with the same draw for each position. Report unsupported slots and body fallbacks.
5. **Measure with the census.** Matched slots against printed creatures of 2024 to June 2025, creatures per 100 with 90% intervals from reweighting sets and seeds, and paired changes on the same seeds. Add repeated rules text within a set and the change in power plus toughness on the rewritten creatures.
6. **Decide.** Compare the new draw with the merged bank variant under the criteria of the last study and one more. Call it useful if tapping an opposing creature, damage to a player and abilities for a cost all move closer to print with paired intervals that exclude zero, granting a keyword does not move away from print, no other common kind moves away from print by more than two creatures per 100 with an interval that excludes zero, repeated text does not rise, every set validates and every paragraph reads back. Otherwise name the criterion that failed. Report the change from the redraw to the new draw beside it. Deliver code, tests, saved results and graphs.

The printed rates of 2024 to June 2025 are known from the census and the last study, so the test is not blind. The table of step 2 and the paragraphs of step 3 use print before 2024 only.

## Decision

**By the plan's rule, no: the same criterion fails as in the last study. Drawing the roles from print halves the surplus of abilities for a cost and brings static rules, death triggers, tapping and keyword grants to their printed rates, but the temporary boost ends 5.6 above print. The last study blamed the number of abilities for a cost. That number explains less than one creature per 100. The draw writes a boost where it cannot write what print has, and print dropped the boost for a cost after 2023. Change how the effect is drawn before adopting either study.**

The draw writes 2,236 paragraphs on 1,900 of 3,915 generated creatures in 40 drafts. Rates are creatures per 100 on the 3,453 slots matched to 683 printed creatures of 2024 to June 2025. "Before" is the merged bank variant, "redraw" is the last study and "drawn" is this one.

1. **Abilities for a cost fall and stay above print.** They go from 30.9 to 25.8 against 21.7 in print. The gap moves from +9.2 to +4.1 (90% interval +0.2 to +7.3).
2. **Static rules and death triggers reach print.** Static rules rise from 8.7 to 14.9 against 14.4. Death triggers fall from 6.8 to 4.9 against 4.2.
3. **Tapping and keyword grants stay repaired.** Tapping an opposing creature is at 2.8 against 2.6 and granting a keyword at 10.9 against 10.7. Damage to a player is at 4.3 against 6.8, as after the redraw.
4. **The temporary boost fails the plan again.** It goes from 7.6 to 14.1 against 8.5. The gap moves from −1.0 to +5.6 (+3.6 to +7.5), 4.6 further from print where the plan allows 2. The redraw alone had 13.1.
5. **Attack triggers move away, within what the plan allows.** They fall from 8.7 to 7.0 against 11.8, 1.7 further from print. Print of 2016 to 2023 had them on 6.8 of 100 creatures.
6. **The draw reproduces earlier print, and print has moved.** On printed creatures without a listed effect, abilities for a cost were 28% of the paragraphs beside the entry trigger in 2016 to 2023 and are 18% in the test period. Triggers the table cannot name went from 9% to 16%.
7. **Repeated rules text and bodies hold.** Repeats go from 6.5 to 5.1 per 100 rules texts within a set (−1.4, −1.9 to −0.9). The rewritten creatures start with 5.29 power plus toughness before and 5.25 after. All 40 sets validate, no text is unread and 31 bodies fall back in each variant.

![Printed and generated creatures per 100 for the kinds that changed, before and after roles and paragraphs are drawn from print](distributions/trigger-mix-kinds.png)

## What print puts beside the entry trigger

The table uses 1,839 printed creatures of 2016 to 2023 without a listed effect. 95 are left out because one of their paragraphs has no role. The count pilot's three choices that leave a paragraph beside the entry trigger each get their own mix.

| Choice | Printed creatures | Static rule | For a cost | On attacking | On dying | On another event |
|---|---:|---:|---:|---:|---:|---:|
| One paragraph | 890 | 34% | 32% | 14% | 4% | 17% |
| Two or more paragraphs | 130 | 47% | 32% | 5% | 2% | 14% |
| Entry trigger and more | 61 | 43% | 23% | 15% | 7% | 13% |

Shares of the paragraphs beside the entry trigger, on the 1,881 creatures the draw changed and in print:

| Role | Printed 2016–23 | Printed 2024–25 | Before | Drawn |
|---|---:|---:|---:|---:|
| Static rule | 34% | 27% | 19% | 36% |
| For a cost | 28% | 18% | 41% | 31% |
| On attacking | 10% | 16% | 14% | 11% |
| On dying | 4% | 2% | 8% | 4% |
| On another event | 15% | 21% | 15% | 17% |
| Any other trigger | 9% | 16% | 2% | 1% |

Before the draw, 41% of those paragraphs were abilities for a cost. The draw brings that to the 2016 to 2023 share. Print of the test period has moved on: fewer costs and static rules, more triggers. Many of the triggers without a role are at a step of the turn. Such a trigger is on 4.8 of 100 printed creatures in the test period and on 1.7 in 2016 to 2023. The draw cannot write them.

![Share of the paragraphs beside the entry trigger by role, in print of 2016 to 2023, in print of the test period, before and after the draw](distributions/trigger-mix-roles.png)

## The replay

The count pilot's choices are the same in all three variants. A gap is the variant minus print. The change is drawn minus before on the same seeds.

| Kind | Printed | Before | Redraw | Drawn | Gap of the draw | Change from before |
|---|---:|---:|---:|---:|---:|---:|
| Ability for a cost | 21.7 | 30.9 | 30.9 | 25.8 | +4.1 (+0.2 to +7.3) | −5.0 (−6.1 to −3.9) |
| Static rule | 14.4 | 8.7 | 8.7 | 14.9 | +0.4 (−1.3 to +2.2) | +6.1 (+5.0 to +7.3) |
| Trigger on attacking | 11.8 | 8.7 | 8.7 | 7.0 | −4.8 (−6.7 to −2.7) | −1.7 (−2.6 to −0.9) |
| Trigger on dying | 4.2 | 6.8 | 6.8 | 4.9 | +0.7 (−1.6 to +2.3) | −1.9 (−2.5 to −1.3) |
| Trigger on another event | 21.0 | 22.1 | 22.1 | 22.8 | +1.9 (−0.7 to +4.8) | +0.8 (−0.2 to +1.8) |
| Trigger at a step of the turn | 5.1 | 0.0 | 0.0 | 0.0 | −5.1 (−7.9 to −2.9) | +0.0 (+0.0 to +0.0) |
| Tap enemy | 2.6 | 13.3 | 3.4 | 2.8 | +0.2 (−0.5 to +1.0) | −10.5 (−11.4 to −9.6) |
| Damage player | 6.8 | 12.9 | 4.0 | 4.3 | −2.6 (−4.1 to −1.4) | −8.6 (−9.5 to −7.7) |
| Gain keyword | 10.7 | 5.5 | 9.7 | 10.9 | +0.2 (−1.9 to +2.3) | +5.4 (+4.5 to +6.4) |
| Pump itself | 8.5 | 7.6 | 13.1 | 14.1 | +5.6 (+3.6 to +7.5) | +6.5 (+5.5 to +7.7) |
| Mill | 2.6 | 1.0 | 4.3 | 3.4 | +0.8 (−0.1 to +1.7) | +2.3 (+1.8 to +2.9) |
| Pump one | 3.8 | 4.6 | 2.4 | 2.0 | −1.8 (−3.1 to −0.5) | −2.6 (−3.1 to −2.0) |
| Untap | 1.7 | 2.2 | 3.4 | 2.6 | +0.9 (−0.2 to +1.8) | +0.4 (−0.2 to +1.1) |
| Return card | 2.6 | 0.5 | 2.4 | 2.2 | −0.3 (−1.1 to +0.3) | +1.8 (+1.4 to +2.2) |

The gaps of the five roles add to 11.9 after the draw against 21.6 before. The gaps of tapping, damage, keyword grants and the boost add to 8.6 against 22.9 before and 9.2 after the redraw. Mill and untap, which the redraw pushed above print, come back within their intervals.

Every draw found a paragraph. Of 2,236 draws, 42 found none printed within one mana value of the slot and 83 found none in the creature's colours. 24 creatures have defender and were given no attack trigger.

## Why the boost still overshoots

The columns for print count all printed creatures of each period, not matched to generated slots.

| How the boost arrives | Printed 2016–23 | Printed 2024–25 | Before | Redraw | Drawn |
|---|---:|---:|---:|---:|---:|
| For a cost | 3.2 | 1.1 | 3.0 | 5.9 | 5.0 |
| Static rule | 3.4 | 3.4 | 2.1 | 2.1 | 4.1 |
| On another event | 2.0 | 2.0 | 1.7 | 3.1 | 4.1 |
| On attacking | 1.3 | 1.8 | 0.9 | 2.3 | 1.4 |
| Any | 10.2 | 8.3 | 7.6 | 13.1 | 14.1 |

1. **The number of costs was a small part.** The last study put the surplus down to abilities for a cost on 30.9 of 100 creatures. With that number at 25.8, the boost for a cost falls from 5.9 to 5.0 and the static rules and events the draw adds bring boosts of their own.
2. **The draw writes a boost where it cannot write what print has.** It draws the effect in the printed mix, but only among effects that a paragraph fitting the slot can write. The share of the effects it cannot write goes to those it can, and a boost is usually among those. Of printed abilities for a cost 23% boost the creature, and 37% of the kept ones do. For triggers on another event the shares are 29% and 35%, and the kept paragraphs cover 65% of the printed mix.
3. **Print dropped the boost for a cost.** It was on 3.2 of 100 creatures in 2016 to 2023 and is on 1.1 in the test period. A keyword for a cost went from 3.5 to 1.1. Paragraphs from before 2024 cannot show that.

The second cause is the one a draw can remove. A draw that reproduced earlier print would put the boost near 10.2, about 1.7 above the test period, which the plan's rule allows.

Granting a keyword matches print in total and not in delivery, as in the last study: 4.1 for a cost against 1.2 and 1.1 on attacking against 3.5.

## Examples

Creatures of seed 521 that the draw changed, with their starting bodies.

| Cost | Before | Redraw | Drawn |
|---|---|---|---|
| {1}{R} | When this creature dies, this creature deals 1 damage to each opponent. (3/2) | When this creature dies, it deals damage equal to its power to any target. (1/1) | As long as you control an artifact, this creature gets +1/+0 and has haste. (2/2) |
| {1}{B} | Flash. {1}{B}, {T}: Each opponent loses 1 life. (2/3) | Flash. {1}{B}: This creature gets +1/+1 until end of turn. (2/2) | Flash. During your turn, this creature has lifelink. (2/3) |
| {2}{U} | Flying. Whenever this creature attacks, tap target creature an opponent controls and put a stun counter on it. (2/2) | Flying. Whenever this creature attacks, it gets +0/+2 until end of turn. (2/2) | Flying. {2}: This creature gets +1/-1 until end of turn. (2/2) |
| {1}{R} | {1}{R}, {T}: This creature deals 1 damage to each opponent. (2/1) | {2}, {T}: Target creature with power 2 or less can't be blocked this turn. (2/1) | Whenever an artifact you control enters, this creature deals 1 damage to each opponent. (2/1) |
| {5}{W} | During your turn, this creature gets +2/+0. (3/6) | The same. (3/6) | Whenever this creature attacks, target attacking creature without flying gains flying until end of turn. (3/6) |
| {3}{U} | Flying. This creature can't be blocked. (2/2) | The same. (2/2) | Flying. {2}{U}: Untap this creature. (2/2) |

The last two rows show a limit. The draw replaces a paragraph that was already drawn from print, and nothing ties the new one to the creature's keywords or to its other rules.

## Recommendation

1. **Do not adopt the draw or the redraw yet.** Both fail the same criterion, and the boost would be on 14 of 100 creatures against 8.5 in print.
2. **Keep the draw of roles.** It brings static rules, death triggers and half of the surplus of costs to print without harm to repeated text or bodies. The next study should start from it.
3. **Stop the unwritten effects from turning into boosts.** Draw the effect from the whole printed mix. Where no kept paragraph can write it, give its share to effects that are below their printed rate across all roles instead of to every writable effect in proportion. Rerun under the same criteria.
4. **Widen what can be written.** Triggers at a step of the turn are on 5.1 of 100 printed creatures and cannot be drawn. Triggers on another event have 34 kept paragraphs and death triggers have 6.
5. **Judge a draw from earlier print against earlier print as well.** Attack triggers rose from 6.8 to 11.6 per 100 and the boost for a cost fell from 3.2 to 1.1 between 2016 to 2023 and the test period. A method that reproduces earlier print cannot close those gaps. A later study can test whether the newest four years forecast the next two better than eight do.

## Deviations from the plan

- The generator forbids an attack trigger on a creature with defender. The first full replay stopped on that rule in one set, before any rate was computed. The draw now leaves out roles the generator forbids beside one of the creature's keywords. 24 creatures are affected.
- Four drafts were replayed as a smoke test before the full replay. Their rates were printed and showed the boost above the redraw.
- A role's tag is kept only where the generator's reader finds it in the new text, as in the last study. 195 tags were dropped. The tag for another event names another creature entering, and 22 of the 34 kept event triggers fire on something else.
- Added after the replay, to explain the failed criterion: the rates of each kind among all printed creatures of 2016 to 2023 and of the test period, the role shares in both periods, and the share of boosts and keyword grants among kept paragraphs.
- The redraw's code now takes the timings it may write and the paragraphs a card already has. The last study's results are reproduced: the bank and redraw columns here equal its saved rates and intervals.

## Limits

- The test is not blind. The printed rates of 2024 to June 2025 were known from the census and the last study.
- A drawn paragraph is a printed sentence from 2016 to 2023 moved to a new card. Nothing ties it to the creature's keywords, body or other paragraphs beyond colour, mana value and keywords it already has.
- The roles of a creature with two paragraphs are drawn together. Their effects are drawn one by one.
- The draw rewrites paragraphs the paragraph bank had already drawn from print. Part of the change from before is one printed sentence replaced by another.
- Creatures with a listed effect are not touched. In the six drafts of the first look they carry an ability for a cost on 11.8 of 100 generated creatures, against 10.9 in print of 2016 to 2023.
- The printed table for two or more paragraphs rests on 130 creatures and the one with an entry trigger on 61.
- The replay measures frequency and validation. It does not test play balance.

## Reproduction

The figures and tests read the committed results. Rebuilding the results requires the external [pinned atlas catalogue](budget_audit.md#data-sources-and-evaluation-split).

```bash
python -m scripts.trigger_mix_figures
python -m scripts.frozen_prices
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m scripts.audit_trigger_mix --catalog /path/to/atlas/input/tagged.json --out data/trigger_mix_v1.json --workers 4
python -m pytest -q tests/test_trigger_mix.py tests/test_own_triggers.py
```
