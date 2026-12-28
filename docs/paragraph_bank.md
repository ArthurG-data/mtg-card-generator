# Do fill paragraphs drawn from print repair the common kinds?

## Plan

Follow-up to the [ability census](ability_census.md). The census found that the `vocabulary` variant of the [set mechanic replay](set_mechanics.md) never grants a keyword and writes a temporary +N/+N three times as often as print. Both come from the same place. When a creature needs one more paragraph, the count pilot writes one fixed template for a cost, one for an event and one static rule, and all three boost the creature itself. This study replaces those templates with paragraphs that print has used, drawn in the printed mix of what a paragraph does. Keep it offline, keep production defaults and the `color_power_v2` forecasts fixed and leave the seven reserved expansions closed.

1. **Collect paragraphs from earlier print.** Use common and uncommon creatures from 2016 to 2023 that carry none of the generator's listed effects, as the count pilot does. Take each paragraph that is not a keyword line, a named mechanic or an entry trigger. Label it with its kind (for a cost, on an event, static), and with the timing and effect the package reader finds.
2. **Keep the paragraphs that can move to another card.** Split each into its lead (the cost, the trigger or the condition) and its clause. Keep a paragraph when its lead appears in at least three sets and the pattern of its clause in at least two, with keywords, boosts and numbers masked. Drop paragraphs with an ability word, the card's name, a creature type, a trigger from the hand, unread text or a symbol that is not mana or tapping. These rules are fixed before any draft is replayed. Report how much of the printed mix the kept paragraphs cover, by kind and effect.
3. **Draw in the printed mix.** The count pilot still chooses how many paragraphs a creature gets and their kinds. For a paragraph to fill, first draw what it does from the printed mix for that kind and colour, backing off to all colours. Then draw a kept paragraph that does it, printed in that colour where one exists, whose mana symbols the creature's colours can pay. Skip a paragraph that grants a keyword the creature already has. Never write a paragraph the reader does not read back as the drawn kind and effect.
4. **Replay on identical drafts.** Seeds 521–560, the same first drafts as the census. Compare `vocabulary` with the same variant using the paragraph bank. Set mechanics are assigned as before. Bodies are redrawn from the fixed price of the new text with the same draw for each position. Report unsupported slots and body fallbacks.
5. **Measure with the census.** Matched slots against printed creatures of 2024 to June 2025, creatures per 100 with 90% intervals from reweighting sets and seeds. Report every kind that is common in print or in either variant, and the paired change between the variants on the same seeds. Add repeated rules text within a set and the change in power plus toughness on the rewritten creatures.
6. **Decide.** Call the bank useful if granting a keyword and the temporary boost both move closer to print with paired intervals that exclude zero, no other common kind moves away from print by more than two creatures per 100 with an interval that excludes zero, repeated text does not rise, every set validates and every paragraph reads back. Otherwise name the criterion that failed. Deliver code, tests, saved results and graphs.

The printed rates of 2024 to June 2025 are already known from the census, so the test is not blind. The rules of steps 1 to 3 use print before 2024 only.

## Decision

**Yes. Drawing fill paragraphs from print puts the temporary boost back at its printed rate and makes the sampler grant keywords, with no criterion failed. Keep the bank as the fill step of the offline variant. Granting a keyword is still at half its printed rate, because print grants it on attack and event triggers that the bank rarely holds.**

The bank holds 350 printed paragraphs, 214 of them distinct, from common and uncommon creatures of 2016 to 2023. The replay rewrites 954 of 3,915 generated creatures in 40 drafts. Rates are creatures per 100 on the 3,453 slots matched to 683 printed creatures of 2024 to June 2025.

