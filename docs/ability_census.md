# What do printed creatures do most often, and does the generator do it?

## Plan

The kicker studies ([price](kicker_price.md), spell price and cost colour) spent three rounds on a mechanic that 67 creatures carry. This census ranks everything a creature's rules can do by how often print does it, so that work starts with the most common kinds. Kicker is set aside. Keep it offline, keep production defaults and the `color_power_v2` forecasts fixed and leave the seven reserved expansions closed.

1. **Fix the two samples.** Printed: common and uncommon creatures from 2024 to June 2025 in the development catalogue. Generated: common and uncommon creatures in the first drafts of seeds 521–560 under the generator's defaults. Add the `vocabulary` variant of the [set mechanic replay](set_mechanics.md) on the same drafts, as the latest offline experiment.
2. **Read every text the same way.** Use the package reader that the fixed price model uses. Record for each creature: each classic keyword, each named mechanic and ability word, each timing, each effect and each pair of timing and effect. Add blank text, unread text and the number of abilities from the [count study](creature_ability_counts.md).
3. **Compare on matched slots.** Match by colour, mana value and rarity, in cells with at least five printed designs, and weight the printed designs to the generated mix. Report creatures per 100, the gap generated minus printed, and 90% intervals from reweighting whole printed sets and seeds. Report the printed rate of 2020–23 beside it, as a check that a kind is common in more than one period.
4. **Rank by how common a kind is in print.** Call a kind common when at least 5 of 100 printed creatures have it. List the common kinds of each family: keywords, timings, effects and pairs. List kinds the generator makes on at least 5 of 100 creatures that print rarely has.
5. **Count named mechanics and ability words over the whole sample.** For 2010 to June 2025, give creatures, sets and years for each. This shows which ones recur across sets and which belong to one set.
6. **Decide where to start.** Start with the common kind whose gap is largest and whose interval excludes zero. Give the order of the next ones. Say for each whether the generator can write it today, and whether the fixed model prices it. Deliver code, tests, saved results and graphs.

## Decision

**No single named mechanic or ability word is common. The common things are plain ones the generator never writes: static abilities, triggers on other events, granting a keyword and a temporary +N/+N. Start with "gains a keyword", then put the temporary boost at its printed rate, then add the static and each-turn deliveries.**

The printed sample is 735 common and uncommon creatures in nine sets from 2024 to June 2025. The generated sample is 3,915 creatures in 40 drafts. Matching keeps 3,453 generated and 683 printed creatures in 60 cells. Every rate below is creatures per 100 on those matched slots.

1. **Named mechanics are many and each one is rare.** 20.5 of 100 printed creatures carry a named mechanic, spread over 22 of them. The most frequent is disguise at 2.5. Ability words are on 11.4 of 100, spread over 13, with eerie the highest at 1.5. None reaches the 5 per 100 that the plan calls common. Kicker is on 41 creatures in six sets since 2010.
2. **The generator writes too few abilities.** 22.7 of 100 generated creatures have no ability beside keywords, against 1.6 in print (gap +21.1, 90% interval +19.8 to +22.7). 17.4 have two or more abilities against 36.8 (−19.4, −28.1 to −11.5). This is the largest gap, and the [count study](creature_ability_counts.md) already measured it.
3. **It leans on entry triggers and never writes a static ability.** Entry triggers are on 47.4 against 31.5 (+16.0, +11.8 to +20.8). Triggers on another event are on 5.1 against 21.0 (−15.9, −18.2 to −13.2). Static abilities are on 0 against 14.4 (−14.4, −15.8 to −13.0). Triggers at a point of each turn are on 0 against 5.1.
4. **The most common printed effect is one the generator cannot write.** A creature gains a keyword on 10.7 of 100 printed creatures and on none generated (−10.7, −12.6 to −8.8). A temporary +N/+N on itself is fourth at 8.5 and also never generated (−8.5, −10.2 to −7.0). Putting counters on other creatures is at 6.7 against 0.4, and looking at cards at 5.4 against 0.7.
5. **Tapping an opposing creature is the generator's own habit.** It is on 14.0 of 100 generated creatures and 2.6 printed (+11.4, +10.5 to +12.4). Seven pairs of timing and effect pass 5 per 100 generated while print has them at 1 to 3. Five are entry triggers.
6. **Classic keywords are close.** 41.4 generated against 44.4 printed carry one (−3.0, −6.2 to +0.3). Flying is 14.5 against 15.6. Of the three keywords common in print only vigilance has a gap that excludes zero (−2.2).
7. **The latest offline variant repairs the shape and misses the effects.** The `vocabulary` variant brings entry triggers to 29.7 and creatures with no ability to 5.1. It still never grants a keyword, and it writes a temporary boost on 24.5 of 100 creatures against 8.5 in print (+15.9, +14.0 to +17.8).

