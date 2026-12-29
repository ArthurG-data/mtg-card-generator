# Do the generator's own triggers drawn from print repair tapping and damage?

## Plan

Follow-up to the [paragraph bank](paragraph_bank.md). The bank replaced the paragraphs the count pilot adds. It left the paragraphs the generator writes itself. When a creature has a trigger and none of the generator's listed effects, the generator writes one fixed effect for its colour: white taps a creature, blue taps and stuns it, black drains life, red deals damage to each opponent, green boosts a creature and colourless untaps an artifact. A first count on the bank variant finds one of these six lines on 31 of 100 creatures. The census has tapping an opposing creature at 13.3 per 100 against 2.6 in print and damage to a player at 12.9 against 6.8. This study draws those paragraphs from print as well. Keep it offline, keep production defaults and the `color_power_v2` forecasts fixed and leave the seven reserved expansions closed.

1. **Find the generator's own paragraphs.** On creatures without a listed effect, these are the entry trigger and the kept triggers on attacking, on dying, on another creature entering and for a cost. Report how many there are by trigger and how many carry one of the six fixed effects.
2. **Extend the bank to those triggers.** Collect paragraphs from the same creatures of 2016 to 2023 with the same rules as the paragraph bank, and add entry triggers, which the bank left out. Every entry trigger has the same lead, so add two rules: no word of a set mechanic, such as explore, proliferate, the monarch or "kicked", and no reference to the creature's own counters. Record the mana value of the creature each paragraph was printed on. Group them by the trigger they can replace: entering, attacking, dying, another event and a cost.
3. **Draw in the printed mix, near the printed mana value.** Keep the trigger and replace what it does. Use paragraphs the creature's colours can pay that grant no keyword it already has. Where some were printed on a creature within one mana value of the slot, use only those. Where some of those were printed in one of the creature's colours, use only those. Then draw what the paragraph does from the printed mix for that trigger and colour, backing off to all colours, and a paragraph that does it. If no paragraph fits a trigger, keep the generator's line and count it.
4. **Replay on identical drafts.** Seeds 521–560. Compare the merged bank variant with the same variant after its own triggers are redrawn. The count pilot's choices and the bank's fill paragraphs stay as they are. Set mechanics are assigned as before. Bodies are redrawn from the fixed price of the new text with the same draw for each position. Report unsupported slots and body fallbacks.
5. **Measure with the census.** Matched slots against printed creatures of 2024 to June 2025, creatures per 100 with 90% intervals from reweighting sets and seeds, and the paired change on the same seeds. Add repeated rules text within a set and the change in power plus toughness on the rewritten creatures.
6. **Decide.** Call the redraw useful if tapping an opposing creature and damage to a player both move closer to print with paired intervals that exclude zero, granting a keyword does not move away from print, no other common kind moves away from print by more than two creatures per 100 with an interval that excludes zero, repeated text does not rise, every set validates and every paragraph reads back. Otherwise name the criterion that failed. Deliver code, tests, saved results and graphs.

The printed rates of 2024 to June 2025 are known from the census, so the test is not blind. The rules of steps 1 to 3 use print before 2024 only.

## Decision

**By the plan's rule, no: one criterion failed. Redrawing the generator's own triggers from print brings tapping an opposing creature to its printed rate, brings granting a keyword to its printed rate and moves damage to a player closer, but it pushes the temporary boost 4.5 above print. The cause is how many abilities for a cost the generator hands out, not what the redraw writes in them. Bring the choice of trigger to the printed mix first, then test the redraw again.**

The redraw replaces 1,141 paragraphs on 1,073 of 3,915 generated creatures in 40 drafts. Rates are creatures per 100 on the 3,453 slots matched to 683 printed creatures of 2024 to June 2025.