1. **The temporary boost is repaired.** It falls from 24.5 to 7.6 against 8.5 in print. The gap moves from +15.9 to −1.0 (90% interval −2.7 to +0.8). The paired change on the same seeds is −16.9 (−17.7 to −16.1).
2. **The sampler now grants keywords, at half the printed rate.** Granting a keyword rises from 0 to 5.5 against 10.7 in print (change +5.5, +4.9 to +6.1). The gap is still −5.2 (−7.2 to −3.2). As a static rule it is at the printed rate, 2.3 against 2.3. For a cost it is above print, 2.8 against 1.2. On attacking and on other events it is at 0.6 together against 5.9.
3. **Event triggers come back to the printed rate.** Triggers on another event fall from 25.9 to 22.1 against 21.0 (gap +1.1, −1.3 to +3.9). Triggers on attacking rise from 5.8 to 8.7 against 11.8.
4. **No other common kind moved away from print by more than two per 100.** Damage to a player rises by 1.7 to 12.9 against 6.8, and tapping an opposing creature by 1.5 to 13.3 against 2.6. Both were already above print and both stay under the plan's limit of two.
5. **Repeated rules text is halved.** It falls from 12.4 to 6.5 per 100 rules texts within a set (change −5.8, −6.5 to −5.2). Print has 0.1.
6. **Bodies barely move.** The rewritten creatures start with 5.33 power plus toughness against 5.49 before (−0.16, −0.21 to −0.10). All 40 sets validate under both variants, no text is unread and 31 bodies fall back in each.
7. **The bank writes three quarters of the printed mix for costs and static rules and half of it for events.** It keeps 146 of 383 paragraphs for a cost, 125 of 455 static rules and 79 of 486 event triggers.

![Printed and generated creatures per 100 for the kinds that changed, with fixed templates and with paragraphs drawn from print](distributions/paragraph-bank-kinds.png)

## The bank

Creatures of 2016 to 2023 without one of the generator's listed effects carry 1,324 paragraphs that are not a keyword line, a named mechanic or an entry trigger. The rules of the plan keep 350.

| Dropped because | Paragraphs |
|---|---:|
| The lead appears in fewer than three sets | 286 |
| The clause pattern appears in fewer than two sets | 286 |
| It names a creature type | 144 |
| Part of it is unread | 140 |
| It has an ability word | 76 |
| It has a symbol that is not mana or tapping | 24 |
| It names its own card | 10 |
| It triggers from the hand | 8 |

Each paragraph counts under the first rule that drops it, in this order: unread text, ability word, card name, symbol, creature type, hand trigger, lead, clause. No kept paragraph failed to read back in its written form.

"Mix covered" is the share of printed paragraphs of that kind whose combination of timing and effect at least one kept paragraph can write.

| Kind | Printed | Kept | Distinct | Effects printed | Effects kept | Mix covered |
|---|---:|---:|---:|---:|---:|---:|
| For a cost | 383 | 146 | 101 | 58 | 15 | 76% |
| Static rule | 455 | 125 | 55 | 41 | 14 | 75% |
| On an event | 486 | 79 | 58 | 140 | 31 | 53% |

The most frequent printed combinations and how many kept paragraphs write each:

| Kind | Timing and effect | Printed | Kept |
|---|---|---:|---:|
| For a cost | Pump itself | 75 | 52 |
| | Gain keyword | 72 | 35 |
| | Damage player | 27 | 12 |
| | Tap enemy | 25 | 10 |
| | Return card | 18 | 4 |
| Static rule | Gain keyword | 60 | 16 |
| | Pump itself | 60 | 13 |
| | Evasion | 53 | 37 |
| | Cheaper to cast | 41 | 9 |
| | Pump team | 40 | 5 |
| | Gain keyword and pump itself | 22 | 4 |
| On an event | Another event / pump itself | 46 | 11 |
| | Another event / damage player | 30 | 9 |
| | Attacks / gain keyword | 26 | 4 |
| | Attacks / pump itself | 23 | 3 |
| | Another event / gain keyword | 12 | 3 |

Event triggers are spread over 140 combinations, and most attack triggers carry a condition of their set. Only 4 of the 26 attack triggers that grant a keyword can move to another card.

![Share of the printed mix the bank can write and share of printed paragraphs kept, by kind of paragraph](distributions/paragraph-bank-coverage.png)

## The replay

