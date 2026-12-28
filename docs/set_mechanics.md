# Do hand-set set mechanics fix second abilities on fresh drafts?

## Plan

Second part of issue #46, following the [companion mechanic study](companion_mechanics.md) and the [domain study](ability_domains.md) at `f4e0e4f`. The [four-year pilot](creature_ability_counts.md) stood one cycling template in for every named mechanic. Cycling reached 7.53% of matched slots against 1.10% printed and repeated rules text rose. This replay replaces that placeholder with a mechanic list and a mechanic rate that are written by hand for each generated set. Keep it offline, keep production defaults unchanged, keep the `color_power_v2` forecasts fixed and leave the seven reserved expansions closed.

1. **Write the set designs by hand.** Use eight designs and give each to five of the seeds 521–560 in rotation. A design is a requested share of creatures with a named mechanic and a weighted list of mechanics. The requested shares are 0%, 5%, 8%, 13%, 20%, 30%, 30% and 50%. They were chosen to span the nine printed sets from 2024 to June 2025, which run from 2% to 57% with a mean of 22%. Agreement between the overall generated and printed mechanic rate is therefore set by hand and is no evidence for the sampler.
2. **Label every mechanic.** Each entry names its domain, how it is delivered and its relation to the creature's other rules, following the domain study. A mechanic that stands apart adds a line. A tied mechanic adds its line and puts its condition on the trigger of an existing paragraph. A mechanic that holds an effect replaces the paragraph. The trigger, cost, quantity and target of the paragraph stay as they are. The vocabulary is cycling and kicker, which earlier years price, and mobilize, offspring, disguise, plot, saddle and exhaust, which first appear in 2024 or later.
3. **Choose the mechanic from the set alone.** Each creature slot gets a mechanic with the set's requested share, whatever its effect, mana value, rarity or color. The mechanic is then drawn from the set's list. If the slot has no paragraph that the mechanic's relation can use, count the slot as unsupported and leave it unchanged. A tied mechanic keeps the paragraph's timing, so kicker and disguise use an entry trigger, saddle an attack trigger and exhaust an activated ability. A paragraph that already has a prerequisite is not used.
4. **Price every mechanic explicitly.** Cycling and kicker each have at least 20 earlier designs and keep the price the fixed model gives their text. A mechanic with no earlier design would cost nothing under that model. Price such a card from its text before the mechanic was added. If the mechanic stands apart, add the 0.42 mana that the domain study fitted before 2024, as a 42% chance that one mana of the cost went to the mechanic. A tied mechanic adds nothing. A held effect is priced as the paragraph it replaced. Report how far each class moves the starting body.
5. **Compare four variants on identical first drafts.** `linked` is the prior linked model. `recent` is the four-year count baseline with its cycling placeholder. `paragraphs` uses the same four-year count model fitted on paragraphs only, so no slot receives a placeholder mechanic. `vocabulary` adds the set's mechanics to `paragraphs`. Color, mana, rarity, classic keywords and the pre-2024 body pricing stay fixed, and bodies are redrawn with the same draw for each position.
6. **Check every set and every new rule.** Validate each complete set. Read every changed rule back and require the intended mechanic, relation, effect, quantity and timing. Inspect samples of changed cards.
7. **Measure against matched 2024–June 2025 designs.** Report blank rules and repeated rules text, named mechanics by set with requested and achieved shares, the gap in entry effects between 1–2 and 3+ mana, unrestricted and conditional draw, cycling, repeatable effects, the joint count and entry distribution for the broad ability count and for paragraphs, and the exact starting power and toughness distribution. Give denominators, unsupported slots, body fallbacks and 90% intervals from reweighting whole printed sets and seeds. Compare variants on the same seeds.
8. **Recommend.** Recommend the vocabulary sampler as an opt-in step if all sets validate, every rule reads back, cycling is no longer above print, repeated text and the body distance do not rise against `recent` and `linked`, and the entry gap and unrestricted draw stay where `recent` left them. Otherwise name the criterion that failed and what it costs. Deliver the vocabulary, sampler, saved results, tests and graphs.

## Decision

**Do not integrate the sampler yet. Keep the set design as an explicit input and keep the relation price. Two of the plan's criteria failed, and tied and held mechanics reached too few slots.**

The replay covers 3,915 creature slots in 40 generated sets from seeds 521–560. Of these, 3,453 fall in 60 cells that match 683 printed designs from 2024 to June 2025.