![Printed and generated creatures per 100 by number of abilities and by the timing of each ability](distributions/ability-census-shape.png)

## Samples

| Sample | Creatures | Groups |
|---|---:|---|
| Printed, 2024 to June 2025 | 735 | 9 sets |
| Printed, 2020 to 2023 | 1,599 | 21 sets |
| Generated, generator defaults | 3,915 | 40 seeds |
| Generated, `vocabulary` variant | 3,915 | 40 seeds |
| Matched slots | 3,453 generated, 683 printed | 60 cells |
| Printed, 2010 to June 2025 | 5,289 | 74 sets |

Both generated samples use the same first drafts of seeds 521–560, so they fill identical slots. The printed rate of 2020–23 uses the same weights by cell as the recent rate. On the matched slots the reader finds 54 effects and 209 pairs of timing and effect in print. The generator's defaults produce 22 effects and 91 pairs.

## How abilities arrive

Each row is creatures per 100 on matched slots. The gap is generated under the defaults minus printed in 2024 to June 2025. A creature with two abilities counts in the row of each.

| | Printed | 2020–23 | Generated | Gap (90% interval) | `vocabulary` |
|---|---:|---:|---:|---:|---:|
| Two or more abilities | 36.8 | 27.1 | 17.4 | −19.4 (−28.1 to −11.5) | 24.4 |
| One ability | 61.6 | 68.9 | 59.9 | −1.7 (−9.7 to +6.8) | 70.4 |
| No ability beside keywords | 1.6 | 4.0 | 22.7 | +21.1 (+19.8 to +22.7) | 5.1 |
| Blank text | 0.2 | 1.0 | 12.9 | +12.7 (+11.6 to +13.9) | 1.4 |
| Triggers on entering | 31.5 | 28.1 | 47.4 | +16.0 (+11.8 to +20.8) | 29.7 |
| Activated ability | 21.7 | 24.1 | 22.3 | +0.6 (−3.4 to +3.7) | 30.9 |
| Triggers on another event | 21.0 | 17.0 | 5.1 | −15.9 (−18.2 to −13.2) | 25.9 |
| Static ability | 14.4 | 15.8 | 0.0 | −14.4 (−15.8 to −13.0) | 8.7 |
| Triggers on attacking | 11.8 | 6.9 | 8.1 | −3.7 (−5.7 to −1.7) | 5.8 |
| Triggers each turn | 5.1 | 1.9 | 0.0 | −5.1 (−7.9 to −2.9) | 0.0 |
| Triggers on dying | 4.2 | 5.9 | 6.2 | +2.0 (−0.4 to +3.7) | 6.5 |
| Any classic keyword | 44.4 | 38.8 | 41.4 | −3.0 (−6.2 to +0.3) | 41.4 |
| Any named mechanic | 20.5 | 14.8 | 0.0 | −20.5 (−29.6 to −12.9) | 13.4 |
| Any ability word | 11.4 | 7.1 | 0.0 | −11.4 (−16.6 to −7.0) | 0.0 |
| Text the reader cannot read | 8.8 | 9.7 | 0.0 | −8.8 (−11.5 to −6.9) | 0.0 |

Blank text is part of the row above it. An ability word names a condition and is counted with its timing as well, so a landfall trigger is also a trigger on another event.

The shipped text generator has five triggers: the creature enters, another creature enters under your control, it attacks, it dies, and an activated cost. It has no static sentence and no trigger at a point of the turn, which is why both rows are zero.

Between the two printed periods, creatures with two or more abilities rose from 27.1 to 36.8, triggers on attacking from 6.9 to 11.8 and triggers each turn from 1.9 to 5.1. Static abilities, entry triggers and activated abilities moved by less than four points.

## What abilities do

Nine effects are on at least 5 of 100 printed creatures. Tapping an opposing creature is added because the generator makes it on 14.