1. **Every one of the generator's own triggers carried a fixed effect.** Creatures without a listed effect have 1,141 trigger paragraphs, 29 per 100 creatures, and all 1,141 hold one of the six colour defaults. 465 are entry triggers, 304 are abilities for a cost, 149 trigger on attacking, 128 on dying and 95 on another creature entering.
2. **Tapping an opposing creature is repaired.** It falls from 13.3 to 3.4 against 2.6 in print. The gap moves from +10.7 to +0.8 (90% interval +0.1 to +1.6).
3. **Granting a keyword reaches the printed rate.** It rises from 5.5 to 9.7 against 10.7 (gap −1.0, −3.1 to +1.0). The delivery is still off: 4.7 for a cost against 1.2 in print, and 0.9 on attacking against 3.5.
4. **Damage to a player moves closer and ends below print.** It falls from 12.9 to 4.0 against 6.8. The gap moves from +6.1 to −2.9 (−4.4 to −1.6).
5. **The temporary boost moves away, which fails the plan.** It rises from 7.6 to 13.1 against 8.5. The gap moves from −1.0 to +4.5 (+2.7 to +6.3), 3.5 further from print where the plan allows 2. The rise is in abilities for a cost: 5.9 against 1.1 in print.
6. **The four kinds together are much closer.** Their gaps to print add to 9.2 after the redraw against 22.9 before. Effects the generator never wrote appear near their printed rates: returning a card at 2.4 against 2.6, bounce at 1.4 against 1.6 and graveyard hate at 1.7 against 1.5.
7. **Repeated rules text falls again and bodies do not move.** Repeats go from 6.5 to 5.0 per 100 rules texts within a set (−1.5, −1.9 to −1.1). The rewritten creatures start with 5.22 power plus toughness before and after. All 40 sets validate, no text is unread and 31 bodies fall back in each variant.
8. **Death triggers have almost nothing to draw from.** Print before 2024 offers 6 portable paragraphs for them, 3 of them distinct, for 128 draws.

![Printed and generated creatures per 100 for the kinds that changed, with one fixed effect by colour and with own triggers drawn from print](distributions/own-triggers-kinds.png)

## Why the boost overshoots

A generated creature has an ability for a cost on 30.9 of 100 slots, against 21.7 in print. The redraw keeps every trigger and changes only what it does, so that count stays. On printed creatures without a listed effect, 147 of 367 abilities for a cost are a boost of the creature or a keyword grant. Drawing 304 abilities in that mix writes far more of both than print has in total.

| How it arrives | Printed | Before | After | Gap after |
|---|---:|---:|---:|---:|
| Boost, static rule | 3.3 | 2.1 | 2.1 | −1.2 (−2.4 to −0.2) |
| Boost, for a cost | 1.1 | 3.0 | 5.9 | +4.8 (+4.1 to +5.5) |
| Boost, on attacking | 2.0 | 0.9 | 2.3 | +0.3 (−0.6 to +1.2) |
| Boost, on another event | 2.2 | 1.7 | 3.1 | +0.9 (−0.2 to +1.9) |
| Keyword, static rule | 2.3 | 2.3 | 2.3 | −0.0 (−1.2 to +0.8) |
| Keyword, for a cost | 1.2 | 2.8 | 4.7 | +3.4 (+2.6 to +4.1) |
| Keyword, on attacking | 3.5 | 0.2 | 0.9 | −2.6 (−3.8 to −1.5) |
| Keyword, on another event | 2.4 | 0.4 | 0.6 | −1.8 (−2.9 to −1.0) |
| Keyword, on entering | 1.0 | 0.0 | 1.6 | +0.5 (−0.2 to +1.2) |

Outside abilities for a cost, the boost is within one creature per 100 of print on every delivery but the static rule. So the mix is right and the number of costs is wrong. The same holds for granting a keyword: its total matches print only because too many costs make up for too few attack triggers.

## What print offers each trigger

The collection takes paragraphs from the same creatures as the paragraph bank and adds entry triggers. Of 1,716 paragraphs 421 are kept.

| Dropped because | Paragraphs |
|---|---:|
| The clause pattern appears in fewer than two sets | 458 |
| The lead appears in fewer than three sets | 286 |
| Part of it is unread | 183 |
| It names a creature type | 173 |
| It has an ability word | 100 |
| It has a symbol that is not mana or tapping | 36 |
| It uses a word of a set mechanic | 33 |
| It names its own card | 14 |
| It triggers from the hand | 8 |
| It refers to its own counters | 4 |

