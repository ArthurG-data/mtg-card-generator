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

## Decision

**The colour of a kicker cost is part of its price. A kick paid in a second colour costs about one mana less. The word spell price is level with kicks paid in the creature's colour, which is what the generator makes, and the hand rule is 0.9 mana below them. Use the word price for generated kicker costs. Drop the lookup: it loses to the word price on spells.**

The sample is the 43 printed effect kicks of the [spell price test](kicker_spell_price.md). 24 are paid in the creature's colour, in six sets. 19 are paid in a second colour, in Invasion and Dominaria United. 28 are scored, 14 of each kind.

1. **The lookup does not earn its place.** On later spells the same text gives squared error 0.96 against 0.85 for the word price. A line on the amount gives 3.16 against 1.88. Only the step for the same skeleton and amounts beats the word price, and it reaches four spells.
2. **Kicks paid in a second colour sit one mana below the word price.** Their printed cost is 1.00 below it (90% interval 0.86 to 1.06 below) over 19 kicks. Kicks paid in colour are 0.33 below (0.75 below to 0.12 above) over 24. The difference is 0.68 mana (0.21 to 1.11). On the scored kicks it is 1.06 (0.45 to 1.37).
3. **The 0.54 mana bias of the spell price test was the second colour.** On the 14 scored kicks paid in colour the word price is 0.01 above the printed cost. On the 14 paid in a second colour it is 1.07 above.
4. **A discount learned from Invasion fits Dominaria United.** Five Invasion kicks from 2000 put the discount at 0.82 mana. With it the word price has squared error 0.98 on the 28 scored kicks. It beats one cost at 1.94 (−0.96, −1.43 to −0.29) and the hand rule at 1.75 (−0.77, −1.76 to −0.09). The plan's rule calls it useful.
5. **The effect adds to the colour.** One cost for each way of paying has squared error 1.13. The discounted word price is 0.14 better (0.05 to 0.36).
6. **The hand rule only looked good because of the second colour.** On scored kicks paid in colour it has squared error 2.29 and sits 0.86 mana below print. The word price has 0.97. The difference is −1.32 (−2.30 to +0.16), so four sets do not settle it.
7. **Generated costs under the word price match the right print.** The generator pays in colour. Its kicks cost 2.65 on average under the word price and 2.52 under the hand rule. Printed kicks paid in colour cost 2.71. The 2.30 quoted before mixed in the second-colour kicks at 1.79.

![Printed kicker cost minus the word spell price for each effect kick, by set and by the colour of the cost](distributions/kicker-colour-gap.png)

## The lookup

The lookup reads a one-paragraph spell into a skeleton. "Create two 1/1 white Soldier creature tokens" becomes "create # 1/1 creature token" with the amount 2. It prices a text from earlier spells by the first step that applies.

Squared error on the 1,499 later spells of 2010 to June 2025, on the spells each step reaches:

| Step | Later spells | Lookup | Word price | Difference |
|---|---:|---:|---:|---:|
| Same text | 108 | 0.96 | 0.85 | +0.11 (−0.07 to +0.30) |
| Same skeleton and amounts | 4 | 1.59 | 2.38 | −0.79 (−3.11 to +0.73) |
| Same skeleton, line on the amount | 48 | 3.16 | 1.88 | +1.28 (−0.08 to +3.64) |
| Looser target, same amounts | 11 | 1.36 | 1.16 | +0.20 (−0.08 to +0.43) |
| Looser target, line on the amount | 0 | | | |
| No step applies | 1,328 | | | |

Spells with the same text differ by a mana or more, and a table of a few spells cannot average that out. The word price borrows from every spell. By the plan's rule only the second step is kept, on four spells. That is no evidence, and the kept lookup changes one scored kick.

The lookup reaches 24 of the 43 printed kicks, 18 of the 28 scored ones and 10 of the 18 generated effects. On the 28 scored kicks the full lookup, with the word price elsewhere, has squared error 1.09. That is for information only, because the lookup failed on spells. It also misleads. The lookup prices low, which suits kicks paid in a second colour: 0.89 there against 2.07 for the word price. On kicks paid in colour it is worse than the word price, 1.28 against 0.97.

## The colour of the cost

