# Does a spell price forecast the cost of a kicked effect?

## Plan

Follow-up to the [kicker price test](kicker_price.md) at `d15386d`. That test found that the fixed creature model prices a kicked entry effect 1.6 mana too low, and that 16 effect kicks with an identical earlier instant or sorcery cost about what that spell costs. Exact text reaches only 16 of the 43 effect designs. This study builds a spell price that covers any effect text and tests it on all of them. Keep it offline, keep production defaults and the `color_power_v2` forecasts fixed and leave the seven reserved expansions closed.

1. **Fix the spells.** Use common and uncommon instants and sorceries from the development catalogue, as selected in the [effect study](effect_distributions.md). Keep spells whose rules text is one paragraph once reminder text is dropped, because a kicked effect is one paragraph. Report how many are kept.
2. **Write three spell prices.** Each forecasts the mana value of a spell from its rules text, its speed and its colours, using only spells from earlier years. It never sees the number of coloured symbols, because the forecast must not know the cost.
   - *Effects*: a ridge on the effects, amounts and unread text that the package reader finds.
   - *Words*: a ridge on the words and word pairs of the text.
   - *Nearest*: the mean mana value of the ten earlier spells with the closest wording.
3. **Choose one on spells alone.** Forecast the printed one-paragraph spells of 2010–19, 2020–23 and 2024–June 2025 with fits on earlier years. Choose the price with the lowest squared error, and report the mean of earlier spells as the reference. No kicker cost is used for this choice. Settings are fixed before the kicker costs are scored.
4. **Forecast the kicker cost.** Price each kicked effect as a sorcery in the creature's colours, or as an instant when the creature has flash, with a fit on spells from years before the design. The main test is the 28 effect designs scored in the kicker price test, against the same one cost for every kicker. Score squared error with 90% intervals from reweighting whole printed sets. Also report the bias, the correlation, and the share within one mana after rounding to at least one mana.
5. **Add two wider checks.** Score all 43 effect designs, since spells exist for every year. There the reference is the mean kicker cost of the other sets, which favours the reference. Report the 16 designs with an exact spell separately, and the exact spell cost with the chosen price as fallback.
6. **Decide and apply.** Call the spell price useful if it beats one cost on the 28 scored designs with an interval that excludes zero. If it does, replay the five kicker sets from seeds 521–560: set the kicker cost to the rounded spell price of the kicked paragraph, at least one mana, and price the body from the plain card. Compare the costs with printed effect kicks and with the hand rule on identical slots, and check validation and read-back. If it does not, leave the hand rule and report what the spell price gets right and wrong. Leave merged results as they are. Deliver code, tests, saved results and graphs.

## Decision

**The spell price passes the plan's test, but keep the hand rule for the kicker cost. The price is too flat: it puts every kick at two to four mana and is no better than the hand rule on printed designs. The reliable part is the exact spell. Build a lookup of spell costs by effect and amount next.**

The spell price is fitted on 2,269 one-paragraph instants and sorceries. It is tested on the 43 printed effect kicks of the [kicker price test](kicker_price.md), 28 of them scored in five sets from 2018 to 2024.

1. **Words and word pairs give the best spell price.** On 1,499 printed spells from 2010 to June 2025 its squared error is 1.52, against 2.00 for the mean of earlier spells (difference −0.48, 90% interval −0.57 to −0.40). It removes about a quarter of the error. The nearest spells reach 1.66 and the package reader's effects 1.73.
2. **It beats one cost for every kicker.** On the 28 scored designs the squared error is 1.52 against 1.94 (−0.42, −0.55 to −0.16). The interval excludes zero, so the plan's rule calls the spell price useful. The creature model's price of the same effects scores 3.32.
3. **It is too high and too flat.** The price is 0.54 mana above the printed cost on average (−0.04 to +0.98 above). Nine of the 28 kicks cost one mana and the price puts them at 2.7 on average. Kicks that cost four mana are priced at 3.2. The correlation with the printed cost is 0.39.
4. **It is not better than the hand rule.** The merged replay charges two mana on a creature of three mana or less and three above. On the 28 scored designs that rule has squared error 1.75, and the spell price is −0.23 against it (−1.59 to +0.72). On all 43 designs the hand rule has 1.49 and the spell price 1.56. This comparison was added after the planned results were seen.
5. **The exact spell carries the signal.** On the 16 designs with an identical earlier spell the exact cost has squared error 0.58, against 1.16 for the word price. Using the exact cost where it exists and the word price elsewhere gives 1.27 on the scored designs (−0.67 against one cost, −1.04 to −0.16).
6. **On generated sets the spell price changes little.** All ten replayed sets validate and all 31 kicker creatures read back. Nine costs change. The costs are two, three or four mana with a mean of 2.65, against 2.52 for the hand rule and 2.30 for printed effect kicks. No kick costs one mana, where print has 28%. Bodies are unchanged, because the body is priced from the plain card.