"Mix covered" is the share of printed paragraphs for that trigger whose effect at least one kept paragraph can write.

| Trigger | Redrawn | Printed | Kept | Distinct | Effects printed | Effects kept | Mix covered |
|---|---:|---:|---:|---:|---:|---:|---:|
| On entering | 465 | 362 | 79 | 44 | 63 | 17 | 53% |
| For a cost | 304 | 367 | 146 | 101 | 56 | 15 | 80% |
| On attacking | 149 | 142 | 25 | 20 | 41 | 10 | 68% |
| On dying | 128 | 52 | 6 | 3 | 23 | 3 | 15% |
| On another event | 95 | 199 | 34 | 25 | 34 | 9 | 65% |

The two most frequent printed entry effects cannot be written. Looking at cards is on 33 printed entry triggers and searching the library on 23, and no kept paragraph does either. Fifteen of the first group explore, which the set mechanic rule drops.

Every one of the 1,141 draws found a paragraph. 41 found none printed within one mana value of the slot and 72 found none in the creature's colours, 33 of those on death triggers.

![Share of the printed mix that can be written and share of printed paragraphs kept, for each of the generator's five triggers](distributions/own-triggers-coverage.png)

## The replay

The triggers, the count pilot's choices and the bank's fill paragraphs are the same in both variants. A gap is the variant minus print. The change is after minus before on the same seeds.

| Effect | Printed | Before | Gap | After | Gap | Change |
|---|---:|---:|---:|---:|---:|---:|
| Tap enemy | 2.6 | 13.3 | +10.7 (+9.8 to +11.7) | 3.4 | +0.8 (+0.1 to +1.6) | −9.9 (−10.6 to −9.2) |
| Damage player | 6.8 | 12.9 | +6.1 (+4.4 to +7.4) | 4.0 | −2.9 (−4.4 to −1.6) | −8.9 (−9.7 to −8.2) |
| Gain keyword | 10.7 | 5.5 | −5.2 (−7.2 to −3.2) | 9.7 | −1.0 (−3.1 to +1.0) | +4.2 (+3.7 to +4.7) |
| Pump itself | 8.5 | 7.6 | −1.0 (−2.7 to +0.8) | 13.1 | +4.5 (+2.7 to +6.3) | +5.5 (+5.0 to +6.1) |
| Mill | 2.6 | 1.0 | −1.6 (−2.3 to −0.7) | 4.3 | +1.8 (+0.9 to +2.7) | +3.3 (+2.9 to +3.8) |
| Pump one | 3.8 | 4.6 | +0.8 (−0.5 to +2.2) | 2.4 | −1.4 (−2.8 to −0.1) | −2.2 (−2.8 to −1.7) |
| Return card | 2.6 | 0.5 | −2.1 (−2.8 to −1.5) | 2.4 | −0.2 (−1.0 to +0.6) | +1.9 (+1.5 to +2.4) |
| Graveyard hate | 1.5 | 0.3 | −1.2 (−2.1 to −0.4) | 1.7 | +0.3 (−0.7 to +1.2) | +1.5 (+1.1 to +1.8) |
| Bounce | 1.6 | 0.1 | −1.5 (−2.1 to −0.9) | 1.4 | −0.2 (−0.9 to +0.4) | +1.3 (+1.0 to +1.6) |
| Untap | 1.7 | 2.2 | +0.4 (−0.6 to +1.3) | 3.4 | +1.7 (+0.6 to +2.6) | +1.2 (+0.9 to +1.7) |
| Damage creature | 2.4 | 2.1 | −0.3 (−1.4 to +0.7) | 3.3 | +0.9 (−0.2 to +1.8) | +1.2 (+0.9 to +1.5) |
| Pump team | 3.6 | 2.8 | −0.8 (−2.2 to +0.3) | 3.8 | +0.2 (−1.2 to +1.4) | +1.0 (+0.8 to +1.3) |

The first four rows are common in print or in a variant, and the plan's rule reads those. The others are rarer and are shown to say where the removed tapping and damage went. Mill and untap end above print. No timing changes, because each trigger is replaced by a paragraph with the same timing.

The shortfall in damage to a player is in event triggers, at 1.6 against 3.5 in print. Print deals it mostly on another event, such as casting a spell or gaining life. Only 95 of the generator's own triggers are of that kind.

## Examples

Rewritten creatures of seed 521, with their starting bodies.

| Cost | One fixed effect by colour | Drawn from print |
|---|---|---|
| {3}{R} | When this creature enters, this creature deals 2 damage to each opponent. (3/4) | When this creature enters, target creature can't block this turn. (3/4) |
| {4}{U} | Flying. When this creature enters, tap target creature an opponent controls and put a stun counter on it. (2/5) | Flying. When this creature enters, return target creature an opponent controls to its owner's hand. (1/4) |
| {2}{W} | Flying, lifelink. When this creature enters, tap target creature an opponent controls. (2/3) | Flying, lifelink. When this creature enters, creatures you control get +1/+1 until end of turn. (1/1) |
| {1}{B} | Flash. {1}{B}, {T}: Each opponent loses 1 life. (2/3) | Flash. {1}{B}: This creature gets +1/+1 until end of turn. (2/2) |
| {3}{G} | When this creature enters, target creature you control gets +2/+2 until end of turn. (4/4) | When this creature enters, mill three cards. (4/4) |
| {1}{R} | When this creature dies, this creature deals 1 damage to each opponent. (3/2) | When this creature dies, it deals damage equal to its power to any target. (1/1) |

The fixed model prices each new paragraph, which is why four of these bodies shrink.

## Recommendation

1. **Do not adopt the redraw yet.** It fails one planned criterion, and the failure would put a boost for a cost on 6 of 100 creatures against 1 in print.
2. **Bring the choice of trigger to the printed mix.** Abilities for a cost are on 30.9 of 100 creatures against 21.7, attack triggers on 8.7 against 11.8 and static rules on 8.7 against 14.4. Draw which trigger a creature without a listed effect gets from print, then rerun this redraw under the same criteria.
3. **Write templates for death triggers.** Six portable paragraphs are too few for 128 slots, and a quarter of the draws leave the creature's colours.
4. **Give entry triggers a way to look at cards and to search.** They are 56 of 362 printed entry triggers and none can be drawn.
5. **Use the same order of rules in the paragraph bank.** Mana value first, then colour, then the effect. Here 72 of 1,141 draws leave the creature's colours. The bank's fills leave it on 269 of 1,095.

## Deviations from the plan

- Two rules were added before the first replay, after reading the kept entry paragraphs: no word of a set mechanic and no reference to the creature's own counters.
- The colour rule was moved before the draw of the effect. The first draw counts had 39% of entry triggers and 63% of death triggers printed in another colour. No rate had been measured at that point.
- A redrawn trigger can fire on another event than its tag names. The generator's validator wants every tag found in the text, so tags no longer found are dropped, as the set mechanic replay does. 61 tags were dropped.
- The plan's first count of 31 lines per 100 creatures matched the six effects anywhere in a text. The replay counts 1,141 own paragraphs, 29 per 100.
- The merged paragraph bank audit now takes the names of the two variants it compares. Its results and figures are unchanged.

## Limits

- The test is not blind. The printed rates of 2024 to June 2025 were known from the census.
- A redrawn paragraph is a printed sentence from 2016 to 2023 moved to a new card.
- The list of set mechanic words is written by hand and is not complete.
- "Within one mana value" is a coarse match of strength. The fixed model prices the paragraph, and a strong effect on a cheap creature leaves a small body.
- The collection is thin for death triggers and for events, so their draws repeat more.
- The replay measures frequency and validation. It does not test play balance.

## Reproduction

The figures and tests read the committed results. Rebuilding the results requires the external [pinned atlas catalogue](budget_audit.md#data-sources-and-evaluation-split).

```bash
python -m scripts.own_triggers_figures
python -m scripts.frozen_prices
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m scripts.audit_own_triggers --catalog /path/to/atlas/input/tagged.json --out data/own_triggers_v1.json --workers 4
python -m pytest -q tests/test_own_triggers.py tests/test_paragraph_bank.py
```