| Effect | Printed | 2020–23 | Generated | Gap (90% interval) | `vocabulary` |
|---|---:|---:|---:|---:|---:|
| Gain keyword | 10.7 | 10.6 | 0.0 | −10.7 (−12.6 to −8.8) | 0.0 |
| Draw | 10.4 | 8.2 | 8.5 | −1.9 (−3.3 to −0.6) | 8.5 |
| Grow itself (counters) | 9.5 | 6.0 | 14.1 | +4.5 (+1.2 to +7.3) | 14.2 |
| Pump itself (temporary or conditional +N/+N) | 8.5 | 10.3 | 0.0 | −8.5 (−10.2 to −7.0) | 24.5 |
| Make creature | 6.9 | 7.1 | 11.5 | +4.6 (+2.6 to +6.6) | 11.4 |
| Damage player | 6.8 | 4.2 | 12.9 | +6.1 (+4.5 to +7.4) | 11.2 |
| Grow others (counters) | 6.7 | 4.8 | 0.4 | −6.3 (−8.0 to −4.8) | 0.2 |
| Gain life | 6.5 | 5.8 | 4.5 | −2.0 (−3.0 to −1.1) | 4.5 |
| Look at cards (not scry or surveil) | 5.4 | 3.4 | 0.7 | −4.6 (−6.5 to −3.4) | 0.7 |
| Tap enemy | 2.6 | 2.9 | 14.0 | +11.4 (+10.5 to +12.4) | 11.8 |

![Printed and generated creatures per 100 for the nine common effects and for tapping an opposing creature](distributions/ability-census-effects.png)

No pair of timing and effect reaches 5 per 100 in print. Print spreads each effect over several timings, and the generator concentrates on a few pairs. The pairs most frequent in print:

| Timing / effect | Printed | 2020–23 | Generated | Gap (90% interval) | `vocabulary` |
|---|---:|---:|---:|---:|---:|
| Activated / make mana | 3.9 | 2.5 | 1.6 | −2.3 (−3.7 to −1.3) | 1.6 |
| Event / damage player | 3.5 | 1.4 | 1.1 | −2.4 (−3.2 to −1.7) | 1.0 |
| Attacks / gain keyword | 3.5 | 1.7 | 0.0 | −3.5 (−4.6 to −2.4) | 0.0 |
| Activated / draw | 3.4 | 2.9 | 1.4 | −2.0 (−3.2 to −1.1) | 2.7 |
| Event / grow itself | 3.3 | 3.0 | 0.6 | −2.7 (−3.7 to −1.8) | 8.0 |
| Static / pump itself | 3.3 | 3.1 | 0.0 | −3.3 (−4.5 to −2.4) | 8.7 |
| Enters / gain life | 3.2 | 2.6 | 3.4 | +0.3 (−0.6 to +1.3) | 1.2 |
| Enters / make creature | 2.9 | 3.3 | 8.7 | +5.7 (+4.4 to +6.9) | 4.2 |
| Enters / draw | 2.9 | 2.1 | 6.2 | +3.3 (+1.9 to +4.7) | 3.5 |
| Enters / look at cards | 2.6 | 1.8 | 0.5 | −2.1 (−2.9 to −1.5) | 0.5 |
| Activated / grow itself | 2.5 | 1.1 | 2.5 | −0.1 (−2.1 to +1.2) | 2.7 |
| Enters / grow others | 2.4 | 1.9 | 0.0 | −2.4 (−3.6 to −1.5) | 0.0 |
| Event / gain keyword | 2.4 | 1.0 | 0.0 | −2.4 (−3.5 to −1.6) | 0.0 |
| Static / gain keyword | 2.3 | 3.4 | 0.0 | −2.3 (−3.4 to −1.5) | 0.0 |
| Event / pump itself | 2.2 | 2.4 | 0.0 | −2.2 (−3.1 to −1.3) | 8.2 |
| Attacks / pump itself | 2.0 | 1.4 | 0.0 | −2.0 (−2.8 to −1.1) | 0.0 |

The pairs the generator makes on at least 5 of 100 creatures while print has them rarely:

| Timing / effect | Printed | Generated | Gap (90% interval) | `vocabulary` |
|---|---:|---:|---:|---:|
| Enters / grow itself | 2.0 | 10.2 | +8.2 (+6.2 to +9.7) | 3.4 |
| Enters / make creature | 2.9 | 8.7 | +5.7 (+4.4 to +6.9) | 4.2 |
| Enters / tap enemy | 1.0 | 7.5 | +6.5 (+5.6 to +7.4) | 5.7 |
| Enters / damage player | 1.0 | 6.6 | +5.6 (+4.8 to +6.4) | 3.9 |
| Enters / draw | 2.9 | 6.2 | +3.3 (+1.9 to +4.7) | 3.5 |
| Activated / damage player | 1.1 | 5.4 | +4.3 (+3.4 to +5.1) | 3.4 |
| Activated / tap enemy | 1.0 | 5.0 | +4.0 (+3.2 to +4.7) | 2.8 |

A printed creature gains a keyword when it attacks (3.5), on another event (2.4), as a static rule (2.3), for a cost (1.2) or on entering (1.0). The boost is a static rule (3.3), or comes on another event (2.2), on attacking (2.0) or for a cost (1.1). Aloe Alchemist, Bark-Knuckle Boxer and Battlesong Berserker gain a keyword. Alacrian Jaguar, Armored Armadillo and Bakersbane Duo get the boost. The static rules carry a condition or a count, as in "as long as you control a token, this creature gets +2/+0 and has trample".

"Look at cards" is the top of the library looked at, exiled to play or manifested. Scry and surveil are separate effects, at 1.0 and 3.9 printed against 2.1 and 1.5 generated.

The `vocabulary` variant fills empty slots with one paragraph template for each timing, taken from the count pilot. The templates for a cost, for another event and for a static rule are all a boost on the creature itself. That is how it reaches 24.5 per 100: 10.9 for a cost, 8.7 static and 8.2 on another event, against 1.1, 3.3 and 2.2 in print.

Three classic keywords are on at least 5 of 100 printed creatures.

| Keyword | Printed | 2020–23 | Generated | Gap (90% interval) |
|---|---:|---:|---:|---:|
| Flying | 15.6 | 14.9 | 14.5 | −1.1 (−3.0 to +0.9) |
| Vigilance | 6.3 | 3.9 | 4.1 | −2.2 (−3.4 to −1.1) |
| Reach | 5.8 | 3.3 | 4.9 | −0.9 (−2.1 to +0.1) |

## Named mechanics and ability words

On the recent printed creatures the reader finds 22 named mechanics and 13 ability words. The most frequent, per 100 matched creatures:

| Named mechanic | Per 100 | | Ability word | Per 100 |
|---|---:|---|---|---:|
| Disguise | 2.5 | | Eerie | 1.5 |
| Plot | 2.5 | | Survival | 1.3 |
| Saddle | 2.4 | | Landfall | 1.3 |
| Start your engines | 2.4 | | Max speed | 1.2 |
| Devoid | 2.1 | | Threshold | 1.2 |
| Exhaust | 2.0 | | Flurry | 1.1 |
| Cycling | 2.0 | | | |
| Offspring | 1.4 | | | |

Over 2010 to June 2025 the 5,289 common and uncommon creatures carry 80 named mechanics and 75 ability words. 97 of the 155 appear in one set and 128 in at most two. Eight appear in five sets or more:

| | Kind | Creatures | Sets | Years | Since 2020 |
|---|---|---:|---:|---|---:|
| Cycling | mechanic | 69 | 13 | 2017–2025 | 49 |
| Landfall | ability word | 49 | 11 | 2010–2025 | 24 |
| Kicker | mechanic | 41 | 6 | 2018–2024 | 31 |
| Protection | mechanic | 21 | 15 | 2010–2024 | 3 |
| Affinity | mechanic | 18 | 13 | 2016–2025 | 16 |
| Exploit | mechanic | 18 | 5 | 2015–2024 | 9 |
| Intimidate | mechanic | 13 | 9 | 2010–2014 | 0 |
| Landwalk | mechanic | 13 | 9 | 2010–2013 | 0 |

The mechanics with the most creatures since 2020 are cycling (49), kicker (31), disguise (27), toxic (25) and landfall (24). Disguise and toxic each belong to one set.

So a named mechanic matters as a group and not one by one. A set picks a few of them, as the [set mechanic replay](set_mechanics.md) does by hand, and each takes 2 to 3 of 100 creatures across the period. The two that recur are cycling and landfall. Landfall is an ability word on an event trigger, which the generator cannot write either.

## Where to start