![Squared error of each kicker cost forecast against one cost for every kicker, with 90% intervals](distributions/kicker-spell-forecasts.png)

## The spells and the three prices

The development catalogue holds 3,965 common and uncommon instants and sorceries. 2,269 have one paragraph of rules text after reminder text is dropped: 1,332 instants and 937 sorceries. Spells with a second paragraph, such as cycling or flashback, are left out.

Each price sees the rules text, the speed, the colours and the year. The two ridge prices use a fixed penalty, 4 for effects and 10 for words. The nearest price averages ten spells. A check of other penalties and neighbour counts on spells alone found no better setting, and none was changed.

Squared error on later spells, fitted on earlier years:

| Period | Earlier spells | Spells scored | Mean of earlier spells | Effects | Nearest | Words |
|---|---:|---:|---:|---:|---:|---:|
| 2010–19 | 770 | 886 | 2.13 | 1.89 | 1.90 | 1.71 |
| 2020–23 | 1,656 | 457 | 1.86 | 1.58 | 1.29 | 1.27 |
| 2024–June 2025 | 2,113 | 156 | 1.72 | 1.26 | 1.37 | 1.15 |
| All | | 1,499 | 2.00 | 1.73 | 1.66 | 1.52 |

Words win in every period and were chosen before any kicker cost was scored. Rules text alone leaves most of a spell's cost unexplained. Two spells with close wording often differ by a mana or more.

## Forecasting the kicker cost

Each kicked effect is priced as a sorcery in the creature's colours, or as an instant when the creature has flash, by a fit on spells from years before the design. An effect that names the creature itself, such as "it gains haste until end of turn", is worded with "target creature".

Squared error in mana squared on the 28 scored effect designs. The last three columns describe the forecast rounded to at least one mana.

| Forecast | Squared error | Against one cost | Printed cost minus forecast | Correlation | Exact | Within one |
|---|---:|---:|---:|---:|---:|---:|
| One cost for every kicker | 1.94 | | −0.61 (−1.17 to +0.18) | | 6 | 18 |
| Creature model's effect price | 3.32 | +1.38 (−0.43 to +3.86) | | | | |
| Spell price, effects | 2.24 | +0.30 (−0.30 to +0.71) | −0.79 (−1.26 to −0.14) | 0.04 | 5 | 16 |
| Spell price, nearest | 1.66 | −0.28 (−0.56 to +0.14) | −0.31 (−0.82 to +0.30) | 0.13 | 8 | 20 |
| **Spell price, words** | **1.52** | **−0.42 (−0.55 to −0.16)** | −0.54 (−0.98 to +0.04) | 0.39 | 8 | 22 |
| Exact spell first, words elsewhere | 1.27 | −0.67 (−1.04 to −0.16) | −0.20 (−0.62 to +0.40) | 0.44 | 9 | 23 |
| Hand rule of the merged replay | 1.75 | −0.19 (−1.20 to +1.16) | +0.25 (−0.24 to +0.93) | −0.20 | 5 | 21 |

The word price is flat across printed costs:

| Printed kicker cost | 1 | 2 | 3 | 4 | 5 |
|---|---:|---:|---:|---:|---:|
| Scored designs | 9 | 7 | 6 | 5 | 1 |
| Mean word price | 2.70 | 2.57 | 3.25 | 3.23 | 3.04 |
| Mean with the exact spell first | 2.40 | 1.91 | 2.92 | 3.19 | 3.04 |

Most of the nine one-mana kicks are small effects: a 1/1 token, a +1/+1 counter, menace or haste for a turn, a basic land search. Few spells do only that, so the price falls back toward an average spell. The rest are symmetric or carry a drawback, such as each player sacrificing a creature. Phyrexian Warhorse creates one 1/1 Soldier for one mana, and the word price for that text is 3.3.

![Printed kicker cost against the word spell price for the 28 scored designs, and the share of kicks at each cost for printed and generated cards](distributions/kicker-spell-spread.png)

## Wider checks

**All 43 effect designs.** Spells exist for every year, so the designs before 2010 can be scored too. The reference is the mean kicker cost of the other sets, which knows later designs. The word price has squared error 1.56 against 1.70 for that reference (−0.14, −0.47 to +0.21). With the exact spell first it is 1.35 (−0.35, −0.74 to +0.09). Neither interval excludes zero.