The count pilot's choices are unchanged, so a creature keeps the number and kinds of its paragraphs and only the text of 1,095 fill paragraphs differs. The set's mechanic then fits two more creatures than before: 278 slots stay without it against 280. Each row is creatures per 100 on matched slots. A gap is the variant minus print. The change is drawn from print minus fixed templates on the same seeds.

| | Printed | Fixed templates | Gap | Drawn from print | Gap | Change |
|---|---:|---:|---:|---:|---:|---:|
| Pump itself | 8.5 | 24.5 | +15.9 (+14.0 to +17.8) | 7.6 | −1.0 (−2.7 to +0.8) | −16.9 (−17.7 to −16.1) |
| Gain keyword | 10.7 | 0.0 | −10.7 (−12.6 to −8.8) | 5.5 | −5.2 (−7.2 to −3.2) | +5.5 (+4.9 to +6.1) |
| Triggers on another event | 21.0 | 25.9 | +4.9 (+2.5 to +7.8) | 22.1 | +1.1 (−1.3 to +3.9) | −3.8 (−4.5 to −3.2) |
| Triggers on attacking | 11.8 | 5.8 | −6.0 (−7.9 to −4.0) | 8.7 | −3.1 (−5.0 to −1.0) | +2.9 (+2.4 to +3.5) |
| Damage player | 6.8 | 11.2 | +4.3 (+2.8 to +5.6) | 12.9 | +6.1 (+4.4 to +7.4) | +1.7 (+1.4 to +2.1) |
| Tap enemy | 2.6 | 11.8 | +9.2 (+8.4 to +10.2) | 13.3 | +10.7 (+9.8 to +11.7) | +1.5 (+1.2 to +1.8) |
| Static / pump itself | 3.3 | 8.7 | +5.4 (+4.0 to +6.6) | 2.1 | −1.2 (−2.4 to −0.2) | −6.6 (−7.3 to −5.9) |
| Event / pump itself | 2.2 | 8.2 | +6.0 (+4.8 to +7.1) | 1.7 | −0.5 (−1.5 to +0.4) | −6.5 (−7.3 to −5.8) |
| Activated / pump itself | 1.1 | 10.9 | +9.9 (+9.0 to +10.7) | 3.0 | +1.9 (+1.3 to +2.5) | −8.0 (−8.5 to −7.4) |

Kinds the bank does not touch stay where they were: static abilities at 8.7 against 14.4, activated abilities at 30.9 against 21.7, creatures with two or more abilities at 24.5 against 36.8, counters on other creatures at 0.6 against 6.7 and looking at cards at 0.7 against 5.4. The count pilot decides how many paragraphs a creature gets and of which kind. The bank only decides what they say.

For 269 of the 1,095 draws no kept paragraph with the drawn effect had been printed in the creature's colour, and one printed in another colour was used. That is 75 of 195 draws on multicoloured creatures, 22 of 60 on colourless ones, 56 of 204 on blue ones and 24 to 33 on each other colour. The creature can still pay every mana symbol in the paragraph.

Smaller effects that the fixed templates never wrote now appear near their printed rates.

| Effect | Printed | Fixed templates | Drawn from print | Gap |
|---|---:|---:|---:|---:|
| Evasion | 3.1 | 0.0 | 2.2 | −0.9 (−1.9 to +0.0) |
| Pump team | 3.6 | 1.0 | 2.8 | −0.8 (−2.2 to +0.3) |
| Cheaper to cast | 2.6 | 0.0 | 1.2 | −1.4 (−2.6 to −0.5) |
| Untap | 1.7 | 0.4 | 2.2 | +0.4 (−0.6 to +1.3) |
| Cannot attack or block | 0.8 | 0.0 | 0.8 | +0.0 (−0.6 to +0.6) |

## How a keyword is granted

| Delivery | Printed | Drawn from print | Gap |
|---|---:|---:|---:|
| Static rule | 2.3 | 2.3 | −0.0 (−1.2 to +0.8) |
| For a cost | 1.2 | 2.8 | +1.5 (+0.8 to +2.1) |
| On attacking | 3.5 | 0.2 | −3.3 (−4.4 to −2.3) |
| On another event | 2.4 | 0.4 | −2.1 (−3.2 to −1.2) |