A kick is paid in colour when every coloured symbol of its kicker cost is in the creature's mana cost. Of the 67 kicker creatures in the sample, 45 are paid in colour and 22 in a second colour.

| Paid | Effect kicks | Sets | Mean cost | Mean word price | Cost minus price |
|---|---:|---:|---:|---:|---:|
| In colour | 24 | 6 | 2.71 | 3.03 | −0.33 (−0.75 to +0.12) |
| In a second colour | 19 | 2 | 1.79 | 2.79 | −1.00 (−1.06 to −0.86) |
| Difference | | | −0.92 (−1.39 to −0.44) | | −0.68 (−1.11 to −0.21) |
| Scored, in colour | 14 | 4 | 3.00 | 3.01 | −0.01 (−0.62 to +0.30) |
| Scored, in a second colour | 14 | 1 | 1.71 | 2.78 | −1.07 |
| Difference | | | −1.29 (−1.72 to −0.55) | | −1.06 (−1.37 to −0.45) |

The effects are about the same size: the word price differs by 0.24 mana between the groups. The cost differs by 0.92.

Eight of the twelve one-mana effect kicks are paid in a second colour, all in Dominaria United. Only four of the 24 kicks paid in colour cost one mana, three of them in Zendikar. So a price needs no special floor for small effects. One mana in a second colour is not a cheap cost. It asks for a second colour of land.

By set, the two second-colour sets are 22 years apart and agree: Invasion is 0.82 below the word price and Dominaria United 1.07 below. The sets paid in colour run from 0.47 above (Dominaria) to 0.90 below (Zendikar). Zendikar shows that one set can sit as low as the colour gap without a second colour.

Kicks that grow the body point the same way. The eight scored ones paid in colour cost 0.71 above the creature model's price of the body. The three paid in a second colour, all in Dominaria United, cost 0.17 above. Three designs are too few to test.

## Forecasting with the colour

Each forecast uses only kicks from years before the design's period. For Dominaria United that leaves the five Invasion kicks as the earlier second-colour kicks. Squared error in mana squared on the 28 scored effect kicks:

| Forecast | Squared error | Against one cost | Against the hand rule | In colour (14) | Second colour (14) |
|---|---:|---:|---:|---:|---:|
| One cost for every kicker | 1.94 | | | 1.24 | 2.64 |
| Hand rule of the merged replay | 1.75 | −0.19 (−1.20 to +1.16) | | 2.29 | 1.21 |
| Word price | 1.52 | −0.42 (−0.55 to −0.16) | −0.23 (−1.59 to +0.72) | 0.97 | 2.07 |
| Exact spell first, words elsewhere | 1.27 | −0.67 (−1.04 to −0.16) | −0.48 (−1.51 to +0.22) | 1.11 | 1.43 |
| One cost for each way of paying | 1.13 | −0.81 (−1.37 to −0.02) | −0.62 (−1.49 to +0.10) | 1.25 | 1.00 |
| **Word price with a second-colour discount** | **0.98** | **−0.96 (−1.43 to −0.29)** | **−0.77 (−1.76 to −0.09)** | 0.97 | 1.00 |
| Word price, both ways of paying shifted | 1.23 | −0.71 (−1.39 to +0.21) | −0.52 (−1.00 to −0.13) | 1.46 | 1.00 |
| Exact spell first with the discount | 1.03 | −0.91 (−1.45 to −0.19) | −0.72 (−1.59 to −0.11) | 1.11 | 0.95 |
| Lookup first, words elsewhere | 1.09 | −0.85 (−1.47 to −0.04) | −0.66 (−1.43 to −0.10) | 1.28 | 0.89 |

The discounted word price is 0.12 mana above the printed cost on average (0.16 below to 0.38 above). Its correlation with the printed cost is 0.58, against 0.39 for the word price alone. Rounded to at least one mana it is exact for 13 of the 28 kicks and within one mana for 24. The word price alone is exact for 8.

Against the word price alone the discount gains 0.54 (0.05 to 0.91). Against one cost for each way of paying it gains 0.14 (0.05 to 0.36). Both the colour and the effect carry signal, and the colour carries more.

Shifting both groups by their earlier gap is worse than the discount alone. Zendikar's low costs pull the shift for kicks paid in colour to −0.78 for Dominaria, where costs turned out above the word price. A shift learned from one earlier set does not hold in general. The second-colour discount passed that test once, from Invasion to Dominaria United.