1. **Every set validated and every new rule read back.** All 160 set and variant pairs passed validation. The 516 new rules returned the intended mechanic, relation, effect, quantity and timing.
2. **Named mechanics rose to 13.4 per 100 matched slots against 20.5 printed.** The count baseline had 7.8, all of it the cycling placeholder. Creatures with two or more abilities rose from 19.8 to 24.4 against 36.8 printed. The shortage is smaller and still clear (gap −12.4, 90% interval −21.4 to −3.9).
3. **Cycling fell from 7.8 to 3.2 per 100 and is still above the printed 1.0.** The gap to print is +2.2 (+0.01 to +4.5), so this criterion failed narrowly. All 124 cycling creatures come from the two hand designs that list cycling.
4. **Repeated rules text did not rise against the count baseline and stayed far above print.** It is 12.4 per 100 rules texts with set mechanics, 12.5 for the count baseline, 8.6 for the linked model and 0.1 in print. The change against the count baseline is −0.2 (−0.8 to +0.5). Against the linked model it is +3.7 (+2.9 to +4.5), so this criterion failed. The repeats come from the single-template paragraphs that fill empty slots. Mechanics removed 2.6 points of them (−3.2 to −2.1).
5. **A tied or held mechanic reached few of its slots.** Of 796 slots given a mechanic, 280 had no paragraph the mechanic could use and stayed unchanged. Kicker reached 31 of 109 slots, saddle 8 of 113 and exhaust 6 of 103. Tied mechanics stand at 2.1 per 100 against 8.3 printed.
6. **Body fit, entry timing and draw held.** The distance to printed bodies is 0.461 for both the count baseline and set mechanics (change −0.006 to +0.006). The entry gap between 3+ and 1–2 mana stays within its interval of print (−3.2, −8.8 to +2.8). Unrestricted draw is unchanged at 1.2 per 100.
7. **A new mechanic is no longer free.** The fixed model has no earlier design for six of the eight mechanics and would add them at no cost. With the relation price, a new mechanic that stands apart lowers power plus toughness by 0.57 on average (−0.70 to −0.44).

![Named mechanics, cycling, second abilities, entry effects and repeated text for printed designs, the count baseline and set mechanics](distributions/set-mechanics-rates.png)

## Set designs and vocabulary

A set design is the requested share of creatures with a named mechanic and a weighted list. Both are written by hand. The [designs and sampler](../scripts/set_mechanics.py) record them and the [saved results](../data/set_mechanics_v1.json) report what each set achieved.

| Mechanic | Domain | Relation | Uses | Designs before 2024 | Price |
| --- | --- | --- | --- | ---: | --- |
| Cycling | Cards | Stands apart | Own line | 97 | Fixed model |
| Kicker | Timing | Tied | Entry trigger | 76 | Fixed model |
| Mobilize | Bodies | Stands apart | Own line | 0 | Relation |
| Offspring | Bodies | Stands apart | Own line | 0 | Relation |
| Plot | Timing | Stands apart | Own line | 0 | Relation |
| Disguise | Timing | Tied, else stands apart | Entry trigger | 0 | Relation |
| Saddle | Combat | Tied | Attack trigger | 0 | Relation |
| Exhaust | Growth | Holds the effect | Activated ability | 0 | Relation |

Each slot gets a mechanic with the set's requested share, and the mechanic is then drawn from the list. Nothing about the slot enters that choice. A tied mechanic adds its line and writes its condition into the first paragraph with the right trigger. The rest of the paragraph stays byte for byte:

- Kicker: `When this creature enters, each opponent loses 2 life.` becomes `Kicker {2}{B}` and `When this creature enters, if it was kicked, each opponent loses 2 life.`
- Disguise: `When this creature enters, create a 1/1 blue Illusion creature token.` becomes `Disguise {3}{U}` and `When this creature is turned face up, create a 1/1 blue Illusion creature token.`
- Saddle: `Whenever this creature attacks, you gain 2 life.` becomes `Saddle 1` and `Whenever this creature attacks while saddled, you gain 2 life.`
- Exhaust: `{2}{G}, {T}: Put a +1/+1 counter on this creature.` becomes `Exhaust — {2}{G}: Put a +1/+1 counter on this creature.`

A paragraph that already has a condition or an optional cost is not used. Exhaust holds only one of the ten effects the generator tags, because the companion reader recognizes a held effect by its tag. Both rules were fixed on two trial drafts before the full run.

## What each set achieved

| Design | Requested | Slots | Given a mechanic | Received it | Unsupported | Achieved |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| None | 0% | 499 | 0 | 0 | 0 | 0.0% |
| Cycling | 5% | 499 | 26 | 26 | 0 | 5.2% |
| Mobilize | 8% | 474 | 48 | 48 | 0 | 10.1% |
| Offspring | 13% | 494 | 60 | 60 | 0 | 12.1% |
| Kicker | 20% | 511 | 109 | 31 | 78 | 6.1% |
| Disguise | 30% | 463 | 149 | 149 | 0 | 32.2% |
| Plot and saddle | 30% | 491 | 151 | 94 | 57 | 19.1% |
| Exhaust, saddle and cycling | 50% | 484 | 253 | 108 | 145 | 22.3% |
| All | | 3,915 | 796 | 516 | 280 | 13.2% |