**The 16 designs with an exact spell.** The exact cost has squared error 0.58, the word price 1.16 and the reference 1.43. The exact cost beats the reference (−0.85, −1.45 to −0.24). The word price does not clearly (−0.27, −0.59 to +0.02). On the same designs the correlation with the printed cost is 0.73 for the exact cost and 0.37 for the word price.

**Against the hand rule.** Added after the planned results. On the scored designs the word price is −0.23 against the hand rule (−1.59 to +0.72) and the exact spell first is −0.48 (−1.51 to +0.22). On all 43 designs they are +0.07 (−1.00 to +0.68) and −0.14 (−0.98 to +0.37). The hand rule is hard to beat because most printed kicks cost two or three mana.

## Generated kicker creatures

The replay uses the 31 kicker creatures of the five kicker sets, seeds 524, 532, 540, 548 and 556. The spell price is fitted on the 2,113 one-paragraph spells before 2024. Each kicker cost becomes the rounded price of its kicked paragraph, at least one mana, with one coloured symbol as before. Both rules price the body from the plain card.

| | Kicks | 1 mana | 2 | 3 | 4 | 5 | Mean |
|---|---:|---:|---:|---:|---:|---:|---:|
| Printed effect kicks | 43 | 28% | 35% | 21% | 12% | 5% | 2.30 |
| Generated, hand rule | 31 | – | 48% | 52% | – | – | 2.52 |
| Generated, spell price | 31 | – | 42% | 52% | 6% | – | 2.65 |

The spell price raises the mean cost by 0.13 (−0.08 to +0.28 by seed). The 31 creatures use 18 distinct kicked effects, and only two of them have an exact earlier spell. Both are priced above it: "destroy target artifact or enchantment" at 3.0 to 3.1 against a spell cost of 2, and "create a 1/1 green Saproling creature token" at 3.4 against 1. "Scry 1" is priced at 2.6 and "you gain 2 life" at 2.2 to 2.6. The generator's kicked paragraphs are small entry effects, and that is where the word price is weakest.

## Recommendation

1. **Keep the hand rule for the kicker cost and price the body from the plain card.** The spell price passes the planned test, but it does not beat the hand rule and it moves generated costs away from print.
2. **Keep the reading that an effect kick is priced as a spell.** The exact spell is within one mana for 16 of 16 designs. The weak link is turning effect text into a spell cost.
3. **Build a lookup of spell costs by effect and amount.** Exact wording finds a spell for 16 of 43 printed kicks and 2 of 18 generated effects. Matching on the effect, its amount and its target would reach more. The linked effects model already reads those from a paragraph. Test it on the same 28 scored designs against both one cost and the hand rule.
4. **Give small effects a floor of one mana.** Print charges one mana for 28% of effect kicks. A price that cannot go below two will miss them whatever the lookup finds.

## Deviations from the plan

- The comparison with the hand rule and the table of forecasts by printed cost were added after the planned results were seen.
- The settings of the three prices were checked against alternatives on spells alone. None was changed.
- A fault in the spell wording was fixed after the first results. A spell that deals damage under its own name was not worded like a creature's effect, so damage effects were priced on an unseen word. The fix moved the word price from 1.53 to 1.52 on the scored designs and the changed costs in the replay from 11 to 9. No conclusion changed, and the merged kicker price results are identical.
- The plan's step 6 ran as written. The recommendation not to adopt the spell price rests on the replay and on the comparison with the hand rule, which the plan's rule does not cover.

## Limits

- Five sets are scored and three of them carry 26 of the 28 designs. Intervals from reweighting five sets are rough.
- The spell price is chosen on the same periods of spells that it then prices kicks in. The choice never uses a kicker cost, and the three prices rank the same way in every period.
- A spell price ignores what a kicker adds or removes: the creature that comes with it, and the choice to cast without it.
- Generated kicked effects are smaller than printed ones, so the comparison of cost shares with print is loose.
- The replay changes nine costs in five generated sets. It does not test play balance.

## Reproduction

The figures and tests read the committed results. Rebuilding the results requires the external [pinned atlas catalogue](budget_audit.md#data-sources-and-evaluation-split).

```bash
python -m scripts.kicker_spell_figures
python -m scripts.frozen_prices
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m scripts.audit_kicker_spell_price --catalog /path/to/atlas/input/tagged.json --out data/kicker_spell_price_v1.json
python -m pytest -q tests/test_kicker_spell_price.py tests/test_kicker_price.py
```
