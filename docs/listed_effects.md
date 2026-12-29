# Can creatures with a listed effect be written from print too?

## Plan

Follow-up to the [confirmation of the paired draw](pair_weights_confirmation.md). That draw writes the creatures without one of the generator's ten listed effects from paragraphs of earlier print. The other creatures, 45 of 100, still come from fixed templates. This study draws their paragraphs from print as well. Keep it offline, keep production defaults and the `color_power_v2` forecasts fixed and leave the seven reserved expansions closed.

What was seen before this plan, on the fit drafts of seeds 481–520 only:

- One line, "Whenever another creature you control dies, put a +1/+1 counter on this creature. This ability triggers only once each turn.", is on 6.6 creatures of each generated set. Print of 2020 to June 2025 has that trigger twice on 2,334 creatures.
- 38.6 of 100 generated creatures share a paragraph with another creature of their set. In print 10.3 do, and 97 of 100 printed paragraphs appear once in their set.
- Putting a counter on the creature itself is on 14.7 of 100 generated creatures against 9.7 in print, and on another creature on 0.7 against 6.4.
- Two or more abilities, the largest gap of the last report, is 24.5 against 37.2. Printed sets differ widely there, from 16 to 71 per 100 in the test period, and the generated rate is near the median printed set since 2020 (26.7). This study does not chase it.
- Three versions of the draw below were tried on those drafts, and the bodies of four of them were redrawn. The rates were seen. Nothing was run on seeds 521–600.
- The first version drew among the kept paragraphs only and fitted weights as the last studies did. The weights could not steer it: the kept paragraphs for a created creature are mostly entry triggers, so entry triggers that create a creature rose from 3.4 to 6.6 per 100 against 3.1 in print, and a weight at its lower limit left them at 6.2. A second version never repeated a paragraph within a set. That moved the share of several effects of the other creatures, because an effect with one wording could be written once a set. Both were dropped for the rules of steps 2 to 5.
- With those rules the fit drafts have counters on the creature itself at 11.0, on another creature at 4.4 and 25.6 of 100 creatures sharing a paragraph, and no common kind further from print than before by more than 1.2.

1. **Collect paragraphs with a listed effect.** Common and uncommon creatures of 2016 to 2023. Take each trigger or activated ability that carries one of the ten listed effects. Keep the ones that can move to another card under the rules of the [paragraph bank](paragraph_bank.md): the lead in at least three sets, the clause pattern in at least two, no ability word, card name, creature type, trigger from the hand, unread text or other symbol, and none of the set words of the [own triggers](default_effects.md). The colour and type of a created creature are masked for these rules. A token's type is not a reference to the creature types of a set.
2. **Compose more triggers from printed parts.** Join the lead of a kept trigger to the clause of a printed trigger whose clause passes the rules of step 1, whatever its own lead. A clause stays on its side of one line: triggers on the creature's own entry or death happen once, the others can happen every turn. Drop a clause that points back at its trigger, and a lead that is two triggers in one. Keep the result only if its pair of timing and effect is in print in at least two sets and it reads back with the same listed effects.
3. **Keep the generator's choice of effect and draw the rest.** For each paragraph of a generated creature that carries listed effects, draw what the new paragraph does from the whole printed mix for those effects and the creature's colour, backing off to all colours. Then draw a kept or composed paragraph that does it, which the creature can pay for, near its mana value and printed in its colours where one exists. A created creature must be of the card's colours. A creature keeps at most one trigger on its own entry. If no paragraph does what was drawn, or the flag reader does not find the effect again, keep the generator's paragraph and count it. So the kept paragraphs never take the share of what the bank cannot write.
4. **Prefer a wording the set does not have yet.** A draw remembers what it has written in the set. Once what a paragraph does is drawn, it prefers a wording that is new to the set and repeats one only when none is left. The effect is drawn first, so the memory does not change how often an effect is written.
5. **Three variants on identical drafts, no new weights.** "Paired" is the confirmed draw. "Listed" adds the listed draw with its memory and leaves the other creatures as they are. "Full" also gives the memory to the paired draw. The weights of the paired draw stay as saved.
6. **Two sets of drafts.** Seeds 521–560 and seeds 561–600. Set mechanics are assigned as before. Bodies are redrawn from the fixed price of the new text with the same draw for each position. Report unsupported slots and body fallbacks.
7. **Measure with the census.** Matched slots against printed creatures of 2024 to June 2025, creatures per 100 with 90% intervals from reweighting sets and seeds, and paired changes on the same seeds. Add creatures per 100 that share a paragraph with another creature of their set, repeated rules text and the change in power plus toughness on the rewritten creatures.
8. **Decide.** Judge "listed" and "full" each against "paired" on each set of drafts. Call a variant useful if counters on the creature itself and counters on another creature both move closer to print with paired intervals that exclude zero, the share of creatures that share a paragraph falls with an interval that excludes zero, granting a keyword does not move away from print, no other common kind moves away from print by more than two creatures per 100 with an interval that excludes zero, repeated text does not rise, every set validates and every paragraph reads back. A criterion must hold on both sets of drafts. Otherwise name the criterion that failed.