The shortfall is in triggers. Two things cause it. The bank holds few triggers that grant a keyword. And the generator's own attack triggers, which the count pilot keeps, never grant one.

## Examples

Six of the first rewritten creatures of seed 521, with their starting bodies.

| Cost | Fixed template | Drawn from print |
|---|---|---|
| {5}{W} | As long as you control another creature, this creature gets +0/+2. (3/6) | During your turn, this creature gets +2/+0. (3/6) |
| {1}{G} | Whenever you cast a noncreature spell, this creature gets +1/+0 until end of turn. This ability triggers only once each turn. (2/2) | Whenever an artifact you control enters, this creature gets +2/+0 and gains trample until end of turn. (2/2) |
| {2}{R} | As long as you control an artifact, this creature gets +2/+0. (1/4) | This creature can't be blocked except by three or more creatures. (2/1) |
| {2}{U} | {2}: This creature gets +0/+1 until end of turn. Activate only once each turn. (2/1) | {3}{U}: This creature can't be blocked this turn. (1/3) |
| {3}{U} | Flying. As long as you control an artifact, this creature gets +1/+0. (2/2) | Flying. This creature can't be blocked. (2/2) |
| {2}{R} | Haste. As long as you control an artifact, this creature gets +2/+0. (1/3) | Haste. This creature can't block. (4/1) |

The last two show the bank's weak point. It does not look at the creature's keywords, so a flyer can also be unblockable.

## Recommendation

1. **Use the bank as the fill step of the offline variant.** It passes every criterion of the plan and halves repeated text.
2. **Give the generator's own triggers the printed effects next.** Granting a keyword on attack and on other events is at 0.6 against 5.9 in print. The attack and event paragraphs that the generator writes itself need the keyword grant and the boost as possible effects, in the printed proportion.
3. **Then widen the count pilot.** Static abilities stay at 8.7 against 14.4 and two or more abilities at 24.5 against 36.8, because effect creatures get no added paragraph. That is the largest gap left in the census.
4. **Lower tapping an opposing creature and damage to a player in the generator's defaults.** They are at 13.3 and 12.9 against 2.6 and 6.8, and the bank adds a little to both.
5. **Match a paragraph to the creature's keywords, mana value and colour.** A redundant pairing such as flying with "can't be blocked" should not be drawn, and a paragraph should not come from a colour that never prints its effect.

## Deviations from the plan

- Three rules were added to the plan before the first replay: no creature type, no trigger from the hand, and no keyword the creature already has. The rule on hand triggers was added after reading the kept paragraphs, where three needed cycling.
- The count pilot's choice for a creature is read back from the text the merged replay wrote, in place of fitting the count model a second time. The two agree by construction.
- The count of draws by colour was added to the results after the first replay was seen. It changed no other number.

## Limits

- The test is not blind. The printed rates of 2024 to June 2025 were known from the census. The bank and its rules use print before 2024 only.
- A fill paragraph is a printed sentence from 2016 to 2023 moved to a new card. The bank cannot write a paragraph print has not used.
- A paragraph may name things its set does not have, such as an artifact or an Equipment.
- The bank ignores mana value and the creature's other rules. It checks only colour and keywords already held.
- A quarter of the draws use a paragraph printed in another colour. Some of them will grant a keyword or an effect that the creature's colour does not usually get.
- The catalogue stores rules in lower case. Sentence starts, mana symbols, basic land types and six other subtypes are capitalised again and nothing else.
- 47% of the printed event mix has no kept paragraph. Those draws go to the combinations the bank does hold.
- The replay measures frequency and validation. It does not test play balance.

## Reproduction

The figures and tests read the committed results. Rebuilding the results requires the external [pinned atlas catalogue](budget_audit.md#data-sources-and-evaluation-split).

```bash
python -m scripts.paragraph_bank_figures
python -m scripts.frozen_prices
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m scripts.audit_paragraph_bank --catalog /path/to/atlas/input/tagged.json --out data/paragraph_bank_v1.json --workers 4
python -m pytest -q tests/test_paragraph_bank.py tests/test_ability_census.py
```