The 516 new rules are 428 that stand apart, 82 tied and 6 held. Disguise was tied on 43 creatures and stood apart on 106. Generated sets run from 0% to 34% of creatures with a mechanic. The nine printed sets run from 2% to 57%.

An unsupported slot keeps its rules and its body. The reasons are no entry paragraph for kicker (78), no attack paragraph for saddle (105) and no activated known effect for exhaust (97). The first drafts hold too few attack triggers and activated effects for a set to lean on saddle or exhaust.

![Requested and achieved share of creatures with a mechanic by set design, with unsupported slots and printed sets](distributions/set-mechanics-sets.png)

## Rates against matched printed designs

Rates are per 100 matched slots. The gap is set mechanics minus print with a 90% interval from reweighting whole printed sets and seeds.

| Measure | Printed | Linked | Count baseline | Paragraphs | Set mechanics | Gap to print |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Named mechanic | 20.5 | 0.0 | 7.8 | 0.0 | 13.4 | −7.0 (−16.4 to +1.2) |
| Cycling | 1.0 | 0.0 | 7.8 | 0.0 | 3.2 | +2.2 (+0.01 to +4.5) |
| Mechanic stands apart | 10.6 | 0.0 | 7.8 | 0.0 | 11.2 | +0.5 (−5.3 to +5.7) |
| Mechanic tied to a paragraph | 8.3 | 0.0 | 0.0 | 0.0 | 2.1 | −6.2 (−12.3 to −1.3) |
| Mechanic holds the effect | 2.0 | 0.0 | 0.0 | 0.0 | 0.2 | −1.8 (−5.3 to +0.1) |
| Two or more abilities | 36.8 | 17.4 | 19.8 | 14.4 | 24.4 | −12.4 (−21.4 to −3.9) |
| Second ability from a mechanic | 15.6 | 0.0 | 3.7 | 0.0 | 10.0 | −5.5 (−11.8 to +0.9) |
| Two or more paragraphs | 21.2 | 17.4 | 16.0 | 14.4 | 14.4 | −6.8 (−12.0 to −2.7) |
| Known effect with two or more abilities | 20.9 | 6.1 | 6.1 | 6.1 | 10.9 | −9.9 (−15.1 to −4.9) |
| No rules text | 0.2 | 12.9 | 1.2 | 1.8 | 1.4 | +1.2 (+0.8 to +1.6) |
| Entry effect | 29.1 | 34.8 | 29.7 | 29.7 | 28.6 | −0.5 (−4.2 to +4.4) |
| Unrestricted draw | 0.4 | 1.2 | 1.2 | 1.2 | 1.2 | +0.8 (+0.3 to +1.3) |
| Conditional draw | 0.9 | 0.5 | 0.5 | 0.5 | 0.5 | −0.4 (−1.1 to +0.2) |
| Repeatable effect | 53.3 | 48.3 | 59.2 | 59.2 | 59.0 | +5.7 (+2.7 to +8.7) |

Entry effects appear on 17.9 per 100 printed creatures at 1–2 mana and 36.0 at 3+ mana. Set mechanics give 19.3 and 34.3. The count baseline gives 19.8 and 35.8.

On the same seeds and all 3,915 slots, set mechanics differ from the count baseline as follows, per 100 slots with 90% intervals from reweighting seeds:

| Measure | Change | Interval |
| --- | ---: | --- |
| Named mechanic | +5.3 | +2.8 to +7.9 |
| Cycling | −4.8 | −6.3 to −2.8 |
| Two or more abilities | +4.2 | +2.2 to +6.2 |
| Known effect with two or more abilities | +4.8 | +3.8 to +5.7 |
| Two or more paragraphs | −1.7 | −2.5 to −0.9 |
| No rules text | +0.4 | +0.1 to +0.6 |
| Entry effect | −1.4 | −2.4 to −0.5 |
| Unrestricted draw | −0.03 | −0.08 to 0.00 |
| Repeatable effect | −0.6 | −1.3 to 0.0 |
| Repeated rules text, per 100 texts | −0.2 | −0.8 to +0.5 |

Blank creatures rose by 0.4 per 100. The paragraph count no longer includes a placeholder mechanic, so a few more slots draw no rule at all. Entry effects fell by 1.4 per 100 because disguise turns an entry trigger into a face-up trigger.

## Price

Cycling and kicker keep the price the fixed model gives their text. For the other six, the card is priced from its text before the mechanic. One that stands apart is charged 0.42 mana as a 42% chance that one mana of the cost went to the mechanic. One that is tied to a paragraph or holds it is charged nothing.