![Squared error of each kicker cost forecast against one cost for every kicker, with 90% intervals](distributions/kicker-colour-forecasts.png)

## Generated kicker creatures

The generator pays every kicker with one symbol of the creature's colour. The right print to compare with is the 24 kicks paid in colour. The generated costs are those of the [spell price replay](kicker_spell_price.md#generated-kicker-creatures): 31 kicker creatures in five sets, all validated.

| | Kicks | 1 mana | 2 | 3 | 4 | 5 | Mean |
|---|---:|---:|---:|---:|---:|---:|---:|
| Printed, paid in colour | 24 | 17% | 29% | 29% | 17% | 8% | 2.71 |
| Printed, paid in a second colour | 19 | 42% | 42% | 11% | 5% | – | 1.79 |
| Generated, hand rule | 31 | – | 48% | 52% | – | – | 2.52 |
| Generated, word price | 31 | – | 42% | 52% | 6% | – | 2.65 |

Both rules are narrower than print. The word price is level with print in the mean and follows the effect. The hand rule does not follow the effect: on printed kicks its correlation with the cost is −0.20, because print charges more to kick a cheap creature.

On the printed kicks paid in colour the hand rule is too low:

| Printed kicks paid in colour | Kicks | Sets | Hand rule | Word price | Word price against hand rule |
|---|---:|---:|---:|---:|---:|
| Scored | 14 | 4 | 2.29 | 0.97 | −1.32 (−2.30 to +0.16) |
| All | 24 | 6 | 1.96 | 1.42 | −0.54 (−1.70 to +0.47) |

The hand rule is 0.86 mana below the scored kicks and 0.54 below all 24. The word price is 0.01 and 0.33 above. The intervals against the hand rule include zero.

## Recommendation

1. **Set a generated kicker cost from the word price, and price the body from the plain card.** This revises the spell price test, which kept the hand rule. Its two reasons were the comparison with the hand rule on all printed kicks and the printed mean of 2.30. Both mixed in the second-colour kicks. The replay of that test already applies the word price: ten sets validate, nine costs change and no body moves.
2. **Treat the colour of the kicker cost as a choice made per set.** A set that pays kickers in a second colour, as Invasion and Dominaria United do, should charge about one mana less, and at least one. The generator cannot write such a cost yet. Build it and replay it if a generated set should use it.
3. **Stop work on the lookup.** It loses to the word price on spells, and its low prices only fit kicks paid in a second colour.
4. **Carry the reading to other costs.** A cost in a second colour may be cheaper elsewhere too, for example on activated abilities. That is untested.

## Deviations from the plan

- The plan was written after the exploration listed in it. The split by colour and the size of the gap were seen first, so step 4 is not a blind test. The discount itself is learned only from earlier kicks.
- Step 2 kept the lookup step for the same skeleton and amounts, by the plan's rule, on four spells. The report treats that as no evidence.
- The comparison with the hand rule on kicks paid in colour and the summary of kicks that grow the body were added after the planned results were seen.
- No new replay was run. Step 5 reads the saved replay of the spell price test.

## Limits

- Two sets pay in a second colour. All scored second-colour kicks are in Dominaria United, so the colour cannot be separated from that set. Invasion agrees with it, from 22 years earlier.
- The discount is learned from five kicks. Treat one mana as its rough size.
- Zendikar pays in colour and sits 0.90 below the word price. Sets differ by about as much as the colour gap.
- The interval for scored second-colour kicks is empty, because reweighting one set changes nothing.
- The word price beats the hand rule on kicks paid in colour by 1.32, with an interval that includes zero.
- Second-colour costs here are one coloured symbol of another colour, with or without generic mana. Nothing is known about heavier second-colour costs.
- No play balance is tested.

## Reproduction

The figures and tests read the committed results. Rebuilding the results requires the external [pinned atlas catalogue](budget_audit.md#data-sources-and-evaluation-split).

```bash
python -m scripts.kicker_colour_figures
python -m scripts.frozen_prices
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m scripts.audit_kicker_cost_colour --catalog /path/to/atlas/input/tagged.json --out data/kicker_cost_colour_v1.json
python -m pytest -q tests/test_kicker_cost_colour.py tests/test_kicker_spell_price.py
```