The printed rates of 2024 to June 2025 are known from the earlier studies, so the test is not blind to print. Seeds 521–600 have been used to judge the paired draw and not this one.

## Plan of the second test

Written after the first test was run once and read, and before anything was run on seeds 601–680.

The first test failed one criterion on both sets of drafts, for "listed" and for "full": granting a keyword moved away from print, by 0.35 creatures per 100 on seeds 521–560 and by 0.09 on seeds 561–600, with intervals that exclude zero. Every other criterion held on both sets. The move has one cause. Print has a paragraph that puts a counter on the creature and also gives it menace, "{1}, Sacrifice another creature: Put a +1/+1 counter on this creature. It gains menace until end of turn. Activate only as a sorcery.", and the draw wrote it on 12 of the 3,915 creatures of the first 40 drafts. The first rule gave that kind no allowance. It was taken from the [study of the creature's own triggers](default_effects.md), whose draw only rewrote paragraphs that grant nothing.

By the plan the first test stands as failed. This second test asks whether the same draw holds on drafts it has not seen, under a rule that is changed in one place and stated here first.

1. **The same draw.** No change to the bank, the composed triggers, the draw, the memory or the weights. The same three variants.
2. **New drafts.** Seeds 601–640 and seeds 641–680. No study has used them.
3. **One criterion changed.** Granting a keyword is judged with the other common kinds: it must not move away from print by more than two creatures per 100 with an interval that excludes zero. The other criteria are those of step 8 above, and a criterion must again hold on both sets of drafts.
4. **Report the move anyway.** Give the change in granting a keyword on both sets, whatever the rule says of it.

This rule was changed after a result was seen. The report must say so, give the verdict of the first rule first and keep the two tests apart.

## Plan of the third test

Written after the report of the first two tests was published, and before anything was run on seeds 681–760.

The draw of the first two tests composes triggers that are not sound cards. This was found by reading its examples and its bank after the report. On seeds 601–640, of the 1,528 paragraphs it wrote:

- 51 give something at a step of every turn that print only gives on an event, such as "At the beginning of combat on your turn, draw a card."
- 7 set themselves off, such as "Whenever you gain life, you gain 2 life."
- 17 say "it" with nothing to point at.

One more composed trigger has a dead creature fight. All of them join a kept lead to the clause of another trigger. So the rise in triggers at a step of each turn in the first two tests was not a gain, and the other gains have to be shown again without these triggers.

What was seen on the fit drafts of seeds 481–520 before this plan: two versions of the changes below were run there, and the rule for a dead creature was added after the second without another run. With sound composing a counter on the creature itself goes from 14.7 to 11.2 against 9.7 in print, a counter on another creature from 0.7 to 4.3 against 6.4, and creatures sharing a paragraph from 38.6 to 26.7. Triggers at a step of each turn stay at 0.2. With the two additions of step 2 those counters reach 10.1 and 5.3, creating an artifact token goes from none to 2.9 against 2.5, creating a creature from 11.1 to 8.2 against 6.9, and the paragraphs that keep the generator's wording fall from 601 to 311 of 2,010. No common kind ends more than 1.1 further from print.

1. **Compose only sound triggers.** A clause stays on a trigger that happens as often: once, on the creature's own entry or death, at a step of every turn, or on an event. Drop a clause that causes what its new lead waits for, a clause whose "it" has nothing to point at, a clause that needs the creature after its own death and a limit of once a turn on a trigger at a step.
2. **Give the draw more to write.** Keep paragraphs that create a Treasure, Food or Clue token. The bank dropped them because an artifact creature carries those words as a subtype. The word is masked only where the token is created. And when no kept paragraph does all of what was drawn, write the largest part of it that a kept paragraph does and nothing else, drawn by its printed share among parts of equal size.
3. **Three variants on identical drafts, no new weights.** "Paired" is the confirmed draw. "Sound" is the "full" variant of the first two tests with step 1. "Wider" adds step 2.
4. **New drafts.** Seeds 681–720 and seeds 721–760. No study has used them.
5. **Measure as before.** Add how many paragraphs with a listed effect the draw rewrites and how many keep the generator's wording.
6. **Decide.** Judge "sound" and "wider" each against "paired" on each set of drafts by the rule of the second test. "Wider" must also bring creating an artifact token and creating a creature closer to print than "sound" does, with paired intervals that exclude zero. A criterion must hold on both sets. If "sound" fails, the gains of the first two tests rested on unsound triggers, and the report must say so.
7. **Report the rest whatever the rule says.** Granting a keyword, triggers at a step of each turn and the kind that moves furthest from print.

The rules of step 1 are about wording and timing. They do not ask how strong a composed trigger is, and nothing here measures play.

## Decision

**By the first rule no, and by the second yes. On seeds 521–600 both variants fail one criterion on both sets of drafts: granting a keyword ends 0.35 and 0.09 creatures per 100 further from print, where the plan allowed nothing. On seeds 601–680, which no study had generated, the unchanged draw passes every criterion of the rule as revised before those drafts were run. The first rule would have failed there too, by 0.06 and 0.14. On all four sets of 40 drafts a counter on the creature itself falls from about 14 creatures per 100 to 10 or 11 against 10 in print, a counter on another creature rises from under 1 to more than 4 against 6 to 7, and creatures that share a paragraph with another of their set fall from 36 to 40 per 100 to 23 or 24. Use the "full" variant as the baseline of the next offline studies.**

The bank has 1,116 printed paragraphs with a listed effect, of which 360 can move to another card, in 180 wordings. Composing adds 560 triggers. Each set of 40 drafts has 3,894 to 3,915 common and uncommon creatures, and 3,409 to 3,453 of them fill slots matched to the same 683 printed creatures of 2024 to June 2025. Rates are creatures per 100. "Before" is the paired draw, "listed" adds the draw of this study and "full" also shares its memory with the paired draw. Intervals are 90% and paired on the same seeds.

1. **Counters on the creature itself come down to print.** From 14.2, 13.5, 14.7 and 14.6 to 10.0, 9.9, 11.0 and 11.3, against 9.5 to 9.9 in print. The smallest change is −3.3 (−4.1 to −2.7). No gap to print is left that its interval can tell from zero.
2. **Counters on another creature go from almost none to two thirds of print.** From 0.2, 0.6, 0.7 and 0.7 to 4.5, 4.3, 4.4 and 4.1, against 6.2 to 6.8. The smallest change is +3.4 (+2.7 to +4.2). The draw is still 2.2 to 2.5 under print, and those intervals exclude zero.
3. **A third fewer creatures share a paragraph.** With "full", from 37.5, 36.8, 36.1 and 40.0 to 24.3, 22.9, 23.0 and 24.0. The smallest change is −13.0 (−14.8 to −11.4). "Listed" alone reaches 26.3 to 29.1. Print has 7.4, so most of the distance is left.
4. **Granting a keyword moves a little away on every set.** By 0.35, 0.09, 0.06 and 0.14, each with an interval that excludes zero. All of it is in keywords for a cost, which the paired draw already writes on 3.4 to 4.4 creatures per 100 against 1.2 to 1.3 in print. On seeds 521–560, where the texts were read, one printed paragraph does it: it puts a counter on the creature and gives it menace.
5. **No other common kind passes the allowance of 2, and two come nearer to it on the new drafts.** Triggers on the creature's entry end 0.6 and 0.5 further from print on the first two sets and 1.4 and 1.8 further on the new ones. Abilities for a cost end 0.1 closer and 0.6 further, then 1.3 and 1.3 further. Looking at cards ends 0.4 to 0.8 further.
6. **Triggers on another event come down to print.** From 22.8 to 25.1 before to 20.5 to 21.6, against 20.9 to 21.0. The pair of an event and a counter on the creature itself falls from 8.0 to 9.4 to 5.9 to 7.0 and stays above print's 3.3 to 3.5. Damage to a player rises from 4.5 to 5.2 to 5.8 to 6.7 against 6.8, triggers on attacking from about 7 to about 8 against 11.6 to 11.9, and triggers at a step of each turn from none to 1.0 to 1.2 against 5.0 to 5.2.
7. **The checks hold.** Repeated rules text falls from 5.1 to 5.8 before to 2.3 to 2.9 with "full". All 160 generated sets validate in every variant and no text is unread. Bodies fall back on 19 to 31 creatures a set of drafts, the same in every variant within one. The rewritten creatures start 0.02 to 0.08 higher in power plus toughness, and only the interval of seeds 521–560 excludes zero (+0.02 to +0.14).
8. **Three paragraphs in ten keep the generator's wording.** Of 1,960 to 2,100 paragraphs with a listed effect in a set of drafts, 552 to 603 draw something no kept or composed paragraph does. Those keep the generator's paragraph, as planned, so the kept ones do not take their share.

![Printed and generated creatures per 100 on the new drafts of seeds 601 to 640 for the kinds that changed](distributions/listed-effects-kinds.png)

## The four sets of drafts

"Print" is the range of the printed rate over the four sets. It differs a little between them because each set of drafts fills the matched slots in its own proportions. Each cell gives before and after with the "full" variant.

| Kind | Print | Seeds 521–560 | Seeds 561–600 | Seeds 601–640 | Seeds 641–680 |
|---|---:|---:|---:|---:|---:|
| Grow itself (counters) | 9.5–9.9 | 14.2 → 10.0 | 13.5 → 9.9 | 14.7 → 11.0 | 14.6 → 11.3 |
| Grow others (counters) | 6.2–6.8 | 0.2 → 4.5 | 0.6 → 4.3 | 0.7 → 4.4 | 0.7 → 4.1 |
| Shares a paragraph | 7.4 | 37.5 → 24.3 | 36.8 → 22.9 | 36.1 → 23.0 | 40.0 → 24.0 |
| Gain keyword | 10.7–10.8 | 12.3 → 12.7 | 11.5 → 11.6 | 11.3 → 11.3 | 11.1 → 11.2 |
| Trigger on another event | 20.9–21.0 | 22.8 → 20.5 | 24.0 → 20.6 | 25.1 → 21.6 | 24.5 → 21.4 |
| Event / grow itself | 3.3–3.5 | 8.0 → 6.3 | 8.0 → 5.9 | 9.1 → 7.0 | 9.4 → 6.8 |
| Trigger on entering | 30.8–31.5 | 29.7 → 29.1 | 29.6 → 29.1 | 30.4 → 29.0 | 30.5 → 28.7 |
| Ability for a cost | 21.7–22.2 | 25.8 → 25.7 | 23.0 → 23.6 | 23.0 → 24.3 | 23.0 → 24.3 |
| Trigger on attacking | 11.6–11.9 | 7.0 → 7.7 | 7.1 → 8.4 | 6.7 → 7.9 | 7.0 → 7.9 |
| Trigger at a step of each turn | 5.0–5.2 | 0.0 → 1.1 | 0.0 → 1.0 | 0.0 → 1.2 | 0.0 → 1.2 |
| Damage player | 6.7–6.8 | 5.2 → 6.7 | 4.5 → 5.8 | 4.6 → 6.4 | 4.7 → 6.0 |
| Draw | 10.1–10.5 | 8.5 → 8.9 | 8.6 → 9.1 | 9.8 → 10.6 | 8.7 → 9.3 |
| Look at cards | 5.2–5.5 | 0.7 → 0.3 | 1.0 → 0.5 | 1.2 → 0.4 | 1.0 → 0.4 |
| Make creature | 6.8–7.1 | 11.4 → 11.5 | 12.2 → 12.2 | 11.4 → 11.4 | 10.7 → 10.7 |
| Two or more abilities | 36.8–37.2 | 24.5 → 24.6 | 23.3 → 23.3 | 25.2 → 25.2 | 24.1 → 23.9 |

Sharing a paragraph is measured within a set and on all its common and uncommon creatures that have a paragraph. The other rows are on matched slots.

The changes the rule judges, with their intervals:

| Measure | Seeds 521–560 | Seeds 561–600 | Seeds 601–640 | Seeds 641–680 |
|---|---:|---:|---:|---:|
| Grow itself | −4.2 (−4.7 to −3.7) | −3.6 (−4.2 to −3.1) | −3.7 (−4.2 to −3.2) | −3.3 (−4.1 to −2.7) |
| Grow others | +4.2 (+3.7 to +4.8) | +3.7 (+3.1 to +4.2) | +3.7 (+3.2 to +4.2) | +3.4 (+2.7 to +4.2) |
| Shares a paragraph, "listed" | −8.8 (−9.8 to −7.7) | −9.8 (−11.3 to −8.4) | −9.8 (−11.3 to −8.3) | −10.9 (−12.2 to −9.5) |
| Shares a paragraph, "full" | −13.2 (−14.5 to −11.8) | −13.9 (−15.4 to −12.3) | −13.0 (−14.8 to −11.4) | −15.9 (−17.5 to −14.4) |
| Repeated text, "listed" | −1.8 (−2.4 to −1.3) | −2.2 (−2.7 to −1.7) | −2.7 (−3.4 to −2.2) | −3.0 (−3.6 to −2.4) |
| Repeated text, "full" | −2.2 (−2.9 to −1.6) | −2.7 (−3.3 to −2.2) | −3.0 (−3.7 to −2.4) | −3.4 (−4.1 to −2.8) |
| Gain keyword | +0.35 (+0.22 to +0.49) | +0.09 (+0.02 to +0.18) | +0.06 (+0.004 to +0.17) | +0.14 (+0.06 to +0.25) |
| Furthest other kind moved away | 0.6, entering | 0.6, for a cost | 1.4, entering | 1.8, entering |

![Counters on the creature itself, counters on another creature and shared paragraphs on the four sets of drafts](distributions/listed-effects-targets.png)

## What the draw can write

Printed paragraphs of 2016 to 2023 by listed effect: how many print has, how many can move to another card, in how many wordings, and how many triggers were composed from their parts.

| Listed effect | Printed | Kept | Wordings | Composed |
|---|---:|---:|---:|---:|
| Tokens | 240 | 62 | 51 | 295 |
| Counters | 227 | 55 | 18 | 58 |
| Draw | 143 | 44 | 16 | 30 |
| Lifegain | 124 | 48 | 28 | 53 |
| Creature removal | 96 | 28 | 19 | 86 |
| Ramp | 96 | 45 | 12 | 1 |
| Scry and surveil | 66 | 46 | 20 | 22 |
| Loot and rummage | 45 | 23 | 10 | 0 |
| Artifact and enchantment removal | 16 | 3 | 2 | 0 |
| Graveyard hate | 6 | 0 | 0 | 0 |
| Two or more of them | 57 | 6 | 4 | 15 |
| All | 1,116 | 360 | 180 | 560 |

Of the 756 that cannot move, 273 have a clause pattern in fewer than two sets, 246 a lead in fewer than three, 113 name a creature type, 50 have an ability word, 35 another symbol, 34 text the census does not read and 5 a card name, a set mechanic or a trigger from the hand.

On seeds 601–640 the 3,913 creatures include 1,837 with a listed effect, which carry 2,100 such paragraphs. The draw rewrites 1,517 of them. For 578 nothing kept does what was drawn, and for 5 the flag reader does not find the effect again. A wording had to be repeated within its set 121 times. The other three sets differ by a few per cent.

How often nothing kept does what was drawn differs by effect. On the four sets it is 43 to 46 of 100 paragraphs for tokens, 25 or 26 for counters, 35 to 52 for loot and rummage, 57 to 71 for artifact and enchantment removal and all of them for graveyard hate.

## Examples

The first ten creatures of seed 601 that the listed draw changed, with their starting bodies. "Full" writes the same text on all ten.

| Cost | Before | Listed |
|---|---|---|
| {2} | {T}: Add one mana of any color. (2/1) | When this creature enters, you may search your library for a basic land card, reveal it, put it into your hand, then shuffle. (2/1) |
| {G}{W} | When this creature enters, destroy target artifact or enchantment. Whenever another creature you control dies, put a +1/+1 counter on this creature. This ability triggers only once each turn. (2/2) | {1}, sacrifice this creature: Destroy target artifact or enchantment. Whenever another creature you control dies, put a +1/+1 counter on this creature. This ability triggers only once each turn. (2/2) |
| {3} | When this creature enters, create a 1/1 colorless Thopter artifact creature token with flying. (1/1) | When this creature dies, create a 1/1 colorless Spirit creature token. (2/3) |
| {1}{R} | When this creature enters, you may discard a card. If you do, draw a card. When this creature dies, create a 1/1 red Goblin creature token. (2/2) | {1}, {T}: Draw a card, then discard a card. When this creature dies, create a 1/1 red Goblin creature token. (2/2) |
| {1}{B} | When this creature dies, create a 2/2 black Zombie creature token. (2/1) | When this creature dies, create a 1/1 colorless Thopter artifact creature token with flying. (2/1) |
| {2}{G} | When this creature enters, you gain 1 life. (2/4) | When this creature enters, you gain 2 life. (0/3) |
| {3}{B} | Flying. When this creature enters, you gain 3 life. (2/2) | Flying. {5}{B}: Target opponent loses 2 life and you gain 2 life. (2/2) |
| {1}{G} | When this creature enters, destroy target artifact or enchantment. {T}: Add {G}. Cycling {2}. (1/3) | When this creature enters, destroy target artifact or enchantment. {T}: Add one mana of any color. Cycling {2}. (1/3) |
| {3}{G} | When this creature enters, search your library for a basic land card, put it onto the battlefield tapped, then shuffle. (3/2) | {T}: Add {G}. (4/4) |
| {1}{G} | Deathtouch. {1}{G}, {T}: Put a +1/+1 counter on this creature. (3/1) | Deathtouch. At the beginning of combat on your turn, put a +1/+1 counter on it. (3/1) |

The last one shows a defect of the composed triggers. Its clause says "it", and the lead it was joined to names nothing "it" can point at. Seven of the 560 composed triggers are like that, and they are 17 of the 1,528 paragraphs the draw wrote on seeds 601–640. The second one shows another: a cost word after a comma is written in lower case. Bodies are redrawn from the fixed price of the new text, so the sixth creature loses three points of body for one more life, and the ninth gains three when a search for a land becomes a mana ability.

## Recommendation

1. **Use the "full" variant as the baseline of the next offline studies.** Its gains have the same size on four sets of 40 drafts, two of them unseen. "Listed" has the same rates and shares more paragraphs. Whether the draw becomes a production default is a separate decision. This replay measures frequency and validation and not play.
2. **Accept the move in granting a keyword.** It is 0.06 to 0.35 creatures per 100, and where the texts were read it comes from one printed paragraph. The excess of keywords for a cost is the paired draw's, at 3.4 to 4.4 against 1.2 to 1.3 in print, and is better treated there.
3. **Drop the composed triggers that set themselves off, and a composed clause that says "it" when its new lead names nothing.** Both are small changes to the rule for composing, and they need a replay because they change what is drawn. Do this before the draw is used for anything but frequencies.
4. **Widen what can be written next.** Three paragraphs in ten keep the generator's wording because nothing kept does what print would do. Tokens and counters lose the most, and triggers at a step of each turn, on attacking and that look at cards stay 4 to 5 per 100 under print.
5. **Then the choice of effect and the count of abilities.** Creating a creature is on 11 or 12 creatures per 100 against 7 in print, and this draw keeps the generator's choice of effect. Two or more abilities are on 23 to 25 against 37.
6. **Give every kind its allowance in the plan.** The first rule failed on a move of a tenth of a creature per 100. A rule with no allowance fails on any move that 40 drafts can measure.

## Deviations from the plan

- The rule was changed after a result was seen. The first test failed, the cause was read from the texts of seeds 521–560 and the second plan was committed before anything was run on seeds 601–680. The two verdicts are given apart, and the first rule applied to the new drafts fails as well.
- The epic names seeds 521–560 for evaluation drafts. This study adds seeds 561–600, which the [confirmation of the paired draw](pair_weights_confirmation.md) had used, and seeds 601–680.
- What was tried on seeds 481–520 before the first plan is listed in it. The plan was revised once before the first test, when the first two versions of the draw were dropped.
- The first test was read once. Then the machine restarted during the second test and the result file of the first was lost, so both were run from the start. The first test gave the numbers already quoted in the second plan.
- The examples saved by the first full runs were creatures the listed draw had not changed. The selection was corrected and both tests were run again, twice. No other saved value changed.
- Four merged modules gained options that default to the old behaviour: masked words and the number of sets a lead needs in the paragraph bank, a hook for creatures with a listed effect in the replay, a memory in the draw of own triggers and the list of variants in the redraw of bodies. The "before" column equals the saved results of the last two studies on seeds 521–560 and 561–600, rates and intervals, and a test checks it. The audit of the confirmation was also rebuilt with the changed modules and is identical to its saved file.
- After the tests, the composed triggers that say "it" and those that set themselves off were counted in a replay of the text of seeds 601–640.
- After the tests, the tags the draw drops were counted on seeds 521–526. Nearly all name the timing of the paragraph that was replaced. A "draw" tag is dropped on about one creature in three drafts.

## Limits

- The verdict rests on a rule changed after a result. By the rule as first planned the draw fails on all four sets of drafts, each time on a move of 0.06 to 0.35 creatures per 100 in granting a keyword.
- The tests are blind to the drafts of seeds 601–680 and not to print. The printed rates of 2024 to June 2025 were known from the earlier studies.
- Triggers on entering and abilities for a cost move 1.3 to 1.8 further from print on the new drafts, under the allowance of 2 and well above the 0.6 of the first two sets. On those drafts the intervals of their gaps to print include zero.
- The draw keeps the generator's choice of effect. It cannot bring an effect closer to print that the generator picks too often or too rarely.
- Looking at cards moves 0.4 to 0.8 further from print. The drawn paragraphs surveil less and scry more than the generator's: surveil falls from 1.4 to 1.8 creatures per 100 to 0.7 to 1.3 against 3.6 to 3.8 in print, and scry rises from 2.1 to 2.6 to 2.7 to 3.3 against 1.0 to 1.2.
- Twenty-four of the 560 composed triggers set themselves off: five like "Whenever you gain life, you gain 1 life." and nineteen like "Whenever another creature you control enters, create a 1/1 colorless Spirit creature token." They are 7 of the 1,528 paragraphs the draw wrote on seeds 601–640. The rule for composing does not ask whether a clause causes the event its new lead waits for. This was found after the report was first published, and the draw was left as tested.
- Seven composed triggers say "it" with nothing to point at, about one written paragraph in 100. They were found in the examples after both tests, and the draw was left as tested. Cost words after a comma are in lower case, as the merged bank writes them.
- A created creature keeps the colour and type print gave it. The colour must be one of the card's. The type is not checked against the creature types of the generated set.
- Slots whose set mechanic is not supported are within one of the paired draw on three sets of drafts and 9 more on seeds 641–680, 284 against 275.
- Sharing a paragraph within a set is still three times as common as in print.
- The replay is offline. Production defaults and the `color_power_v2` forecasts are unchanged, and nothing here measures play.

## Reproduction

```
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m scripts.audit_listed_effects --catalog /path/to/atlas/input/tagged.json --out data/listed_effects_v1.json --workers 4
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m scripts.audit_listed_effects --catalog /path/to/atlas/input/tagged.json --out data/listed_effects_again_v1.json --workers 4 --again
python -m scripts.listed_effects_figures
python -m pytest -q tests/test_listed_effects.py tests/test_listed_effects_audit.py
```