The plan's rule is the common kind with the largest gap whose interval excludes zero. The table lists the kinds common in print in that order, with what exists today. "Priced" gives the number of the 8,196 development creatures on which the fixed model's reader finds the kind. The model has a term for each.

| Kind | Printed | Generated | Gap | `vocabulary` | Generator can write it | Priced |
|---|---:|---:|---:|---:|---|---|
| Two or more abilities | 36.8 | 17.4 | −19.4 | 24.4 | Rarely | By its parts |
| Triggers on entering | 31.5 | 47.4 | +16.0 | 29.7 | Yes, too often | Yes, 1,701 creatures |
| Triggers on another event | 21.0 | 5.1 | −15.9 | 25.9 | Only "another creature enters" | Yes, 1,024 creatures |
| Static ability | 14.4 | 0.0 | −14.4 | 8.7 | No | Yes, 1,311 creatures |
| Gain keyword | 10.7 | 0.0 | −10.7 | 0.0 | No | Yes, 860 creatures |
| Pump itself | 8.5 | 0.0 | −8.5 | 24.5 | No | Yes, 803 creatures |
| Grow others | 6.7 | 0.4 | −6.3 | 0.2 | Almost never | Yes, 232 creatures |
| Triggers each turn | 5.1 | 0.0 | −5.1 | 0.0 | No | Yes, 195 creatures |
| Look at cards | 5.4 | 0.7 | −4.6 | 0.7 | Rarely | Yes, 196 creatures |

The first three rows are the shape of the text, and the count pilot inside the `vocabulary` variant has already moved them most of the way. What it has not touched is what the added abilities do. The largest gap that no variant narrows is "gains a keyword".

## Recommendation

1. **Teach the offline sampler to grant a keyword.** It is the most common printed effect, no variant writes it and the fixed model prices it. Give it the printed deliveries: on attacking, on another event, static with a condition and for a cost. The keyword granted has to respect the colour's own keyword rates.
2. **Bring the temporary boost to its printed rate.** The `vocabulary` variant writes it three times as often as print. Draw the fill paragraph from the printed mix of timing and effect for the slot in place of one template for each timing.
3. **Add counters on other creatures and looking at cards to that mix.** Both are common in print and close to absent in every variant.
4. **Add the each-turn trigger and widen the event trigger.** Each-turn triggers rose from 1.9 to 5.1 between the two printed periods. Event triggers carry the ability words, landfall first.
5. **Lower tapping an opposing creature.** It is the generator's most over-used effect and the count pilot left it at 11.8.
6. **Leave single named mechanics, kicker included, to the hand-written set list.** None is common enough to come before the rows above.

Each step is an offline change to the sampler measured with this census on the same seeds. A kind is repaired when its gap interval includes zero and no other common kind moves away from print.

## Deviations from the plan

- Step 6 asked for one kind to start with. The largest gap is the number of abilities, which earlier work already covers, so the report also gives the order within effects and recommends the first effect.
- The gap of the `vocabulary` variant against print carries its own 90% interval in the results. The plan asked for the variant's rate only.
- The count of development creatures with each kind, used for the "Priced" column, was taken from the committed `data/rules_features_v1.json` after the results were seen.

## Limits

- The census counts what the package reader finds. On 8.8 of 100 printed creatures part of the text is unread, so printed rates of some kinds are a little low. No generated text has an unread part.
- A kind says what an ability does and not how well. "Draw" covers one card on entering and a card every turn alike.
- A trigger on attacking is the creature's own attack, "whenever you attack" or the beginning of combat. Another creature's attack counts as another event.
- The rates of 2020–23 are shown without intervals. A move between the two printed periods is described and not tested.
- Nine printed sets give the recent rates. A set with a strong theme moves a rate by several points, which the intervals show for the number of abilities and for named mechanics.
- The census is about commons and uncommons. Rares and mythics are outside it.
- It measures frequency and no play balance. A common kind is where a missing template is most visible, not where a card is most wrongly priced.

## Reproduction

The figures and tests read the committed results. Rebuilding the results requires the external [pinned atlas catalogue](budget_audit.md#data-sources-and-evaluation-split).

```bash
python -m scripts.ability_census_figures
python -m scripts.frozen_prices
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m scripts.audit_ability_census --catalog /path/to/atlas/input/tagged.json --out data/ability_census_v1.json
python -m pytest -q tests/test_ability_census.py
```
