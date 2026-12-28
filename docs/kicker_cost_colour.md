# Why do some kicks cost one mana? A spell lookup and the colour of the cost

## Plan

Follow-up to the [spell price test](kicker_spell_price.md) at `8a355af`. That test priced a kicked effect from the words of its text. The price beat one cost for every kicker, but it was 0.54 mana too high and put the nine one-mana kicks at 2.7. It recommended a lookup of spell costs by effect, amount and target. This study tests that lookup, and a second reading found while building it: a kick paid in a colour the creature does not have costs less. Keep it offline, keep production defaults and the `color_power_v2` forecasts fixed and leave the seven reserved expansions closed.

**Seen before this plan.** The exploration that shaped this plan looked at printed kicker costs, so step 3 is not a blind test.

- A first lookup was scored on later spells. It lost to the word price there.
- All 14 effect kicks of Dominaria United and all 5 of Invasion are paid in a second colour. Their printed cost is about one mana below the word price. The 14 scored kicks paid in the creature's colour sit on the word price.
- Zendikar pays in colour and is also about 0.9 below the word price, so one set can move as far as the colour gap.

1. **Build the lookup.** Read each one-paragraph spell into a skeleton: its text with every amount replaced by a mark, token colours and creature types dropped and plurals joined. Price a text from earlier spells by the first step that applies:
   - the same text: the median mana value;
   - the same skeleton and amounts: the mean;
   - the same skeleton with other amounts: a straight line on the total amount, when earlier spells show at least two totals, and at least one mana;
   - the last two steps again after a target loses its controller and its "non-" word.
2. **Choose on spells alone.** Score each step on the later spells of 2010–19, 2020–23 and 2024–June 2025 against the word price of the same spells. Keep a step only if it beats the word price there. Report how many of the 43 printed effect kicks and the 18 generated kicked effects each step reaches. Report the kept lookup on the 28 scored kicks, with the word price elsewhere. If no step is kept, report the full lookup for information only.
3. **Split by the colour of the cost.** A kick is paid in colour when every coloured symbol of its kicker cost is in the creature's mana cost, and in a second colour otherwise. Report the printed cost, the word price and the gap between them by group and by set, with 90% intervals from reweighting whole printed sets.
4. **Forecast with the colour.** Score these on the 28 scored effect kicks against one cost for every kicker and against the hand rule of the merged replay:
   - *One cost by colour*: the mean cost of earlier kicks paid the same way. This knows the colour and not the effect.
   - *Word price with a second-colour discount*: the word price for a kick paid in colour. For a kick paid in a second colour, the word price plus the mean gap of earlier second-colour kicks, and at least one mana.
   - *Both groups shifted*: the word price plus the mean gap of earlier kicks paid the same way. This is the sensitivity check.
   - The discount again on the exact spell first, word price elsewhere.

   Earlier kicks are those from years before the design's period, as for one cost. Report each colour group separately.
5. **Compare generated costs with the right print.** The generator pays every kicker in the creature's colour. Compare the saved replay's costs under the hand rule and under the word price with printed kicks paid in colour.
6. **Decide.** Call the discounted price useful if it beats both one cost and the hand rule on the 28 scored kicks with intervals that exclude zero. Say whether the effect adds to the colour by comparing it with one cost by colour. Only two sets pay in a second colour, so treat the size of the discount as rough whatever the intervals say. Leave merged results as they are. Deliver code, tests, saved results and graphs.