| Mechanic | Relation | Price | Cards | Change in power plus toughness |
| --- | --- | --- | ---: | --- |
| Disguise | Stands apart | Relation | 106 | −0.67 (−0.86 to −0.39) |
| Mobilize | Stands apart | Relation | 48 | −0.58 (−0.79 to −0.36) |
| Plot | Stands apart | Relation | 90 | −0.50 (−0.77 to −0.28) |
| Offspring | Stands apart | Relation | 60 | −0.47 (−0.66 to −0.33) |
| Kicker | Tied | Fixed model | 31 | −0.19 (−0.47 to +0.01) |
| Cycling | Stands apart | Fixed model | 124 | +0.02 (−0.05 to +0.10) |
| Disguise, saddle | Tied | Relation | 51 | 0 by construction |
| Exhaust | Holds the effect | Relation | 6 | 0 by construction |

The change is the starting body with the mechanic minus the body of the same slot without it. The two routes disagree for mechanics that stand apart. The fixed model charges cycling nothing, while the relation price takes half a point of body for a new mechanic. The domain study put the average for a mechanic that stands apart at 0.42 mana, cycling included. This replay does not settle which is right.

![Mean change in power plus toughness by mechanic, with the distance to printed bodies](distributions/set-mechanics-bodies.png)

## Count and body distributions

The distance is the average total variation within matched cells against printed designs. Lower is better.

| Distribution | Linked | Count baseline | Paragraphs | Set mechanics | Change from count baseline |
| --- | ---: | ---: | ---: | ---: | --- |
| Ability count and entry | 0.379 | 0.268 | 0.299 | 0.243 | −0.034 to +0.009 |
| Paragraph count and entry | 0.343 | 0.231 | 0.230 | 0.230 | −0.016 to +0.002 |
| Starting power and toughness | 0.463 | 0.461 | 0.459 | 0.461 | −0.006 to +0.006 |

Set mechanics give the lowest distance for the joint ability count and entry, and the interval for the change against the count baseline includes zero. Against the linked model the change is −0.157 to −0.099. Bodies show no reliable change in either direction. The body forecast fell back to the draft's body for 31 slots in every variant, and 713 slots have a different body from the linked model.

## Recommendation

1. **Keep production defaults.** By the plan's rule the sampler is not ready, because cycling is still above print and repeated text is above the linked model.
2. **Adopt the set design as the interface.** A requested share and a labelled list per set worked as an explicit input. The four designs whose mechanic always has a place landed within about two points of the requested share.
3. **Fix the fill paragraphs first.** Repeated text is 12 per 100 rules texts against 0.1 in print, and it comes from the count pilot's single templates. Mechanics lowered it. They cannot remove it.
4. **Let a tied or held mechanic set the trigger when the effect is sampled.** Adopting an existing paragraph left 280 of 796 slots unsupported. Changing the timing of a finished paragraph would undo the entry correction, so the choice belongs in the first draft.
5. **Lower cycling in the hand designs.** Print has cycling on 1.0 per 100 creatures. The two designs that list it give 3.2.
6. **Settle one price for a mechanic that stands apart.** The fixed model charges cycling nothing and the relation price charges a new mechanic 0.42 mana. A set that mixes both gets inconsistent bodies.

## Limits

- The shares and lists were written by hand to span the printed range. The overall mechanic rate therefore says nothing about the sampler.
- Keyword costs such as the kicker or plot cost follow simple hand rules and were not evaluated. Types stay fixed, so a saddle creature is not a Mount.
- The 0.42 mana is an average over earlier mechanics that stand apart. A one-mana creature cannot pay it and keeps its body.
- Exhaust is priced as the repeatable activation it replaced, although it can be used once. That overcharges it.
- The price reader treats a face-up trigger as an entry effect. The count reader treats it as another trigger.
- Tied and held rules use only the first paragraph with the right trigger and no condition. Effect creatures get no new paragraph in any variant, so their shortage of second paragraphs remains.
- Intervals reweight nine printed sets and 40 seeds. ECL, TMT, SOS, MSH, HOB, FRA and TRK stayed closed.

## Reproduction

The figures and tests read the committed results. Rebuilding the results requires the external [pinned atlas catalogue](budget_audit.md#data-sources-and-evaluation-split).

```bash
python -m scripts.set_mechanics_figures
python -m scripts.frozen_prices
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m scripts.audit_set_mechanics --catalog /path/to/atlas/input/tagged.json --out data/set_mechanics_v1.json --workers 8
python -m pytest -q tests/test_set_mechanics.py tests/test_ability_domains.py tests/test_companion_mechanics.py
```
